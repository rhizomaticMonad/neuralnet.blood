#!/usr/bin/env python3
"""
Canonical 66-Book KJV Bible Parser & `.mind` Cartridge Packer (`minds/bible_parser.py`)
=======================================================================================

Parses Project Gutenberg #10 (`minds/raw/pg10.txt`, 1611/1769 King James Version — 100%
Public Domain worldwide) with exact canonical invariants:
  - Skips the Table of Contents deterministically (starts at 2nd occurrence of Genesis)
  - Resolves all 66 books cleanly via sequential header-to-`1:1` anchoring (handles
    `1 Samuel` / `1 Kings` subtitle collision, inline verses, and multi-paragraph verses)
  - Verifies exact counts: **66 books, 1,189 chapters, 31,102 verses**
  - Packs dual-granularity `bible.mind` (`~14 MB` ACID SQLite, `voice_mode = 'textual_witness'`):
      1. `verses` table (`31,102` atomic rows indexed by `(osis, chapter, verse)` + `edition='en-kjv'`)
      2. `witnesses` + `witnesses_fts` (~3,200 chapter-bounded pericopes with canonical book names)
      3. `routing_centroid` for zero-RAM Roundtable routing
      4. `0 MB` LoRA overhead (Basted v1 — sits at any Roundtable for free!)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

MINDS_DIR = Path(__file__).resolve().parent
if str(MINDS_DIR) not in sys.path:
    sys.path.insert(0, str(MINDS_DIR))

from cartridge import TRUST_PUBLIC, compute_corpus_centroid, init_mind_schema  # noqa: E402

# Ordered 66-book KJV canon: (pg10_header, canonical_title, osis, testament, canon_group)
KJV_CANON: List[Tuple[str, str, str, str, str]] = [
    ("The First Book of Moses: Called Genesis", "Genesis", "gen", "OT", "Torah"),
    ("The Second Book of Moses: Called Exodus", "Exodus", "exod", "OT", "Torah"),
    ("The Third Book of Moses: Called Leviticus", "Leviticus", "lev", "OT", "Torah"),
    ("The Fourth Book of Moses: Called Numbers", "Numbers", "num", "OT", "Torah"),
    ("The Fifth Book of Moses: Called Deuteronomy", "Deuteronomy", "deut", "OT", "Torah"),
    ("The Book of Joshua", "Joshua", "josh", "OT", "History"),
    ("The Book of Judges", "Judges", "judg", "OT", "History"),
    ("The Book of Ruth", "Ruth", "ruth", "OT", "History"),
    ("The First Book of Samuel", "1 Samuel", "1sam", "OT", "History"),
    ("The Second Book of Samuel", "2 Samuel", "2sam", "OT", "History"),
    ("The First Book of the Kings", "1 Kings", "1kgs", "OT", "History"),
    ("The Second Book of the Kings", "2 Kings", "2kgs", "OT", "History"),
    ("The First Book of the Chronicles", "1 Chronicles", "1chr", "OT", "History"),
    ("The Second Book of the Chronicles", "2 Chronicles", "2chr", "OT", "History"),
    ("Ezra", "Ezra", "ezra", "OT", "History"),
    ("The Book of Nehemiah", "Nehemiah", "neh", "OT", "History"),
    ("The Book of Esther", "Esther", "esth", "OT", "History"),
    ("The Book of Job", "Job", "job", "OT", "Wisdom"),
    ("The Book of Psalms", "Psalms", "ps", "OT", "Wisdom"),
    ("The Proverbs", "Proverbs", "prov", "OT", "Wisdom"),
    ("Ecclesiastes", "Ecclesiastes", "eccl", "OT", "Wisdom"),
    ("The Song of Solomon", "Song of Solomon", "song", "OT", "Wisdom"),
    ("The Book of the Prophet Isaiah", "Isaiah", "isa", "OT", "Prophets"),
    ("The Book of the Prophet Jeremiah", "Jeremiah", "jer", "OT", "Prophets"),
    ("The Lamentations of Jeremiah", "Lamentations", "lam", "OT", "Prophets"),
    ("The Book of the Prophet Ezekiel", "Ezekiel", "ezek", "OT", "Prophets"),
    ("The Book of Daniel", "Daniel", "dan", "OT", "Prophets"),
    ("Hosea", "Hosea", "hos", "OT", "Prophets"),
    ("Joel", "Joel", "joel", "OT", "Prophets"),
    ("Amos", "Amos", "amos", "OT", "Prophets"),
    ("Obadiah", "Obadiah", "obad", "OT", "Prophets"),
    ("Jonah", "Jonah", "jonah", "OT", "Prophets"),
    ("Micah", "Micah", "mic", "OT", "Prophets"),
    ("Nahum", "Nahum", "nah", "OT", "Prophets"),
    ("Habakkuk", "Habakkuk", "hab", "OT", "Prophets"),
    ("Zephaniah", "Zephaniah", "zeph", "OT", "Prophets"),
    ("Haggai", "Haggai", "hag", "OT", "Prophets"),
    ("Zechariah", "Zechariah", "zech", "OT", "Prophets"),
    ("Malachi", "Malachi", "mal", "OT", "Prophets"),
    ("The Gospel According to Saint Matthew", "Matthew", "matt", "NT", "Gospels"),
    ("The Gospel According to Saint Mark", "Mark", "mark", "NT", "Gospels"),
    ("The Gospel According to Saint Luke", "Luke", "luke", "NT", "Gospels"),
    ("The Gospel According to Saint John", "John", "john", "NT", "Gospels"),
    ("The Acts of the Apostles", "Acts", "acts", "NT", "History"),
    ("The Epistle of Paul the Apostle to the Romans", "Romans", "rom", "NT", "Epistles"),
    ("The First Epistle of Paul the Apostle to the Corinthians", "1 Corinthians", "1cor", "NT", "Epistles"),
    ("The Second Epistle of Paul the Apostle to the Corinthians", "2 Corinthians", "2cor", "NT", "Epistles"),
    ("The Epistle of Paul the Apostle to the Galatians", "Galatians", "gal", "NT", "Epistles"),
    ("The Epistle of Paul the Apostle to the Ephesians", "Ephesians", "eph", "NT", "Epistles"),
    ("The Epistle of Paul the Apostle to the Philippians", "Philippians", "phil", "NT", "Epistles"),
    ("The Epistle of Paul the Apostle to the Colossians", "Colossians", "col", "NT", "Epistles"),
    ("The First Epistle of Paul the Apostle to the Thessalonians", "1 Thessalonians", "1thess", "NT", "Epistles"),
    ("The Second Epistle of Paul the Apostle to the Thessalonians", "2 Thessalonians", "2thess", "NT", "Epistles"),
    ("The First Epistle of Paul the Apostle to Timothy", "1 Timothy", "1tim", "NT", "Epistles"),
    ("The Second Epistle of Paul the Apostle to Timothy", "2 Timothy", "2tim", "NT", "Epistles"),
    ("The Epistle of Paul the Apostle to Titus", "Titus", "titus", "NT", "Epistles"),
    ("The Epistle of Paul the Apostle to Philemon", "Philemon", "phlm", "NT", "Epistles"),
    ("The Epistle of Paul the Apostle to the Hebrews", "Hebrews", "heb", "NT", "Epistles"),
    ("The General Epistle of James", "James", "jas", "NT", "Epistles"),
    ("The First Epistle General of Peter", "1 Peter", "1pet", "NT", "Epistles"),
    ("The Second General Epistle of Peter", "2 Peter", "2pet", "NT", "Epistles"),
    ("The First Epistle General of John", "1 John", "1john", "NT", "Epistles"),
    ("The Second Epistle General of John", "2 John", "2john", "NT", "Epistles"),
    ("The Third Epistle General of John", "3 John", "3john", "NT", "Epistles"),
    ("The General Epistle of Jude", "Jude", "jude", "NT", "Epistles"),
    ("The Revelation of Saint John the Divine", "Revelation", "rev", "NT", "Apocalyptic"),
]

_VERSE_START_RE = re.compile(r"(?:^|(?<=\s))(\d+):(\d+)\s+")
_NT_DIVIDER_RE = re.compile(r"\n+\*{3}\s*\n+The New Testament of the King James Bible\s*$", re.S)


def parse_kjv_pg10(raw_text: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Parse `pg10.txt` into:
      1. `verses`: exact 31,102 atomic verses across 66 books / 1,189 chapters
      2. `pericopes`: chapter-bounded sense-unit witnesses (~140-220 words each)
    """
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")

    # Skip Table of Contents deterministically: start at the 2nd occurrence of Genesis
    gen_pat = re.compile(rf"^{re.escape(KJV_CANON[0][0])}\s*$", re.M)
    gen_hits = list(gen_pat.finditer(text))
    if len(gen_hits) < 2:
        raise ValueError(f"Expected >=2 occurrences of Genesis header in pg10.txt, found {len(gen_hits)}")
    body_start = gen_hits[1].start()

    end_m = re.search(r"^\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG", text[body_start:], re.M | re.I)
    body = text[body_start : body_start + end_m.start()] if end_m else text[body_start:]

    # Sequentially locate all 66 books anchored directly to `\n+1:1\s`
    anchors: List[Tuple[int, int, int, str, str, str, str]] = []
    pos = 0
    for book_num, (hdr, title, osis, testament, group) in enumerate(KJV_CANON, 1):
        pat = re.compile(
            rf"^{re.escape(hdr)}\s*"
            rf"(?:\n+(?:Otherwise Called:|Commonly Called:|or|"
            rf"The (?:First|Second|Third|Fourth) Book of the Kings|The Preacher)\s*)*"
            rf"\n+(?=1:1\s)",
            re.M,
        )
        m = pat.search(body, pos)
        if not m:
            raise ValueError(f"Could not anchor book #{book_num} `{title}` (`{hdr}`) after offset {pos}")
        anchors.append((m.start(), m.end(), book_num, title, osis, testament, group))
        pos = m.end()

    verses: List[Dict[str, Any]] = []
    pericopes: List[Dict[str, Any]] = []
    chapters_seen: set[Tuple[str, int]] = set()

    for idx, (h_start, v_start, book_num, title, osis, testament, group) in enumerate(anchors):
        v_end = anchors[idx + 1][0] if idx + 1 < len(anchors) else len(body)
        book_slice = body[v_start:v_end].strip()
        if osis == "mal":
            book_slice = _NT_DIVIDER_RE.sub("", book_slice).strip()

        matches = list(_VERSE_START_RE.finditer(book_slice))
        if not matches:
            raise ValueError(f"Zero verses found in `{title}`")

        book_verses: List[Dict[str, Any]] = []
        for j, vm in enumerate(matches):
            ch = int(vm.group(1))
            vs = int(vm.group(2))
            seg_end = matches[j + 1].start() if j + 1 < len(matches) else len(book_slice)
            raw_seg = book_slice[vm.end() : seg_end]
            has_para_break = "\n\n" in raw_seg
            clean_v = " ".join(raw_seg.split()).strip()
            if not clean_v:
                continue
            chapters_seen.add((osis, ch))
            v_obj = {
                "book_num": book_num,
                "osis": osis,
                "work_title": title,
                "testament": testament,
                "canon_group": group,
                "chapter": ch,
                "verse": vs,
                "urn": f"urn:bible:kjv:{osis}:{ch}:{vs}",
                "text": clean_v,
                "has_para_break": has_para_break,
            }
            book_verses.append(v_obj)
            verses.append(v_obj)

        # Group verses into chapter-bounded pericopes (~150-220w) respecting KJV pilcrow breaks
        cur_vs: List[Dict[str, Any]] = []
        cur_wc = 0

        def flush_pericope() -> None:
            nonlocal cur_vs, cur_wc
            if not cur_vs:
                return
            ch_n = cur_vs[0]["chapter"]
            v_first = cur_vs[0]["verse"]
            v_last = cur_vs[-1]["verse"]
            sec = f"{ch_n}:{v_first}" if v_first == v_last else f"{ch_n}:{v_first}-{v_last}"
            txt = " ".join(f"[{v['chapter']}:{v['verse']}] {v['text']}" for v in cur_vs)
            pericopes.append(
                {
                    "urn": f"urn:bible:kjv:{osis}:{ch_n}:{v_first}-{v_last}",
                    "work_title": title,
                    "section": sec,
                    "para_idx": len(pericopes),
                    "genre": "sacred",
                    "canon_group": group,
                    "text": txt,
                    "word_count": len(txt.split()),
                }
            )
            cur_vs, cur_wc = [], 0

        for v in book_verses:
            vw = len(v["text"].split())
            if cur_vs and cur_vs[0]["chapter"] != v["chapter"]:
                flush_pericope()
            if cur_vs and cur_wc + vw > 210:
                flush_pericope()
            cur_vs.append(v)
            cur_wc += vw
            if v["has_para_break"] and cur_wc >= 110:
                flush_pericope()
        flush_pericope()

    if len(anchors) != 66 or len(chapters_seen) != 1189 or len(verses) != 31102:
        raise ValueError(
            f"KJV canonical count mismatch: books={len(anchors)} (expected 66), "
            f"chapters={len(chapters_seen)} (expected 1189), verses={len(verses)} (expected 31102)"
        )
    return verses, pericopes


def pack_bible_mind(pg10_path: Path, out_mind_path: Path) -> Dict[str, Any]:
    raw_text = pg10_path.read_text(encoding="utf-8-sig")
    verses, pericopes = parse_kjv_pg10(raw_text)
    corpus_sha = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()

    out_mind_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_mind_path.with_suffix(".mind.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    conn = sqlite3.connect(str(tmp_path))
    try:
        init_mind_schema(conn)
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS verses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                edition TEXT NOT NULL DEFAULT 'en-kjv',
                book_num INTEGER NOT NULL,
                osis TEXT NOT NULL,
                work_title TEXT NOT NULL,
                testament TEXT NOT NULL,
                canon_group TEXT NOT NULL,
                chapter INTEGER NOT NULL,
                verse INTEGER NOT NULL,
                urn TEXT NOT NULL UNIQUE,
                text TEXT NOT NULL,
                UNIQUE(edition, osis, chapter, verse)
            );
            CREATE INDEX IF NOT EXISTS idx_verses_lookup ON verses(osis, chapter, verse);
            CREATE INDEX IF NOT EXISTS idx_verses_group ON verses(canon_group);
            """
        )

        meta_items = {
            "mind_id": "bible",
            "display_name": "The Bible (KJV · 66 Books)",
            "era": "Ancient Near East / 1611 KJV",
            "tradition": "Sacred Scripture & Wisdom Literature",
            "voice_mode": "textual_witness",
            "voice_notes": (
                "66-book canonical library (1,189 chapters, 31,102 verses) operating as a sober "
                "Verbatim Witness, Concordance & Philological Study Companion."
            ),
            "trust_domain": TRUST_PUBLIC,
            "corpus_sha256": corpus_sha,
            "license": "Public Domain (1611/1769 King James Version)",
            "source_url": "https://www.gutenberg.org/ebooks/10",
            "packed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
        conn.executemany("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", meta_items.items())

        conn.executemany(
            """
            INSERT INTO verses (edition, book_num, osis, work_title, testament, canon_group, chapter, verse, urn, text)
            VALUES ('en-kjv', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    v["book_num"], v["osis"], v["work_title"], v["testament"],
                    v["canon_group"], v["chapter"], v["verse"], v["urn"], v["text"],
                )
                for v in verses
            ],
        )

        conn.executemany(
            """
            INSERT INTO witnesses (urn, work_title, section, para_idx, genre, created_at, word_count, sha256, source_url, license, text)
            VALUES (?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?)
            """,
            [
                (
                    p["urn"],
                    p["work_title"],
                    p["section"],
                    p["para_idx"],
                    "sacred",
                    p["word_count"],
                    hashlib.sha256(p["text"].encode("utf-8")).hexdigest(),
                    "https://www.gutenberg.org/ebooks/10",
                    "Public Domain (1611 KJV)",
                    p["text"],
                )
                for p in pericopes
            ],
        )
        conn.execute("INSERT INTO witnesses_fts (witnesses_fts) VALUES ('rebuild')")

        centroid = compute_corpus_centroid(pericopes, top_terms=1200, prefer_nonfiction=True)
        conn.executemany(
            "INSERT OR REPLACE INTO routing_centroid (term, weight) VALUES (?, ?)",
            centroid.items(),
        )
        conn.execute(
            "INSERT INTO lineage (created_utc, kind, materials_json, products_json, payload_json) VALUES (?, ?, ?, ?, ?)",
            (
                dt.datetime.now(dt.timezone.utc).isoformat(),
                "pack_kjv_canonical_v1",
                json.dumps({"source": "pg10.txt", "corpus_sha256": corpus_sha}),
                json.dumps({"books": 66, "chapters": 1189, "verses": len(verses), "pericopes": len(pericopes)}),
                json.dumps({"voice_mode": "textual_witness", "basted": True}),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    tmp_path.replace(out_mind_path)
    return {
        "path": str(out_mind_path),
        "books": 66,
        "chapters": 1189,
        "verses": len(verses),
        "pericopes": len(pericopes),
        "size_mb": round(out_mind_path.stat().st_size / (1024 * 1024), 2),
        "voice_mode": "textual_witness",
    }


if __name__ == "__main__":
    pg10 = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("minds/raw/pg10.txt")
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("minds/data/bible/bible.mind")
    print(json.dumps(pack_bible_mind(pg10, out), indent=2))
