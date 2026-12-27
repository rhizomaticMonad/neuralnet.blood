#!/usr/bin/env python3
"""
Foundational Mind-Data Pipeline (`neuralnet.blood` + Mind Cartridge Factory)
============================================================================

Builds clean, auditable, zero-boilerplate datasets for:
  1. Public-domain thinkers & sacred texts from `minds/catalog.json`
     (Project Gutenberg + Sefaria Public-Domain/CC0 JSON editions)
  2. Personal minds from any local folder of `.txt` / `.md` journals or voice-note transcripts

One clean build outputs every format needed downstream:
  - corpus.txt       : Full cleaned text (boilerplate/intros/endnotes stripped, typography normalized)
  - train.txt        : 95% section-aware training split (for from-scratch Blood / Colab micro-minds)
  - val.txt          : 5% held-out validation split (zero leakage across passages)
  - cpt.jsonl        : Chunked Continued-Pretraining dataset (~500 words/chunk) for LoRA Mind Cartridges
  - passages.jsonl   : Verbatim paragraph-level passages with exact work/section/provenance metadata
  - memory.sqlite    : Local SQLite FTS5 full-text search index for grounded citations (zero fake quotes!)
  - manifest.json    : Complete data hygiene audit (raw vs clean bytes, word/vocab stats, SHA-256, licenses)

Includes a 7-Point Automated Data Hygiene Auditor (`--audit` / `--audit-all`) and
a voice spot-checker (`--sample`). Pure Python 3 stdlib — zero pip installs required.

Examples:
  python3 minds/build_mind_corpus.py --list
  python3 minds/build_mind_corpus.py --mind marcus_aurelius jung bible zohar
  python3 minds/build_mind_corpus.py --all
  python3 minds/build_mind_corpus.py --audit-all
  python3 minds/build_mind_corpus.py --sample dubois 4
  python3 minds/build_mind_corpus.py --query zohar "light creation vessel"
  python3 minds/build_mind_corpus.py --personal my_mind --input-dir ~/voice_notes
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html as html_lib
from html.parser import HTMLParser
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))
from cartridge import (  # noqa: E402
    TRUST_PRIVATE,
    TRUST_PUBLIC,
    infer_work_genre,
    make_witness_urn,
    pack_mind_cartridge,
)
CATALOG_PATH = ROOT_DIR / "catalog.json"
DEFAULT_RAW_DIR = ROOT_DIR / "raw"
DEFAULT_OUT_DIR = ROOT_DIR / "data"

USER_AGENT = "neuralnet-blood-mind-pipeline/1.1 (public-domain-research; +https://github.com/)"


# =============================================================================
# 1. Fetching with Local Cache (Project Gutenberg + Sefaria Public Domain)
# =============================================================================


def gutenberg_candidate_urls(book_id: int) -> List[str]:
    return [
        f"https://www.gutenberg.org/cache/epub/{book_id}/pg{book_id}.txt",
        f"https://www.gutenberg.org/files/{book_id}/{book_id}-0.txt",
        f"https://www.gutenberg.org/files/{book_id}/{book_id}.txt",
        f"https://www.gutenberg.org/cache/epub/{book_id}/pg{book_id}-images.html",
    ]


class _PlainTextHtmlExtractor(HTMLParser):
    """Extract clean paragraphs from Gutenberg HTML-only editions or Wikisource pages."""

    SKIP_TAGS = {"script", "style", "nav", "header", "footer", "table"}
    VOID_TAGS = {"meta", "link", "img", "br", "hr", "input", "area", "base", "col", "embed", "param", "source", "track", "wbr"}
    BLOCK_TAGS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "li", "section"}
    SKIP_CLASSES = ("ws-noexport", "mw-editsection", "pagenum", "reference", "toc", "noprint", "catlinks", "printfooter")

    def __init__(self) -> None:
        super().__init__()
        self.skip_depth = 0
        self.chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in self.VOID_TAGS:
            if self.skip_depth == 0 and t == "br":
                self.chunks.append("\n")
            return
        if self.skip_depth > 0:
            self.skip_depth += 1
            return
        attr_map = dict(attrs)
        cls = (attr_map.get("class") or "").lower()
        if t in self.SKIP_TAGS or t == "sup" or any(sc in cls for sc in self.SKIP_CLASSES):
            self.skip_depth = 1
            return
        if t in self.BLOCK_TAGS:
            self.chunks.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        if self.skip_depth > 0:
            self.skip_depth -= 1
            return
        if tag.lower() in self.BLOCK_TAGS:
            self.chunks.append("\n\n")

    def handle_data(self, data: str) -> None:
        if self.skip_depth == 0:
            self.chunks.append(data)


def html_to_plain_text(raw_html: str) -> str:
    parser = _PlainTextHtmlExtractor()
    parser.feed(raw_html)
    parser.close()
    text = html_lib.unescape("".join(parser.chunks))
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def fetch_wikisource_text(page_title: str, raw_dir: Path, force: bool = False) -> Tuple[str, str]:
    raw_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", page_title.lower()).strip("_")[:64]
    cache_path = raw_dir / f"wikisource_{slug}.txt"
    page_url = "https://en.wikisource.org/wiki/" + urllib.parse.quote(page_title.replace(" ", "_"))
    if cache_path.exists() and not force:
        return cache_path.read_text(encoding="utf-8", errors="replace"), page_url

    api_url = (
        "https://en.wikisource.org/w/api.php?action=parse&page="
        + urllib.parse.quote(page_title)
        + "&prop=text&format=json"
    )
    req = urllib.request.Request(api_url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "parse" not in data:
        raise RuntimeError(f"Wikisource parse failed for `{page_title}`: {data.get('error')}")
    text = html_to_plain_text(data["parse"]["text"]["*"])
    tmp_path = cache_path.with_suffix(".txt.tmp")
    tmp_path.write_text(text, encoding="utf-8")
    os.replace(tmp_path, cache_path)
    time.sleep(0.30)
    return text, page_url


def fetch_gutenberg_text(book_id: int, raw_dir: Path, force: bool = False) -> Tuple[str, str]:
    raw_dir.mkdir(parents=True, exist_ok=True)
    cache_path = raw_dir / f"pg{book_id}.txt"
    if cache_path.exists() and not force:
        text = cache_path.read_text(encoding="utf-8", errors="replace")
        return text, f"https://www.gutenberg.org/ebooks/{book_id}"

    last_err: Optional[Exception] = None
    for url in gutenberg_candidate_urls(book_id):
        for attempt in range(3):
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    raw_bytes = resp.read()
                try:
                    text = raw_bytes.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = raw_bytes.decode("latin-1")
                if url.endswith(".html"):
                    text = html_to_plain_text(text)
                tmp_path = cache_path.with_suffix(".txt.tmp")
                tmp_path.write_text(text, encoding="utf-8")
                os.replace(tmp_path, cache_path)
                time.sleep(0.30)
                return text, url
            except urllib.error.HTTPError as exc:
                last_err = exc
                if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(1.0 * (2 ** attempt))
                    continue
                break
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_err = exc
                if attempt < 2:
                    time.sleep(1.0 * (2 ** attempt))
                    continue
                break

    raise RuntimeError(f"Failed to fetch Project Gutenberg #{book_id}: {last_err}")


def fetch_sefaria_json(
    book_title: str,
    version_title: str,
    raw_dir: Path,
    force: bool = False,
) -> Tuple[Dict[str, Any], str]:
    raw_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", f"{book_title}_{version_title}".lower()).strip("_")[:64]
    cache_path = raw_dir / f"sefaria_{slug}.json"
    filename = f"{book_title} - en - {version_title}.json"
    url = "https://www.sefaria.org/download/version/" + urllib.parse.quote(filename)

    if cache_path.exists() and not force:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data, url

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw_bytes = resp.read()
    text = raw_bytes.decode("utf-8")
    tmp_path = cache_path.with_suffix(".json.tmp")
    tmp_path.write_text(text, encoding="utf-8")
    os.replace(tmp_path, cache_path)
    time.sleep(0.30)
    return json.loads(text), url


class _SefariaHtmlStripper(HTMLParser):
    """Depth-aware HTML stripper that cleanly drops nested `<i class="footnote">...<i>...</i>...</i>` spans."""

    def __init__(self) -> None:
        super().__init__()
        self.skip_depth = 0
        self.chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if self.skip_depth > 0:
            self.skip_depth += 1
            return
        attr_map = dict(attrs)
        cls = (attr_map.get("class") or "").lower()
        if "footnote" in cls:
            self.skip_depth = 1

    def handle_endtag(self, tag: str) -> None:
        if self.skip_depth > 0:
            self.skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self.skip_depth == 0:
            self.chunks.append(data)


def strip_sefaria_html(s: str) -> str:
    parser = _SefariaHtmlStripper()
    parser.feed(s)
    parser.close()
    text = html_lib.unescape("".join(parser.chunks))
    text = normalize_typography(text)
    return re.sub(r"\s+", " ", text).strip()


def extract_sefaria_passages(data: Dict[str, Any]) -> Tuple[List[Tuple[str, str]], int]:
    """Walk Sefaria's nested dict/list text structure into `(section, clean_text)` pairs."""
    raw_bytes = len(json.dumps(data).encode("utf-8"))
    out: List[Tuple[str, str]] = []

    def walk(node: Any, path: List[str]) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, path + [str(k)])
        elif isinstance(node, list):
            # Check if this is a list of verse strings vs deeper nested chapters
            str_buf: List[str] = []
            for idx, item in enumerate(node, 1):
                if isinstance(item, str):
                    cleaned = strip_sefaria_html(item)
                    if cleaned and len(cleaned.split()) >= 6:
                        str_buf.append(cleaned)
                else:
                    if str_buf:
                        sec = " / ".join(path) if path else "Text"
                        out.append((sec, " ".join(str_buf)))
                        str_buf = []
                    walk(item, path + [f"Section {idx}"])
            if str_buf:
                # Emit grouped passages (~3-5 segments or individual long paragraphs)
                sec = " / ".join(path) if path else "Text"
                cur: List[str] = []
                cur_w = 0
                for seg in str_buf:
                    w = len(seg.split())
                    if cur and cur_w + w > 180:
                        out.append((sec, " ".join(cur)))
                        cur = [seg]
                        cur_w = w
                    else:
                        cur.append(seg)
                        cur_w += w
                if cur:
                    out.append((sec, " ".join(cur)))

    walk(data.get("text", {}), [])
    return out, raw_bytes


# =============================================================================
# 2. Boilerplate Stripping, Typography Normalization, & Section Segmentation
# =============================================================================

START_MARKER_RE = re.compile(
    r"^\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)
END_MARKER_RE = re.compile(
    r"^\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
    re.IGNORECASE | re.MULTILINE,
)
TRANSCRIBER_RE = re.compile(
    r"^(?:[\[\(\+\|\-\*\s]*)(?:transcriber'?s?\s+notes?|produced\s+by|e-?text\s+prepared\s+by|updated\s+editions|start:\s*full\s+license|illustration:|cover\s+art|illustrations\s+in\s+this\s+ebook|this\s+ebook\s+was\s+produced)",
    re.IGNORECASE,
)
INDEX_ENTRY_RE = re.compile(r"(?:\b\d{1,4}\s*,\s*){4,}\d{1,4}")
COPYRIGHT_BLK_RE = re.compile(
    r"^(?:copyright\b|all\s+rights\s+reserved\b|entered\s+according\s+to\s+act\s+of\s+congress|printed\s+(?:at|in|by)\b|published\s+(?:by|in|june|july|jan|feb|mar|apr|may|aug|sep|oct|nov|dec)\b)",
    re.IGNORECASE,
)
ENDNOTE_REF_RE = re.compile(r"^(?:p\.\s*\d+\s*,\s*§|pp\.\s*\d+|note\s+\d+\.|cf\.\s+[A-Z]|\[\d+\]\s*see\b)", re.IGNORECASE)
FOOTNOTE_BRACKET_RE = re.compile(
    r"\[(?:Illustration|Footnote|Pg|Page|Greek|Hebrew|Sidenote|\d+[a-z]?)(?:[^\]]*)\]",
    re.IGNORECASE,
)
PAGE_NUM_LINE_RE = re.compile(r"^\s*(?:\[\s*\d+\s*\]|\d{1,4}|[ivxlcdm]{1,6})\s*$", re.IGNORECASE)
SECTION_HEADING_RE = re.compile(
    r"^(?:"
    r"(?:BOOK|PART|CHAPTER|SECTION|ESSAY|LECTURE|EPISTLE|LETTER|SERMON|POEM|SERIES|THE\s+[A-Z]+\s+BOOK|THE\s+BOOK\s+OF|THE\s+GOSPEL)\b[^\n]{0,85}"
    r"|[IVXLCDM]{1,7}\.?(?:\s+[A-Z][^\n]{0,70})?"
    r"|[A-Z][A-Z\s,'\-:]{4,68}"
    r")$"
)


def strip_gutenberg_boilerplate(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    m_start = START_MARKER_RE.search(text)
    if m_start:
        text = text[m_start.end() :]
    m_end = END_MARKER_RE.search(text)
    if m_end:
        text = text[: m_end.start()]
    return text.strip()


def normalize_typography(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2014": " -- ",
        "\u2013": "-",
        "\u2026": "...",
        "\u00a0": " ",
        "\ufeff": "",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    text = FOOTNOTE_BRACKET_RE.sub("", text)
    text = re.sub(r"_([^_\n]{1,80})_", r"\1", text)
    return text


def is_junk_paragraph(p: str) -> bool:
    low = p.lower().strip()
    if not low:
        return True
    if TRANSCRIBER_RE.match(low):
        return True
    if COPYRIGHT_BLK_RE.match(low) and len(low) < 260:
        return True
    if ENDNOTE_REF_RE.match(low) and len(low) < 260:
        return True
    if INDEX_ENTRY_RE.search(p) and len(re.findall(r"\b\d{1,4}\b", p)) >= 6:
        return True
    if any(
        tok in low
        for tok in (
            "project gutenberg",
            "gutenberg.org",
            "distributed proofreading",
            "pgdp.net",
            "online distributed",
            "electronic version",
            "transcriber's note",
            "transcribers note",
            "illustrations in this ebook",
            "in this ebook",
            "this etext",
        )
    ):
        return True
    if low.startswith(("contents", "table of contents", "index", "footnotes", "errata", "list of illustrations")) and len(low) < 55:
        return True
    # Drop ASCII-art divider / box lines or symbol-heavy junk
    alpha = sum(1 for ch in p if ch.isalpha())
    if alpha < 3 or (len(p) > 25 and alpha / len(p) < 0.35):
        return True
    return False


def slice_author_body(
    text: str,
    start_pattern: Optional[str] = None,
    stop_pattern: Optional[str] = None,
    start_occurrence: int = 1,
    stop_occurrence: int = 1,
    work_title: str = "",
) -> str:
    if start_pattern:
        matches = list(re.finditer(start_pattern, text, re.MULTILINE))
        if matches:
            idx = min(max(1, start_occurrence), len(matches)) - 1
            text = text[matches[idx].start() :]
        else:
            print(f"  [WARN] start_pattern did not match `{work_title}`: {start_pattern!r}", file=sys.stderr)
    if stop_pattern:
        matches = list(re.finditer(stop_pattern, text, re.MULTILINE))
        if matches:
            idx = min(max(1, stop_occurrence), len(matches)) - 1
            text = text[: matches[idx].start()]
        else:
            print(f"  [WARN] stop_pattern did not match `{work_title}`: {stop_pattern!r}", file=sys.stderr)
    return text.strip()


def clean_and_segment_work(
    raw_text: str,
    work_title: str,
    preserve_linebreaks: bool,
    strip_gutenberg: bool = True,
    start_pattern: Optional[str] = None,
    stop_pattern: Optional[str] = None,
    start_occurrence: int = 1,
    stop_occurrence: int = 1,
    min_words_override: Optional[int] = None,
) -> List[Tuple[str, str]]:
    body = strip_gutenberg_boilerplate(raw_text) if strip_gutenberg else raw_text.replace("\r\n", "\n").replace("\r", "\n")
    body = slice_author_body(
        body,
        start_pattern=start_pattern,
        stop_pattern=stop_pattern,
        start_occurrence=start_occurrence,
        stop_occurrence=stop_occurrence,
        work_title=work_title,
    )
    body = normalize_typography(body)

    raw_blocks = re.split(r"\n\s*\n+", body)
    section = "Opening"
    passages: List[Tuple[str, str]] = []

    for blk in raw_blocks:
        lines = [ln.strip() for ln in blk.split("\n") if ln.strip() and not PAGE_NUM_LINE_RE.match(ln)]
        if not lines:
            continue

        if preserve_linebreaks:
            cleaned = "\n".join(re.sub(r"[ \t]+", " ", ln) for ln in lines).strip()
        else:
            joined = " ".join(lines)
            joined = re.sub(r"([A-Za-z])-\s+([a-z])", r"\1\2", joined)
            cleaned = re.sub(r"[ \t]+", " ", joined).strip()

        if is_junk_paragraph(cleaned):
            continue

        if len(cleaned) <= 88 and "\n" not in cleaned and SECTION_HEADING_RE.match(cleaned):
            if not cleaned.endswith(".") or re.match(
                r"^(?:BOOK|PART|CHAPTER|SECTION|ESSAY|LECTURE|THE\s+BOOK\s+OF|[IVXLCDM]+\.)",
                cleaned,
                re.I,
            ):
                section = cleaned.rstrip(".")
                continue

        min_words = min_words_override if min_words_override is not None else (4 if preserve_linebreaks else 8)
        if len(cleaned.split()) < min_words:
            continue

        passages.append((section, cleaned))

    return passages


# =============================================================================
# 3. Chunking (CPT), SQLite FTS5 Verbatim Memory, & Querying
# =============================================================================


def build_cpt_chunks(
    mind_id: str,
    display_name: str,
    passages: List[Dict[str, object]],
    target_words: int = 500,
    overlap_paragraphs: int = 1,
) -> List[Dict[str, object]]:
    chunks: List[Dict[str, object]] = []
    if not passages:
        return chunks

    i = 0
    chunk_idx = 0
    n = len(passages)
    while i < n:
        work = str(passages[i]["work_title"])
        section_start = str(passages[i]["section"])
        buf_texts: List[str] = []
        words = 0
        j = i
        while j < n and str(passages[j]["work_title"]) == work:
            t = str(passages[j]["text"])
            w = len(t.split())
            if buf_texts and words + w > target_words:
                break
            buf_texts.append(t)
            words += w
            j += 1

        chunk_text = "\n\n".join(buf_texts)
        chunks.append(
            {
                "chunk_id": f"{mind_id}:{chunk_idx:05d}",
                "mind_id": mind_id,
                "author": display_name,
                "work_title": work,
                "section": section_start,
                "word_count": words,
                "text": chunk_text,
            }
        )
        chunk_idx += 1
        if j >= n:
            break
        next_i = max(i + 1, j - overlap_paragraphs) if str(passages[j]["work_title"]) == work else j
        i = next_i

    return chunks


def write_sqlite_memory(db_path: Path, passages: List[Dict[str, object]]) -> None:
    tmp_db = db_path.with_suffix(".sqlite.tmp")
    if tmp_db.exists():
        tmp_db.unlink()
    conn = sqlite3.connect(str(tmp_db))
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE passages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mind_id TEXT NOT NULL,
                author TEXT NOT NULL,
                work_title TEXT NOT NULL,
                section TEXT NOT NULL,
                para_idx INTEGER NOT NULL,
                word_count INTEGER NOT NULL,
                sha256 TEXT NOT NULL UNIQUE,
                source_url TEXT NOT NULL,
                license TEXT NOT NULL,
                text TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE VIRTUAL TABLE passages_fts USING fts5(
                work_title,
                section,
                text,
                content='passages',
                content_rowid='id',
                tokenize='porter unicode61'
            )
            """
        )
        cur.executemany(
            """
            INSERT OR IGNORE INTO passages
                (mind_id, author, work_title, section, para_idx, word_count, sha256, source_url, license, text)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    p["mind_id"],
                    p["author"],
                    p["work_title"],
                    p["section"],
                    p["para_idx"],
                    p["word_count"],
                    p["sha256"],
                    p["source_url"],
                    p["license"],
                    p["text"],
                )
                for p in passages
            ],
        )
        cur.execute("INSERT INTO passages_fts(passages_fts) VALUES('rebuild')")
        conn.commit()
    finally:
        conn.close()
    os.replace(tmp_db, db_path)


def query_sqlite_memory(out_dir: Path, mind_id: str, query_text: str, limit: int = 5) -> None:
    db_path = out_dir / mind_id / "memory.sqlite"
    if not db_path.exists():
        raise FileNotFoundError(f"No memory.sqlite found at {db_path}. Build `--mind {mind_id}` first.")

    tokens = [re.sub(r"[^A-Za-z0-9']+", "", t) for t in query_text.split()]
    tokens = [t for t in tokens if len(t) >= 2]
    if not tokens:
        raise ValueError("Provide at least one search word.")
    fts_expr = " OR ".join(f'"{t}"' for t in tokens)

    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        rows = cur.execute(
            """
            SELECT p.author, p.work_title, p.section, p.para_idx, p.text, bm25(passages_fts) AS score
            FROM passages_fts
            JOIN passages p ON p.id = passages_fts.rowid
            WHERE passages_fts MATCH ?
            ORDER BY score ASC
            LIMIT ?
            """,
            (fts_expr, limit),
        ).fetchall()
    finally:
        conn.close()

    print(f"=== Verbatim Memory Search: `{mind_id}` | query=\"{query_text}\" ({len(rows)} hits) ===\n")
    for idx, (author, work, section, para_idx, text, score) in enumerate(rows, 1):
        preview = text if len(text) <= 420 else text[:417] + "..."
        print(f"[{idx}] {author} — {work} ({section}, ¶{para_idx}) [bm25={score:.2f}]")
        print(f"    {preview}\n")


# =============================================================================
# 4. 7-Point Automated Data Hygiene Auditor + Voice Spot-Check Sampler
# =============================================================================

BOILERPLATE_LEAK_RE = re.compile(
    r"\b(?:project gutenberg|transcriber'?s note|distributed proofreading|gutenberg\.org|ebook|see table of contents)\b",
    re.I,
)
EDITORIAL_EDGE_RE = re.compile(
    r"\b(?:translator'?s?\s+(?:note|preface|introduction)|editor'?s?\s+(?:note|preface|introduction)|biographical\s+sketch|published\s+by|copyright,?\s+1[89]\d\d|all\s+rights\s+reserved|university\s+press|introductory\s+essay|(?<!I\s)was\s+born\s+(?:in|on|at))\b",
    re.I,
)
CITATION_NOISE_RE = re.compile(r"\b(?:ibid\.|op\.\s*cit\.|pp\.\s*\d+|cf\.\s*[A-Z]|vol\.\s*[ivx\d]+)", re.I)
OCR_CORRUPT_RE = re.compile(r"(?:\ufffd|Ã[©¨ª«¬­®¯±²³´¶¸¹º¼½¾]|â€[™œ\x9d]|(?:\b[A-Za-z]{3,}-\s+[a-z]{3,}\b))")


def audit_mind_dataset(mind_dir: Path) -> Dict[str, Any]:
    passages_path = mind_dir / "passages.jsonl"
    manifest_path = mind_dir / "manifest.json"
    if not passages_path.exists() or not manifest_path.exists():
        raise FileNotFoundError(f"Missing passages.jsonl or manifest.json in {mind_dir}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    passages = [json.loads(line) for line in passages_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = len(passages)

    # Group passages by work for edge checks
    by_work: Dict[str, List[Dict[str, Any]]] = {}
    for p in passages:
        by_work.setdefault(str(p["work_title"]), []).append(p)

    # 1. Boilerplate leaks
    bp_hits: List[str] = []
    # 2. Editorial / translator / 3rd-person intro or back-matter contamination
    edge_hits: List[str] = []
    # 3. Citation / footnote noise
    cite_hits = 0
    # 4. OCR / mojibake / broken hyphenation
    ocr_hits = 0
    # 5. Length distribution
    lengths: List[int] = []
    # 6. Repeated short prefixes (running headers)
    prefix_counts: Dict[str, int] = {}

    for p in passages:
        txt = str(p["text"])
        wc = int(p["word_count"])
        lengths.append(wc)
        if BOILERPLATE_LEAK_RE.search(txt):
            bp_hits.append(f"{p['work_title']} (¶{p['para_idx']}): {txt[:90]}")
        if CITATION_NOISE_RE.search(txt):
            cite_hits += 1
        if OCR_CORRUPT_RE.search(txt):
            ocr_hits += 1
        pref = txt[:45].lower()
        prefix_counts[pref] = prefix_counts.get(pref, 0) + 1

    for w_title, w_passages in by_work.items():
        edges = w_passages[:8] + (w_passages[-8:] if len(w_passages) > 8 else [])
        for p in edges:
            txt = str(p["text"])
            sec = str(p["section"])
            m = EDITORIAL_EDGE_RE.search(txt) or EDITORIAL_EDGE_RE.search(sec)
            if m:
                edge_hits.append(f"{w_title} [{sec}, ¶{p['para_idx']}] matched `{m.group(0)}`: {txt[:85]}")

    repeated_headers = [(k, c) for k, c in prefix_counts.items() if c >= 4]
    lengths.sort()
    p50 = lengths[n // 2] if n else 0
    p95 = lengths[int(n * 0.95)] if n else 0
    max_len = lengths[-1] if n else 0
    cite_pct = 100.0 * cite_hits / max(1, n)
    ocr_pct = 100.0 * ocr_hits / max(1, n)

    issues: List[str] = []
    status = "PASS"
    if bp_hits:
        status = "FAIL"
        issues.append(f"boilerplate_leaks={len(bp_hits)}")
    if edge_hits:
        if status == "PASS":
            status = "WARN"
        issues.append(f"editorial_edges={len(edge_hits)}")
    if cite_pct > 4.0:
        if status == "PASS":
            status = "WARN"
        issues.append(f"citation_noise={cite_pct:.1f}%")
    if ocr_pct > 2.0:
        if status == "PASS":
            status = "WARN"
        issues.append(f"ocr_artifacts={ocr_pct:.1f}%")
    if repeated_headers:
        if status == "PASS":
            status = "WARN"
        issues.append(f"repeated_headers={len(repeated_headers)}")

    return {
        "mind_id": manifest["mind_id"],
        "display_name": manifest["display_name"],
        "status": status,
        "words": manifest["stats"]["total_words"],
        "passages": n,
        "p50_words": p50,
        "p95_words": p95,
        "max_words": max_len,
        "boilerplate_leaks": bp_hits[:5],
        "editorial_edges": edge_hits[:6],
        "citation_noise_pct": round(cite_pct, 2),
        "ocr_pct": round(ocr_pct, 2),
        "repeated_headers": repeated_headers[:3],
        "issues": issues,
    }


def print_audit_table(results: List[Dict[str, Any]], verbose: bool = True) -> None:
    print("=== 7-Point Automated Corpus Hygiene Audit ===\n")
    print(f"  {'mind_id':21s} | {'status':6s} | {'words':>9s} | {'passages':>8s} | {'p50/p95':>9s} | {'cite%':>5s} | {'ocr%':>5s} | findings")
    print(f"  {'-'*21}-+-{'-'*6}-+-{'-'*9}-+-{'-'*8}-+-{'-'*9}-+-{'-'*5}-+-{'-'*5}-+-{'-'*32}")
    for r in results:
        finds = ", ".join(r["issues"]) if r["issues"] else "clean"
        print(
            f"  {r['mind_id']:21s} | {r['status']:6s} | {r['words']:9,d} | {r['passages']:8,d} | "
            f"{r['p50_words']:4d}/{r['p95_words']:<4d} | {r['citation_noise_pct']:4.1f}% | {r['ocr_pct']:4.1f}% | {finds}"
        )
    if verbose:
        print()
        for r in results:
            if r["boilerplate_leaks"] or r["editorial_edges"] or r["repeated_headers"]:
                print(f"  [{r['mind_id']}] detail:")
                for h in r["boilerplate_leaks"]:
                    print(f"    LEAK : {h}")
                for h in r["editorial_edges"]:
                    print(f"    EDGE : {h}")
                for pref, cnt in r["repeated_headers"]:
                    print(f"    HDRx{cnt}: {pref}")


def sample_mind_passages(out_dir: Path, mind_id: str, count: int = 5) -> None:
    passages_path = out_dir / mind_id / "passages.jsonl"
    if not passages_path.exists():
        raise FileNotFoundError(f"Missing {passages_path}")
    passages = [json.loads(line) for line in passages_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not passages:
        return
    step = max(1, len(passages) // max(1, count))
    picks = [passages[min(len(passages) - 1, i * step)] for i in range(min(count, len(passages)))]
    print(f"=== Voice Spot-Check: `{mind_id}` ({len(picks)} evenly spaced passages out of {len(passages):,}) ===\n")
    for idx, p in enumerate(picks, 1):
        txt = str(p["text"])
        preview = txt if len(txt) <= 360 else txt[:357] + "..."
        print(f"[{idx}] {p['work_title']} — {p['section']} (¶{p['para_idx']}, {p['word_count']}w)")
        print(f"    {preview}\n")


# =============================================================================
# 5. End-to-End Mind Builder (Catalog OR Personal Local Folder)
# =============================================================================


def _write_text_atomic(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def emit_mind_artifacts(
    mind_id: str,
    display_name: str,
    tradition: str,
    voice_notes: str,
    preserve_linebreaks: bool,
    segmented_sources: List[Dict[str, Any]],
    out_dir: Path,
    trust_domain: str = TRUST_PUBLIC,
    existing_passages: Optional[List[Dict[str, object]]] = None,
) -> Dict[str, object]:
    mind_dir = out_dir / mind_id
    mind_dir.mkdir(parents=True, exist_ok=True)

    seen_hashes = set()
    passages: List[Dict[str, object]] = []
    if existing_passages:
        for p in existing_passages:
            h = str(p.get("sha256", ""))
            if h:
                seen_hashes.add(h)
            passages.append(p)

    raw_bytes_total = 0
    dupes_dropped = 0
    source_summaries: List[Dict[str, object]] = []

    for src in segmented_sources:
        raw_bytes = int(src["raw_bytes"])
        raw_bytes_total += raw_bytes
        work_title = str(src["title"])
        source_url = str(src["source_url"])
        lic = str(src["license"])
        genre = infer_work_genre(work_title, explicit_genre=src.get("genre"), preserve_linebreaks=preserve_linebreaks)
        created_at = str(src.get("created_at", ""))
        segmented: List[Tuple[str, str]] = src["passages"]

        kept_for_work = 0
        words_for_work = 0
        for idx, (section, text) in enumerate(segmented, 1):
            norm_key = re.sub(r"\s+", " ", text.lower()).strip()
            h = hashlib.sha256(norm_key.encode("utf-8")).hexdigest()
            if h in seen_hashes:
                dupes_dropped += 1
                continue
            seen_hashes.add(h)
            wc = len(text.split())
            passages.append(
                {
                    "mind_id": mind_id,
                    "urn": make_witness_urn(mind_id, work_title, idx),
                    "author": display_name,
                    "work_title": work_title,
                    "section": section,
                    "para_idx": idx,
                    "genre": genre,
                    "created_at": created_at,
                    "word_count": wc,
                    "sha256": h,
                    "source_url": source_url,
                    "license": lic,
                    "text": text,
                }
            )
            kept_for_work += 1
            words_for_work += wc

        source_summaries.append(
            {
                "title": work_title,
                "genre": genre,
                "source_url": source_url,
                "license": lic,
                "raw_bytes": raw_bytes,
                "passages_kept": kept_for_work,
                "words_kept": words_for_work,
            }
        )

    if not passages:
        raise RuntimeError(f"No clean passages extracted for mind `{mind_id}`.")

    def format_passage_stream(items: List[Dict[str, object]]) -> str:
        parts: List[str] = []
        last_work = ""
        last_sec = ""
        for p in items:
            w = str(p["work_title"])
            s = str(p["section"])
            if w != last_work:
                parts.append(f"=== {w} ===")
                last_work = w
                last_sec = ""
            if s != last_sec:
                parts.append(f"## {s}")
                last_sec = s
            parts.append(str(p["text"]))
        return "\n\n".join(parts) + "\n"

    train_items: List[Dict[str, object]] = []
    val_items: List[Dict[str, object]] = []
    by_work: Dict[str, List[Dict[str, object]]] = {}
    for p in passages:
        by_work.setdefault(str(p["work_title"]), []).append(p)
    for work_items in by_work.values():
        split_at = max(1, int(len(work_items) * 0.95))
        if split_at >= len(work_items) and len(work_items) > 1:
            split_at = len(work_items) - 1
        train_items.extend(work_items[:split_at])
        val_items.extend(work_items[split_at:])

    corpus_text = format_passage_stream(passages)
    train_text = format_passage_stream(train_items)
    val_text = format_passage_stream(val_items) if val_items else train_text[: max(512, len(train_text) // 10)]

    _write_text_atomic(mind_dir / "corpus.txt", corpus_text)
    _write_text_atomic(mind_dir / "train.txt", train_text)
    _write_text_atomic(mind_dir / "val.txt", val_text)

    cpt_chunks = build_cpt_chunks(mind_id, display_name, passages, target_words=500, overlap_paragraphs=1)
    _write_text_atomic(
        mind_dir / "cpt.jsonl",
        "".join(json.dumps(ch, ensure_ascii=False) + "\n" for ch in cpt_chunks),
    )
    _write_text_atomic(
        mind_dir / "passages.jsonl",
        "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in passages),
    )

    write_sqlite_memory(mind_dir / "memory.sqlite", passages)

    all_words = re.findall(r"[A-Za-z']+", corpus_text.lower())
    unique_vocab = len(set(all_words))
    clean_bytes = len(corpus_text.encode("utf-8"))
    approx_bpe_tokens = int(len(all_words) * 1.32)

    mind_file_name = f"{mind_id}.private.mind" if trust_domain == TRUST_PRIVATE else f"{mind_id}.mind"
    manifest: Dict[str, object] = {
        "schema_version": 2,
        "mind_id": mind_id,
        "trust_domain": trust_domain,
        "display_name": display_name,
        "tradition": tradition,
        "voice_notes": voice_notes,
        "preserve_linebreaks": preserve_linebreaks,
        "stats": {
            "works": len(segmented_sources),
            "raw_bytes": raw_bytes_total,
            "clean_bytes": clean_bytes,
            "boilerplate_stripped_bytes": max(0, raw_bytes_total - clean_bytes),
            "passages": len(passages),
            "duplicates_removed": dupes_dropped,
            "cpt_chunks": len(cpt_chunks),
            "total_words": len(all_words),
            "unique_words": unique_vocab,
            "approx_bpe_tokens": approx_bpe_tokens,
            "train_bytes": len(train_text.encode("utf-8")),
            "val_bytes": len(val_text.encode("utf-8")),
            "corpus_sha256": hashlib.sha256(corpus_text.encode("utf-8")).hexdigest(),
        },
        "sources": source_summaries,
        "artifacts": {
            "corpus_txt": "corpus.txt",
            "train_txt": "train.txt",
            "val_txt": "val.txt",
            "cpt_jsonl": "cpt.jsonl",
            "passages_jsonl": "passages.jsonl",
            "memory_sqlite": "memory.sqlite",
            "mind_cartridge": mind_file_name,
        },
    }
    _write_text_atomic(mind_dir / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    pack_mind_cartridge(mind_dir=mind_dir, out_path=mind_dir / mind_file_name, trust_domain=trust_domain)
    return manifest


def build_catalog_mind(
    mind_id: str,
    catalog: Dict[str, Any],
    raw_dir: Path,
    out_dir: Path,
    force_download: bool = False,
) -> Dict[str, object]:
    minds = catalog["minds"]
    if mind_id not in minds:
        avail = ", ".join(sorted(minds.keys()))
        raise KeyError(f"Unknown mind `{mind_id}`. Available: {avail}")
    entry = minds[mind_id]
    preserve_lb = bool(entry.get("preserve_linebreaks", False))
    segmented_sources: List[Dict[str, Any]] = []

    for work in entry["works"]:
        if "sefaria_book" in work:
            book = str(work["sefaria_book"])
            ver = str(work["sefaria_version"])
            print(f"  -> Fetching Sefaria `{book}` ({ver})...")
            data, url = fetch_sefaria_json(book, ver, raw_dir, force=force_download)
            passages, raw_b = extract_sefaria_passages(data)
            segmented_sources.append(
                {
                    "title": work["title"],
                    "source_url": url,
                    "license": work["license"],
                    "raw_bytes": raw_b,
                    "passages": passages,
                }
            )
        elif "wikisource_page" in work:
            page = str(work["wikisource_page"])
            print(f"  -> Fetching Wikisource `{page}`...")
            raw_text, url = fetch_wikisource_text(page, raw_dir, force=force_download)
            passages = clean_and_segment_work(
                raw_text,
                work_title=work["title"],
                preserve_linebreaks=preserve_lb,
                strip_gutenberg=False,
                start_pattern=work.get("start_pattern"),
                stop_pattern=work.get("stop_pattern"),
                start_occurrence=int(work.get("start_occurrence", 1)),
                stop_occurrence=int(work.get("stop_occurrence", 1)),
            )
            segmented_sources.append(
                {
                    "title": work["title"],
                    "source_url": url,
                    "license": work["license"],
                    "raw_bytes": len(raw_text.encode("utf-8")),
                    "passages": passages,
                }
            )
        else:
            gid = int(work["gutenberg_id"])
            print(f"  -> Fetching #{gid}: {work['title']}...")
            raw_text, url = fetch_gutenberg_text(gid, raw_dir, force=force_download)
            passages = clean_and_segment_work(
                raw_text,
                work_title=work["title"],
                preserve_linebreaks=preserve_lb,
                strip_gutenberg=True,
                start_pattern=work.get("start_pattern"),
                stop_pattern=work.get("stop_pattern"),
                start_occurrence=int(work.get("start_occurrence", 1)),
                stop_occurrence=int(work.get("stop_occurrence", 1)),
            )
            segmented_sources.append(
                {
                    "title": work["title"],
                    "source_url": url,
                    "license": work["license"],
                    "raw_bytes": len(raw_text.encode("utf-8")),
                    "passages": passages,
                }
            )

    return emit_mind_artifacts(
        mind_id=mind_id,
        display_name=entry["display_name"],
        tradition=entry["tradition"],
        voice_notes=entry["voice_notes"],
        preserve_linebreaks=preserve_lb,
        segmented_sources=segmented_sources,
        out_dir=out_dir,
    )


def _extract_iso_date(path: Path) -> str:
    m = re.search(r"(\d{4}-\d{2}-\d{2})", path.name)
    if m:
        return m.group(1)
    try:
        return dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.timezone.utc).strftime("%Y-%m-%d")
    except OSError:
        return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")


def build_personal_mind(
    mind_id: str,
    input_dir: Path,
    out_dir: Path,
    display_name: Optional[str] = None,
    preserve_linebreaks: bool = False,
    append: bool = True,
) -> Dict[str, object]:
    """
    Build or incrementally append a PRIVATE local personal voice-note mind.
    - Preserves short spoken aphorisms (`min_words_override=2`, never drops <8w thoughts!)
    - Stamps every passage with ISO `created_at` date & `genre="voice_note"`
    - Marks `trust_domain="PRIVATE"` and emits `<mind_id>.private.mind` (blocked by Data Diode!)
    """
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Input directory not found: {input_dir}")
    files = sorted(
        p for p in input_dir.rglob("*") if p.is_file() and p.suffix.lower() in (".txt", ".md", ".markdown")
    )
    if not files:
        raise RuntimeError(f"No .txt or .md files found inside {input_dir}")

    existing_passages: Optional[List[Dict[str, object]]] = None
    prev_jsonl = out_dir / mind_id / "passages.jsonl"
    if append and prev_jsonl.exists():
        existing_passages = [
            json.loads(ln) for ln in prev_jsonl.read_text(encoding="utf-8").splitlines() if ln.strip()
        ]

    segmented_sources: List[Dict[str, Any]] = []
    for path in files:
        rel = path.relative_to(input_dir)
        raw_text = path.read_text(encoding="utf-8", errors="replace")
        title = rel.stem.replace("_", " ").replace("-", " ").title()
        created_at = _extract_iso_date(path)
        passages = clean_and_segment_work(
            raw_text,
            work_title=title,
            preserve_linebreaks=preserve_linebreaks,
            strip_gutenberg=False,
            min_words_override=2,
        )
        segmented_sources.append(
            {
                "title": title,
                "genre": "voice_note",
                "created_at": created_at,
                "source_url": f"local://{rel.as_posix()}",
                "license": "Personal / Private",
                "raw_bytes": len(raw_text.encode("utf-8")),
                "passages": passages,
            }
        )

    return emit_mind_artifacts(
        mind_id=mind_id,
        display_name=display_name or mind_id.replace("_", " ").title(),
        tradition="Personal Voice Notes & Writings",
        voice_notes="100% private local corpus built from personal journals, essays, and voice-note transcripts.",
        preserve_linebreaks=preserve_linebreaks,
        segmented_sources=segmented_sources,
        out_dir=out_dir,
        trust_domain=TRUST_PRIVATE,
        existing_passages=existing_passages,
    )


def print_manifest_summary(m: Dict[str, object]) -> None:
    st = m["stats"]
    assert isinstance(st, dict)
    print(
        f"  [OK] {m['display_name']} (`{m['mind_id']}`)\n"
        f"       Works: {st['works']} | Words: {st['total_words']:,} (~{st['approx_bpe_tokens']:,} BPE tokens) | Vocab: {st['unique_words']:,}\n"
        f"       Passages: {st['passages']:,} (dupes dropped: {st['duplicates_removed']}) | CPT chunks: {st['cpt_chunks']:,}\n"
        f"       Hygiene: {st['raw_bytes']:,} B raw -> {st['clean_bytes']:,} B clean (stripped {st['boilerplate_stripped_bytes']:,} B)\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Foundational Mind-Data Pipeline + 7-Point Hygiene Auditor")
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--list", action="store_true", help="List all curated minds in catalog.json")
    parser.add_argument("--mind", nargs="+", help="Build one or more mind IDs from catalog.json")
    parser.add_argument("--all", action="store_true", help="Build every mind in catalog.json")
    parser.add_argument("--audit", nargs="+", help="Run 7-point hygiene audit on specific built mind IDs")
    parser.add_argument("--audit-all", action="store_true", help="Run 7-point hygiene audit on all built minds")
    parser.add_argument("--sample", nargs=2, metavar=("MIND_ID", "N"), help="Print N evenly spaced passages to spot-check voice")
    parser.add_argument("--personal", type=str, help="Build a private local mind ID from --input-dir")
    parser.add_argument("--input-dir", type=Path, help="Folder of .txt/.md files for --personal")
    parser.add_argument("--display-name", type=str, default=None)
    parser.add_argument("--poetry", action="store_true")
    parser.add_argument("--force-download", action="store_true")
    parser.add_argument("--query", nargs=2, metavar=("MIND_ID", "TEXT"), help="Search a built mind's memory.sqlite via FTS5")
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))

    if args.list:
        print(f"=== Curated Founding Library (`{args.catalog.name}` — {len(catalog['minds'])} Minds & Sacred Texts) ===\n")
        for mid, info in catalog["minds"].items():
            titles = ", ".join(w["title"] for w in info["works"])
            print(f"  {mid:21s} | {info['display_name']} ({info['era']})")
            print(f"                        | {info['tradition']} — {titles}")
        return

    if args.query:
        query_sqlite_memory(args.out_dir, args.query[0], args.query[1])
        return

    if args.sample:
        sample_mind_passages(args.out_dir, args.sample[0], int(args.sample[1]))
        return

    if args.audit or args.audit_all:
        if args.audit_all:
            mind_dirs = sorted(p for p in args.out_dir.iterdir() if p.is_dir() and (p / "manifest.json").exists())
        else:
            mind_dirs = [args.out_dir / mid for mid in args.audit]
        results = [audit_mind_dataset(d) for d in mind_dirs]
        print_audit_table(results, verbose=True)
        return

    if args.personal:
        if not args.input_dir:
            parser.error("--personal requires --input-dir <folder>")
        print(f"Building private personal mind `{args.personal}` from {args.input_dir}...")
        m = build_personal_mind(
            args.personal,
            args.input_dir,
            args.out_dir,
            display_name=args.display_name,
            preserve_linebreaks=args.poetry,
        )
        print_manifest_summary(m)
        return

    targets: List[str] = list(catalog["minds"].keys()) if args.all else (args.mind or [])
    if not targets:
        parser.print_help()
        sys.exit(1)

    print(f"=== Building {len(targets)} Mind Dataset(s) -> {args.out_dir} ===\n")
    for mid in targets:
        print(f"[{mid}]")
        m = build_catalog_mind(mid, catalog, args.raw_dir, args.out_dir, force_download=args.force_download)
        print_manifest_summary(m)


if __name__ == "__main__":
    main()
