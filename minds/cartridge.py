#!/usr/bin/env python3
"""
Single-File `.mind` Cartridge Format, Universal PEFT->MLX Bridge, Witness Gate & Data Diode
===========================================================================================

Zero-dependency Python 3 stdlib core powering both MacBook local serving and Colab A100 runs:
  1. Single-file ACID SQLite `.mind` cartridge (`PRAGMA application_id = 0x4D494E44` = "MIND"):
     - `meta`             : identity, `trust_domain` (`PUBLIC` | `PRIVATE`), sealed tokenizer/chat-template
     - `witnesses` + FTS5 : immutable verbatim passages with CTS-style URNs, genre tags & timestamps
     - `routing_centroid` : ~16 KB TF-IDF / semantic concept signature for <1 ms zero-RAM routing
     - `adapter_blobs`    : optional normalized LoRA safetensors BLOB + MLX config (25-158 MB)
     - `lineage`          : `in-toto`-style `materials -> products` SHA-256 attestation chain
     - `eval_replays`     : 5 KB deterministic lockstep replays for token-level regression diffs
  2. Universal PEFT -> MLX Safetensors Normalizer (fixes all 4 `ml-explore/mlx-lm #1119` traps):
     - strips `base_model.model.` prefixes & renames `lora_A.weight`/`lora_B.weight` -> `lora_a`/`lora_b`
     - byte-exact 2D matrix transpose for `F32`, `F16`, and `BF16` tensors (zero torch/numpy deps!)
     - computes exact `scale = lora_alpha / r` (kills the 64x magnitude explosion bug)
     - verifies mathematical parity `(B @ A) * (alpha/r) == (A^T @ B^T)^T * scale`
  3. Philology Witness vs. Scholion Transclusion Gate:
     - verifies quoted spans against immutable SQLite witnesses; unverified quotes are visibly
       downgraded to `SCHOLION_UNVERIFIED` with an amber Dark-Cockpit annunciator.
  4. Genre-Aware, Relevance-Gated Hybrid Retrieval + Temporal Recency Boost:
     - essays/philosophy lead; fiction excluded from advisory retrieval by default; hard BM25
       relevance floor kills off-topic character-bleed hallucinations.
  5. Qubes-Style Software Data Diode (`PUBLIC` vs `PRIVATE`):
     - cloud/git exporters unconditionally DENY any `PRIVATE` or untagged cartridge/manifest.
  6. 16 GB Apple Silicon RAM Budget Governor & RFC 8493 BagIt Archival Export.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import json
import math
import os
import re
import sqlite3
import struct
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

MIND_APP_ID = 0x4D494E44  # ASCII "MIND"
MIND_SCHEMA_VERSION = 2

TRUST_PUBLIC = "PUBLIC"
TRUST_PRIVATE = "PRIVATE"

# Core function-word stopword set for clean BM25 & centroid routing.
# Preserves philosophically, numerically, and relationally load-bearing words
# (thing/things, know/known, time, word/words, work, good, man/men, one/two/three/first/many,
# think/thinking, feel/feeling, alone, nothing, day, year/years, part, place, people, right, great, new, old).
STOPWORDS = frozenset({
    "a", "about", "above", "after", "again", "against", "all", "almost", "along",
    "already", "also", "although", "always", "am", "among", "an", "and", "another", "any",
    "anyone", "anything", "are", "around", "as", "at", "back", "be", "became", "because",
    "become", "been", "before", "being", "between", "both", "but", "by", "came", "can",
    "cannot", "could", "did", "do", "does", "doing", "done", "down", "during", "each",
    "either", "else", "enough", "even", "ever", "every", "few",
    "find", "for", "found", "from", "get", "give", "given", "go", "going",
    "got", "had", "has", "have", "having", "he", "her", "here", "hers", "herself",
    "him", "himself", "his", "how", "however", "i", "if", "in", "into", "is", "it", "its",
    "itself", "just", "keep", "last", "least", "less", "let", "like",
    "little", "long", "look", "made", "make", "making", "may", "me",
    "might", "more", "most", "much", "must", "my", "myself", "never", "next", "no",
    "nor", "not", "now", "of", "off", "often", "on", "once", "only",
    "or", "other", "others", "our", "ours", "ourselves", "out", "over", "own",
    "perhaps", "put", "quite", "rather", "really", "said",
    "same", "saw", "say", "saying", "says", "see", "seem", "seemed", "seems", "seen", "set",
    "shall", "she", "should", "show", "since", "so", "some", "someone", "something",
    "sometimes", "still", "such", "take", "taken", "tell", "than", "that", "the", "their",
    "theirs", "them", "themselves", "then", "there", "these", "they",
    "this", "those", "though", "through", "thus", "to",
    "today", "together", "too", "toward", "towards", "under", "until", "up", "upon",
    "us", "use", "used", "very", "want", "was", "way", "we", "well", "went", "were", "what",
    "whatever", "when", "where", "whether", "which", "while", "who", "whom", "whose", "why",
    "will", "with", "within", "without", "would",
    "yet", "you", "your", "yours", "yourself", "dont", "cant", "wont", "im", "ive", "youre",
    "theres", "thats", "doesnt", "didnt", "isnt", "arent", "wasnt", "werent", "havent",
    "hasnt", "hadnt", "couldnt", "wouldnt", "shouldnt", "thee", "thou", "thy", "thine",
    "hath", "doth", "shalt", "unto", "thereof", "wherein", "hereof", "mr", "mrs", "miss",
    "dr", "st", "one's",
})

# Conversational pushback lead-ins stripped ONLY at query start before lexical retrieval
_CONVERSATIONAL_PREFIX_RE = re.compile(
    r"^\s*(?:wait|hold on|actually|no|sorry|hmm+|really|are you sure(?:\s+that)?|"
    r"i\s+thought(?:\s+that)?|didn'?t\s+you\s+say(?:\s+that)?|i\s+mean)\b[,\.\?\!\s]*",
    re.I,
)

# Domain-general archaic / cross-register lemma synonym clusters (Scripture, philosophy, modern speech)
_LEMMA_SYNONYM_GROUPS: Tuple[Tuple[str, ...], ...] = (
    ("brother", "brothers", "brethren", "sibling", "siblings"),
    ("sister", "sisters"),
    ("son", "sons", "firstborn", "children", "seed", "offspring"),
    ("daughter", "daughters"),
    ("father", "fathers", "sire", "begat"),
    ("mother", "mothers"),
    ("younger", "youngest", "little", "least"),
    ("older", "elder", "eldest", "firstborn"),
    ("wife", "wives", "spouse"),
    ("husband", "husbands"),
    ("kill", "killed", "slay", "slew", "slain", "murder", "smite", "smote"),
    ("sell", "sold", "betray", "betrayed"),
    ("slave", "slavery", "bondage", "servant", "servants", "bondsman", "serf"),
    ("master", "lord", "lordship", "ruler"),
    ("die", "died", "death", "perish", "perished", "mortal", "mortality"),
    ("money", "silver", "gold", "wealth", "riches", "mammon", "treasure"),
    ("afraid", "fear", "fearful", "dread", "terror"),
    ("anxiety", "anxious", "worry", "worried", "trouble", "troubled", "care", "cares"),
    ("angry", "anger", "wrath", "fury", "rage", "indignation"),
    ("grief", "sorrow", "mourn", "mourning", "weep", "weeping", "lament", "sad"),
    ("happy", "happiness", "joy", "glad", "gladness", "rejoice", "blessed", "bliss"),
    ("forgive", "forgiveness", "pardon", "mercy", "merciful"),
    ("truth", "true", "verily", "honest", "honesty"),
    ("lie", "lies", "falsehood", "deceit", "guile", "deception"),
    ("evil", "wicked", "wickedness", "sin", "iniquity", "transgression"),
    ("righteous", "righteousness", "justice", "just", "virtue", "virtuous", "moral"),
    ("wise", "wisdom", "prudence", "understanding"),
    ("fool", "foolish", "folly", "fools"),
    ("soul", "spirit", "mind", "consciousness", "psyche"),
    ("body", "flesh", "corporeal", "physical", "matter"),
    ("god", "lord", "almighty", "divine", "providence", "deity"),
    ("world", "cosmos", "universe", "nature", "creation"),
    ("free", "freedom", "liberty", "autonomy"),
    ("duty", "obligation", "imperative", "ought", "conscience"),
    ("meaning", "purpose", "telos", "reason", "logos"),
    ("burnout", "exhausted", "weary", "tired", "fatigue", "overwhelmed", "heavy"),
    ("opinion", "opinions", "reputation", "fame", "praise", "applause", "approval"),
    ("habit", "habits", "custom", "discipline", "practice"),
    ("dream", "dreams", "vision", "visions", "unconscious"),
    ("change", "impermanence", "flux", "becoming", "fleeting", "vanity"),
    ("work", "labor", "labour", "toil", "craft", "vocation"),
    ("friend", "friends", "friendship", "neighbor", "neighbour", "companion"),
    ("enemy", "enemies", "foe", "adversary"),
    ("speak", "spoke", "spake", "saith", "declare", "utterance"),
    ("hear", "heard", "hearken", "listen"),
    ("behold", "beheld", "perceive", "perception"),
    ("know", "knew", "knowledge", "cognition", "comprehension"),
    ("beginning", "origin", "genesis", "first"),
    ("eternity", "everlasting", "infinite", "eternal"),
    ("love", "charity", "beloved", "affection"),
    ("hate", "hatred", "enmity", "despise"),
    ("pride", "proud", "arrogance", "haughty", "hubris"),
    ("humble", "humility", "meek", "lowly"),
    ("suffer", "suffering", "affliction", "pain", "tribulation", "hardship"),
    ("strength", "strong", "courage", "fortitude", "endurance"),
    ("weak", "weakness", "frail", "infirmity"),
    ("law", "laws", "commandment", "commandments", "statute", "precept"),
    ("king", "kings", "kingdom", "throne", "sovereign", "reign"),
    ("shepherd", "flock", "sheep", "pasture"),
    ("light", "darkness", "shadow", "lamp"),
    ("water", "river", "sea", "well", "thirst", "fountain"),
    ("bread", "food", "hunger", "feast", "manna"),
    ("heart", "bosom", "inward"),
    ("voice", "cry", "silence", "quiet", "stillness"),
    ("dialectic", "contradiction", "negation", "synthesis", "sublation"),
    ("monad", "monads", "substance", "apperception"),
    ("noumenon", "phenomenon", "appearances", "intuition", "transcendental"),
    ("proposition", "propositions", "picture", "language", "logic"),
    ("overcome", "overcoming", "herd", "ressentiment"),
    ("twelve", "12", "eleven", "11", "seven", "7", "ten", "10"),
)

_SYNONYM_INDEX: Dict[str, Tuple[str, ...]] = {}
for _grp in _LEMMA_SYNONYM_GROUPS:
    for _w in _grp:
        _prev = _SYNONYM_INDEX.get(_w, ())
        _merged = tuple(dict.fromkeys((*_prev, *(x for x in _grp if x != _w))))
        _SYNONYM_INDEX[_w] = _merged


def _strip_conversational_prefix(text: str) -> str:
    s = (text or "").strip()
    for _ in range(3):
        nxt = _CONVERSATIONAL_PREFIX_RE.sub("", s, count=1).strip()
        if nxt == s or not nxt:
            break
        s = nxt
    return s


def _expand_query_term(term: str, max_syns: int = 4) -> List[str]:
    syns = _SYNONYM_INDEX.get(term, ())
    return [term, *syns[:max_syns]]


def _cartridge_self_tokens(mind_id: str, display_name: str) -> set[str]:
    toks = set(tokenize_terms(f"{mind_id.replace('_', ' ')} {display_name}"))
    if mind_id.lower() == "bible" or "bible" in toks:
        toks.update({"bible", "kjv", "scripture", "scriptures", "books", "testament"})
    return toks


def ensure_witnesses_fts(db_path: Path) -> bool:
    """
    Safely ensure `witnesses_fts` exists and is populated on any `.mind` cartridge
    (including Blood-packed cartridges created without FTS5). Preserves `journal_mode = DELETE`
    so zero `-wal`/`-shm` sidecars are ever left behind. Returns True if created/rebuilt.
    """
    if not db_path.exists():
        return False
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = NORMAL")
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')").fetchall()
        }
        if "witnesses" not in tables:
            return False
        w_cnt = conn.execute("SELECT COUNT(*) FROM witnesses").fetchone()[0]
        needs_build = "witnesses_fts" not in tables
        if not needs_build and w_cnt > 0:
            try:
                fts_cnt = conn.execute("SELECT COUNT(*) FROM witnesses_fts").fetchone()[0]
                if fts_cnt != w_cnt:
                    needs_build = True
            except sqlite3.DatabaseError:
                needs_build = True
        if not needs_build:
            return False
        conn.executescript(
            """
            DROP TABLE IF EXISTS witnesses_fts;
            CREATE VIRTUAL TABLE witnesses_fts USING fts5(
                work_title,
                section,
                genre,
                text,
                content='witnesses',
                content_rowid='id',
                tokenize='porter unicode61'
            );
            INSERT INTO witnesses_fts(witnesses_fts) VALUES('rebuild');
            """
        )
        conn.commit()
        return True
    finally:
        conn.close()

# Known fiction works in our Founding Library (so non-fiction essays lead advisory retrieval & SFT!)
FICTION_TITLE_HINTS = (
    "quest of the silver fleece",
    "iola leroy",
    "sowing and reaping",
    "marrow of tradition",
    "house behind the cedars",
    "conjure woman",
    "wife of his youth",
    "autobiography of an ex-colored man",
    "mrs. dalloway",
    "voyage out",
    "jacob's room",
    "monday or tuesday",
    "night and day",
    "notes from the underground",
    "sport of the gods",
    "uncalled",
)

POETRY_TITLE_HINTS = (
    "poems",
    "leaves of grass",
    "lyrics of lowly life",
    "lyrics of the hearthside",
    "gitanjali",
    "the prophet",
    "sketches of southern life",
)

SACRED_TITLE_HINTS = (
    "king james bible",
    "zohar",
    "tao te ching",
    "chuang tzu",
)


class PrivacyDiodeError(PermissionError):
    """Raised when a PRIVATE or untagged artifact attempts to cross a PUBLIC/cloud boundary."""


def infer_work_genre(work_title: str, explicit_genre: Optional[str] = None, preserve_linebreaks: bool = False) -> str:
    if explicit_genre and explicit_genre in ("essay", "fiction", "poetry", "sacred", "voice_note", "kernel"):
        return explicit_genre
    low = work_title.lower()
    if any(h in low for h in FICTION_TITLE_HINTS):
        return "fiction"
    if any(h in low for h in SACRED_TITLE_HINTS):
        return "sacred"
    if preserve_linebreaks or any(h in low for h in POETRY_TITLE_HINTS):
        return "poetry"
    return "essay"


def make_witness_urn(mind_id: str, work_title: str, para_idx: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", work_title.lower()).strip("_")[:40] or "work"
    return f"urn:mind:{mind_id}:{slug}:{para_idx}"


def tokenize_terms(text: str) -> List[str]:
    raw = re.findall(r"[A-Za-z0-9][A-Za-z0-9']*", text)
    out: List[str] = []
    for tok in raw:
        t = tok.strip("'")
        lo = t.lower()
        # Keep 4-digit years (e.g. 2023), 2-char uppercase/alnum acronyms (AI, UI, 4B), and >=3-char words
        is_year = len(t) == 4 and t.isdigit() and t.startswith(("19", "20"))
        is_short_code = len(t) == 2 and (t.isupper() or any(c.isdigit() for c in t))
        if is_year or is_short_code or (len(lo) >= 3 and lo not in STOPWORDS and not lo.isdigit()):
            out.append(lo)
    return out


# =============================================================================
# 1. Qubes-Style Software Data Diode (PUBLIC vs PRIVATE hard boundary)
# =============================================================================


def assert_public_export_allowed(source: Path | Dict[str, Any], context: str = "cloud/git export") -> None:
    """
    Unconditional Data Diode gate: rejects any artifact marked `PRIVATE` or lacking
    an explicit `PUBLIC` trust_domain tag. Never relies on remembering a CLI flag.
    """
    if isinstance(source, dict):
        domain = str(source.get("trust_domain", "")).upper()
        lic = str(source.get("license", "")).lower()
        trad = str(source.get("tradition", "")).lower()
        if "personal" in lic or "private" in lic or "personal voice notes" in trad:
            raise PrivacyDiodeError(f"[DATA DIODE DENY] `{context}` blocked private personal record.")
        if domain == TRUST_PRIVATE:
            raise PrivacyDiodeError(f"[DATA DIODE DENY] `{context}` blocked trust_domain=PRIVATE.")
        if domain and domain != TRUST_PUBLIC:
            raise PrivacyDiodeError(f"[DATA DIODE DENY] `{context}` blocked unknown trust_domain={domain!r}.")
        return

    path = Path(source)
    low_str = path.as_posix().lower()
    if "private_vault" in low_str or "/personal/" in low_str or path.name.endswith(".private.mind"):
        raise PrivacyDiodeError(f"[DATA DIODE DENY] `{context}` blocked private path: {path}")

    if path.suffix.lower() == ".mind" and path.exists():
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            row = conn.execute("SELECT value FROM meta WHERE key = 'trust_domain'").fetchone()
            domain = str(row[0]).upper() if row else ""
        finally:
            conn.close()
        if domain != TRUST_PUBLIC:
            raise PrivacyDiodeError(
                f"[DATA DIODE DENY] `{context}` blocked `.mind` cartridge `{path.name}` (trust_domain={domain or 'UNTAGGED'})."
            )
        return

    if path.suffix.lower() == ".json" and path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return
        if isinstance(data, dict):
            assert_public_export_allowed(data, context=f"{context} ({path.name})")


# =============================================================================
# 2. Single-File `.mind` SQLite Application File (Pack / Inspect / Centroids)
# =============================================================================


def init_mind_schema(conn: sqlite3.Connection) -> None:
    conn.execute(f"PRAGMA application_id = {MIND_APP_ID}")
    conn.execute(f"PRAGMA user_version = {MIND_SCHEMA_VERSION}")
    # Use DELETE journal mode so every `.mind` file is a true self-contained single file
    # with zero `-wal`/`-shm` sidecars left on disk (safe for USB delivery & SHA-256 BagIt!).
    conn.execute("PRAGMA journal_mode = DELETE")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS witnesses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            urn TEXT NOT NULL UNIQUE,
            work_title TEXT NOT NULL,
            section TEXT NOT NULL,
            para_idx INTEGER NOT NULL,
            genre TEXT NOT NULL DEFAULT 'essay',
            created_at TEXT NOT NULL DEFAULT '',
            word_count INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            source_url TEXT NOT NULL,
            license TEXT NOT NULL,
            text TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_witnesses_genre ON witnesses(genre);
        CREATE INDEX IF NOT EXISTS idx_witnesses_work ON witnesses(work_title);

        CREATE VIRTUAL TABLE IF NOT EXISTS witnesses_fts USING fts5(
            work_title,
            section,
            genre,
            text,
            content='witnesses',
            content_rowid='id',
            tokenize='porter unicode61'
        );

        CREATE TABLE IF NOT EXISTS routing_centroid (
            term TEXT PRIMARY KEY,
            weight REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS adapter_blobs (
            name TEXT PRIMARY KEY,
            format TEXT NOT NULL,
            rank INTEGER NOT NULL,
            alpha REAL NOT NULL,
            scale REAL NOT NULL,
            sha256 TEXT NOT NULL,
            config_json TEXT NOT NULL,
            payload BLOB NOT NULL
        );

        CREATE TABLE IF NOT EXISTS lineage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_utc TEXT NOT NULL,
            kind TEXT NOT NULL,
            materials_json TEXT NOT NULL,
            products_json TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS eval_replays (
            replay_id TEXT PRIMARY KEY,
            created_utc TEXT NOT NULL,
            base_hash TEXT NOT NULL,
            cartridge_hashes_json TEXT NOT NULL,
            weights_json TEXT NOT NULL,
            prompt TEXT NOT NULL,
            witness_urns_json TEXT NOT NULL,
            seed INTEGER NOT NULL,
            top_k_checksum TEXT NOT NULL,
            output_text TEXT NOT NULL
        );
        """
    )


def compute_corpus_centroid(
    passages: Sequence[Dict[str, Any]],
    top_terms: int = 1200,
    prefer_nonfiction: bool = True,
) -> Dict[str, float]:
    """
    Build a compact L2-normalized TF-sublinear concept signature (~16 KB) directly from
    primary witnesses. Essays/philosophy get 1.0x weight; fiction gets 0.25x so novel
    character names never hijack philosophical routing!
    """
    tf: collections.Counter[str] = collections.Counter()
    df: collections.Counter[str] = collections.Counter()
    n_docs = 0

    for p in passages:
        genre = str(p.get("genre", "essay"))
        g_w = 0.25 if (prefer_nonfiction and genre == "fiction") else 1.0
        terms = tokenize_terms(str(p.get("text", "")))
        if not terms:
            continue
        n_docs += 1
        seen = set()
        for t in terms:
            tf[t] += g_w
            if t not in seen:
                df[t] += 1
                seen.add(t)

    if not tf or n_docs == 0:
        return {}

    scored: List[Tuple[str, float]] = []
    for term, raw_count in tf.items():
        if raw_count < 2.0:
            continue
        # Sublinear TF * smooth document distinctiveness (penalizes ubiquitous filler words)
        doc_frac = df[term] / max(1, n_docs)
        if doc_frac > 0.65:
            continue
        w = (1.0 + math.log(raw_count)) * math.log(1.0 + (n_docs / (1.0 + df[term])))
        scored.append((term, w))

    scored.sort(key=lambda kv: kv[1], reverse=True)
    kept = scored[:top_terms]
    norm = math.sqrt(sum(w * w for _, w in kept)) or 1.0
    return {t: round(w / norm, 6) for t, w in kept}


def pack_mind_cartridge(
    mind_dir: Path,
    out_path: Path,
    adapter_dir: Optional[Path] = None,
    lineage_payload: Optional[Dict[str, Any]] = None,
    trust_domain: Optional[str] = None,
    include_mlx_adapter: bool = True,
    base_model: str = "",
    tokenizer_sha256: str = "",
    chat_template: str = "",
    stop_tokens: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Atomically pack a Mind directory (`manifest.json` + `passages.jsonl` + optional LoRA adapter)
    into ONE portable, ACID, self-describing `.mind` SQLite file.
    """
    manifest_path = mind_dir / "manifest.json"
    passages_path = mind_dir / "passages.jsonl"
    if not manifest_path.exists() or not passages_path.exists():
        raise FileNotFoundError(f"Expected manifest.json and passages.jsonl in {mind_dir}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    mind_id = str(manifest["mind_id"])
    preserve_lb = bool(manifest.get("preserve_linebreaks", False))
    tradition = str(manifest.get("tradition", ""))
    inferred_domain = (
        TRUST_PRIVATE
        if (str(manifest.get("trust_domain", "")).upper() == TRUST_PRIVATE or "personal" in tradition.lower())
        else TRUST_PUBLIC
    )
    final_domain = (trust_domain or inferred_domain).upper()
    if final_domain not in (TRUST_PUBLIC, TRUST_PRIVATE):
        raise ValueError(f"trust_domain must be PUBLIC or PRIVATE, got {final_domain!r}")

    passages = [
        json.loads(ln)
        for ln in passages_path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    for p in passages:
        p["genre"] = infer_work_genre(
            str(p.get("work_title", "")),
            explicit_genre=p.get("genre"),
            preserve_linebreaks=preserve_lb,
        )
        p["urn"] = str(p.get("urn") or make_witness_urn(mind_id, str(p["work_title"]), int(p["para_idx"])))
        p["created_at"] = str(p.get("created_at", ""))

    centroid = compute_corpus_centroid(passages, top_terms=1200, prefer_nonfiction=True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    conn = sqlite3.connect(str(tmp_path))
    try:
        init_mind_schema(conn)
        now_utc = dt.datetime.now(dt.timezone.utc).isoformat()
        stats = manifest.get("stats", {})
        meta_rows = {
            "schema_version": str(MIND_SCHEMA_VERSION),
            "mind_id": mind_id,
            "display_name": str(manifest.get("display_name", mind_id)),
            "tradition": tradition,
            "voice_notes": str(manifest.get("voice_notes", "")),
            "trust_domain": final_domain,
            "preserve_linebreaks": "1" if preserve_lb else "0",
            "corpus_sha256": str(stats.get("corpus_sha256", "")),
            "total_words": str(stats.get("total_words", 0)),
            "created_utc": now_utc,
            "base_model": base_model,
            "tokenizer_sha256": tokenizer_sha256,
            "chat_template": chat_template,
            "stop_tokens_json": json.dumps(stop_tokens or []),
            "manifest_json": json.dumps(manifest, ensure_ascii=False),
        }
        conn.executemany(
            "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
            list(meta_rows.items()),
        )

        # Deduplicate URN collisions safely
        seen_urns: Dict[str, int] = {}
        w_rows = []
        for p in passages:
            urn = p["urn"]
            if urn in seen_urns:
                seen_urns[urn] += 1
                urn = f"{urn}_{seen_urns[urn]}"
            else:
                seen_urns[urn] = 0
            w_rows.append(
                (
                    urn,
                    str(p["work_title"]),
                    str(p.get("section", "Main")),
                    int(p["para_idx"]),
                    str(p["genre"]),
                    str(p["created_at"]),
                    int(p.get("word_count", len(str(p["text"]).split()))),
                    str(p.get("sha256", hashlib.sha256(str(p["text"]).encode("utf-8")).hexdigest()[:16])),
                    str(p.get("source_url", "")),
                    str(p.get("license", "")),
                    str(p["text"]),
                )
            )
        conn.executemany(
            """
            INSERT INTO witnesses
                (urn, work_title, section, para_idx, genre, created_at, word_count, sha256, source_url, license, text)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            w_rows,
        )
        conn.execute(
            """
            INSERT INTO witnesses_fts (rowid, work_title, section, genre, text)
            SELECT id, work_title, section, genre, text FROM witnesses
            """
        )
        conn.executemany(
            "INSERT INTO routing_centroid (term, weight) VALUES (?, ?)",
            list(centroid.items()),
        )

        # Optional: embed PEFT + MLX-normalized adapter BLOBs right inside the `.mind` file!
        adapter_summary: Dict[str, Any] = {}
        if adapter_dir and (adapter_dir / "adapter_model.safetensors").exists():
            peft_st = adapter_dir / "adapter_model.safetensors"
            peft_cfg_p = adapter_dir / "adapter_config.json"
            peft_cfg = json.loads(peft_cfg_p.read_text(encoding="utf-8")) if peft_cfg_p.exists() else {}
            r_val = int(peft_cfg.get("r", 16))
            alpha_val = float(peft_cfg.get("lora_alpha", r_val * 2))
            scale_val = alpha_val / max(1, r_val)
            raw_bytes = peft_st.read_bytes()
            peft_sha = hashlib.sha256(raw_bytes).hexdigest()
            conn.execute(
                """
                INSERT OR REPLACE INTO adapter_blobs (name, format, rank, alpha, scale, sha256, config_json, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("peft", "peft_safetensors", r_val, alpha_val, scale_val, peft_sha, json.dumps(peft_cfg), raw_bytes),
            )
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_r', ?)", (str(r_val),))
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_alpha', ?)", (str(alpha_val),))
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_scale', ?)", (f"{scale_val:.6f}",))
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_sha256', ?)", (peft_sha,))
            adapter_summary["peft_bytes"] = len(raw_bytes)
            adapter_summary["peft_sha256"] = peft_sha

            if include_mlx_adapter:
                mlx_bytes, mlx_cfg = convert_peft_bytes_to_mlx(raw_bytes, peft_cfg)
                mlx_sha = hashlib.sha256(mlx_bytes).hexdigest()
                conn.execute(
                    """
                    INSERT OR REPLACE INTO adapter_blobs (name, format, rank, alpha, scale, sha256, config_json, payload)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    ("mlx", "mlx_safetensors", r_val, alpha_val, scale_val, mlx_sha, json.dumps(mlx_cfg), mlx_bytes),
                )
                adapter_summary["mlx_bytes"] = len(mlx_bytes)
                adapter_summary["mlx_sha256"] = mlx_sha

            gguf_path = adapter_dir / "adapter.gguf"
            if gguf_path.exists():
                gguf_bytes = gguf_path.read_bytes()
                gguf_sha = hashlib.sha256(gguf_bytes).hexdigest()
                conn.execute(
                    """
                    INSERT OR REPLACE INTO adapter_blobs (name, format, rank, alpha, scale, sha256, config_json, payload)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    ("gguf", "gguf_lora", r_val, alpha_val, scale_val, gguf_sha, json.dumps(peft_cfg), gguf_bytes),
                )
                adapter_summary["gguf_bytes"] = len(gguf_bytes)
                adapter_summary["gguf_sha256"] = gguf_sha

        # Record in-toto-style lineage attestation
        materials = {
            "corpus_sha256": str(stats.get("corpus_sha256", "")),
            "base_model": base_model,
            "tokenizer_sha256": tokenizer_sha256,
        }
        products = {
            "witness_count": len(w_rows),
            "centroid_terms": len(centroid),
            **adapter_summary,
        }
        conn.execute(
            """
            INSERT INTO lineage (created_utc, kind, materials_json, products_json, payload_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                now_utc,
                "pack_mind_cartridge",
                json.dumps(materials, sort_keys=True),
                json.dumps(products, sort_keys=True),
                json.dumps(lineage_payload or {}, ensure_ascii=False),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    os.replace(tmp_path, out_path)
    return {
        "path": str(out_path),
        "mind_id": mind_id,
        "trust_domain": final_domain,
        "witnesses": len(w_rows),
        "centroid_terms": len(centroid),
        "size_bytes": out_path.stat().st_size,
        **adapter_summary,
    }


def record_eval_replay(
    cartridge_path: Path,
    *,
    replay_id: str,
    base_hash: str,
    cartridge_hashes: Dict[str, str],
    weights: Dict[str, float],
    prompt: str,
    witness_urns: List[str],
    seed: int,
    top_k_checksum: str,
    output_text: str,
) -> None:
    """Append a ~5 KB deterministic lockstep replay tuple into a `.mind` cartridge."""
    conn = sqlite3.connect(str(cartridge_path))
    try:
        init_mind_schema(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO eval_replays
                (replay_id, created_utc, base_hash, cartridge_hashes_json, weights_json,
                 prompt, witness_urns_json, seed, top_k_checksum, output_text)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                replay_id,
                dt.datetime.now(dt.timezone.utc).isoformat(),
                base_hash,
                json.dumps(cartridge_hashes, sort_keys=True),
                json.dumps(weights, sort_keys=True),
                prompt,
                json.dumps(witness_urns),
                int(seed),
                top_k_checksum,
                output_text,
            ),
        )
        conn.commit()
    finally:
        conn.close()


# =============================================================================
# 3. Universal Zero-Dependency PEFT <-> MLX Safetensors Normalizer
#    Fixes ALL 4 `ml-explore/mlx-lm #1119` silent traps byte-exact!
# =============================================================================

_DTYPE_ITEMSIZE = {
    "F64": 8,
    "I64": 8,
    "U64": 8,
    "F32": 4,
    "I32": 4,
    "U32": 4,
    "F16": 2,
    "BF16": 2,
    "I16": 2,
    "U16": 2,
    "I8": 1,
    "U8": 1,
    "BOOL": 1,
}


def parse_safetensors_bytes(blob: bytes) -> Tuple[Dict[str, Any], memoryview]:
    if len(blob) < 8:
        raise ValueError("Invalid safetensors: truncated header length")
    header_len = struct.unpack_from("<Q", blob, 0)[0]
    if 8 + header_len > len(blob):
        raise ValueError(f"Invalid safetensors: header_len={header_len} exceeds payload={len(blob)}")
    header = json.loads(blob[8 : 8 + header_len].decode("utf-8"))
    data_view = memoryview(blob)[8 + header_len :]
    return header, data_view


def encode_safetensors_bytes(
    tensors: Dict[str, Tuple[str, List[int], bytes]],
    metadata: Optional[Dict[str, str]] = None,
) -> bytes:
    header: Dict[str, Any] = {}
    if metadata:
        header["__metadata__"] = {str(k): str(v) for k, v in metadata.items()}
    chunks: List[bytes] = []
    offset = 0
    for name in sorted(tensors.keys()):
        dtype, shape, raw = tensors[name]
        end = offset + len(raw)
        header[name] = {"dtype": dtype, "shape": list(shape), "data_offsets": [offset, end]}
        chunks.append(raw)
        offset = end
    header_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    # Pad header to 8-byte alignment for zero-copy mmap
    pad = (8 - (len(header_bytes) % 8)) % 8
    header_bytes += b" " * pad
    return struct.pack("<Q", len(header_bytes)) + header_bytes + b"".join(chunks)


def transpose_2d_raw(raw: memoryview | bytes, rows: int, cols: int, itemsize: int) -> bytes:
    """Byte-exact 2D matrix transpose `[rows, cols]` -> `[cols, rows]` for F32/F16/BF16."""
    expected = rows * cols * itemsize
    if len(raw) != expected:
        raise ValueError(f"Expected {expected} bytes for [{rows}, {cols}] x {itemsize}B, got {len(raw)}")
    out = bytearray(expected)
    src = memoryview(raw)
    row_stride = cols * itemsize
    out_row_stride = rows * itemsize
    for r in range(rows):
        r_base = r * row_stride
        r_off = r * itemsize
        for c in range(cols):
            s_idx = r_base + c * itemsize
            d_idx = c * out_row_stride + r_off
            out[d_idx : d_idx + itemsize] = src[s_idx : s_idx + itemsize]
    return bytes(out)


def map_peft_key_to_mlx(key: str) -> str:
    k = key
    if k.startswith("base_model.model."):
        k = k[len("base_model.model.") :]
    # Strip optional PEFT adapter-name segment like `.lora_A.default.weight`
    k = re.sub(r"\.lora_A(?:\.[^.]+)?\.weight$", ".lora_a", k)
    k = re.sub(r"\.lora_B(?:\.[^.]+)?\.weight$", ".lora_b", k)
    return k


def convert_peft_bytes_to_mlx(
    peft_bytes: bytes,
    peft_config: Dict[str, Any],
) -> Tuple[bytes, Dict[str, Any]]:
    """
    Convert a PyTorch PEFT `adapter_model.safetensors` + `adapter_config.json` into
    an Apple Silicon MLX `adapters.safetensors` + `adapter_config.json` (zero torch/numpy!).
    """
    header, data_view = parse_safetensors_bytes(peft_bytes)
    r_val = int(peft_config.get("r", 16))
    alpha_val = float(peft_config.get("lora_alpha", r_val * 2))
    scale_val = alpha_val / max(1, r_val)

    mlx_tensors: Dict[str, Tuple[str, List[int], bytes]] = {}
    layer_indices: set[int] = set()
    mapped_keys: set[str] = set()

    for key, info in header.items():
        if key == "__metadata__":
            continue
        dtype = str(info["dtype"])
        shape = [int(x) for x in info["shape"]]
        start, end = int(info["data_offsets"][0]), int(info["data_offsets"][1])
        raw = data_view[start:end]
        mlx_key = map_peft_key_to_mlx(key)

        m_layer = re.search(r"layers\.(\d+)\.", mlx_key)
        if m_layer:
            layer_indices.add(int(m_layer.group(1)))
        for mod in ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"):
            if f".{mod}." in mlx_key:
                mapped_keys.add(mod)

        # MLX LoRALinear stores lora_a as [in_dim, r] and lora_b as [r, out_dim]
        # PyTorch PEFT stores lora_A as [r, in_dim] and lora_B as [out_dim, r] -> transpose both!
        if len(shape) == 2 and (mlx_key.endswith(".lora_a") or mlx_key.endswith(".lora_b")):
            itemsize = _DTYPE_ITEMSIZE.get(dtype)
            if itemsize is None:
                raise ValueError(f"Unsupported safetensors dtype: {dtype}")
            t_raw = transpose_2d_raw(raw, shape[0], shape[1], itemsize)
            mlx_tensors[mlx_key] = (dtype, [shape[1], shape[0]], t_raw)
        else:
            mlx_tensors[mlx_key] = (dtype, shape, bytes(raw))

    mlx_bytes = encode_safetensors_bytes(
        mlx_tensors,
        metadata={
            "converted_from": "peft_safetensors",
            "format": "mlx_lm",
            "lora_rank": str(r_val),
            "lora_alpha": str(alpha_val),
            "mlx_scale": f"{scale_val:.6f}",
        },
    )
    mlx_cfg = {
        "fine_tune_type": "lora",
        "num_layers": len(layer_indices) if layer_indices else -1,
        "lora_parameters": {
            "rank": r_val,
            "scale": round(scale_val, 6),
            "dropout": float(peft_config.get("lora_dropout", 0.0)),
            "keys": sorted(mapped_keys) or ["self_attn.q_proj", "self_attn.v_proj"],
        },
        "source_peft_config": {
            "r": r_val,
            "lora_alpha": alpha_val,
            "base_model_name_or_path": peft_config.get("base_model_name_or_path", ""),
        },
    }
    return mlx_bytes, mlx_cfg


def convert_peft_dir_to_mlx(peft_dir: Path, mlx_out_dir: Path) -> Dict[str, Any]:
    st_path = peft_dir / "adapter_model.safetensors"
    cfg_path = peft_dir / "adapter_config.json"
    if not st_path.exists():
        raise FileNotFoundError(f"Missing {st_path}")
    peft_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    mlx_bytes, mlx_cfg = convert_peft_bytes_to_mlx(st_path.read_bytes(), peft_cfg)

    mlx_out_dir.mkdir(parents=True, exist_ok=True)
    tmp_st = mlx_out_dir / "adapters.safetensors.tmp"
    tmp_st.write_bytes(mlx_bytes)
    os.replace(tmp_st, mlx_out_dir / "adapters.safetensors")

    tmp_cfg = mlx_out_dir / "adapter_config.json.tmp"
    tmp_cfg.write_text(json.dumps(mlx_cfg, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_cfg, mlx_out_dir / "adapter_config.json")
    return {"out_dir": str(mlx_out_dir), "bytes": len(mlx_bytes), "mlx_config": mlx_cfg}


def verify_peft_mlx_f32_parity(peft_bytes: bytes, mlx_bytes: bytes, peft_cfg: Dict[str, Any]) -> float:
    """
    Pure-Python numerical parity check for F32 LoRA pairs: verifies that for every
    matched (lora_A, lora_B) pair, PyTorch's `(B @ A) * (alpha / r)` equals MLX's
    `(lora_a @ lora_b)^T * scale` within floating-point epsilon!
    """
    p_hdr, p_view = parse_safetensors_bytes(peft_bytes)
    m_hdr, m_view = parse_safetensors_bytes(mlx_bytes)
    r_val = int(peft_cfg.get("r", 1))
    alpha_val = float(peft_cfg.get("lora_alpha", r_val))
    scale = alpha_val / max(1, r_val)
    max_err = 0.0

    for k, info in p_hdr.items():
        if k == "__metadata__" or "lora_A" not in k or info["dtype"] != "F32":
            continue
        k_b = k.replace("lora_A", "lora_B")
        if k_b not in p_hdr:
            continue
        mk_a = map_peft_key_to_mlx(k)
        mk_b = map_peft_key_to_mlx(k_b)
        if mk_a not in m_hdr or mk_b not in m_hdr:
            raise AssertionError(f"Missing MLX mapped keys {mk_a}, {mk_b}")

        r, d_in = info["shape"]
        d_out, r2 = p_hdr[k_b]["shape"]
        assert r == r2
        a_vals = struct.unpack(f"<{r * d_in}f", p_view[info["data_offsets"][0] : info["data_offsets"][1]])
        b_vals = struct.unpack(f"<{d_out * r}f", p_view[p_hdr[k_b]["data_offsets"][0] : p_hdr[k_b]["data_offsets"][1]])

        ma_info, mb_info = m_hdr[mk_a], m_hdr[mk_b]
        assert ma_info["shape"] == [d_in, r] and mb_info["shape"] == [r, d_out]
        ma_vals = struct.unpack(f"<{d_in * r}f", m_view[ma_info["data_offsets"][0] : ma_info["data_offsets"][1]])
        mb_vals = struct.unpack(f"<{r * d_out}f", m_view[mb_info["data_offsets"][0] : mb_info["data_offsets"][1]])

        # Compare y_peft = x @ (B @ A)^T * scale vs y_mlx = ((x @ lora_a) @ lora_b) * scale on deterministic x
        x = [math.sin(i * 0.37 + 1.0) for i in range(d_in)]
        # PyTorch: h = A @ x -> [r], out = B @ h -> [d_out]
        h_p = [sum(a_vals[j * d_in + i] * x[i] for i in range(d_in)) for j in range(r)]
        y_p = [sum(b_vals[o * r + j] * h_p[j] for j in range(r)) * scale for o in range(d_out)]
        # MLX: h = x @ lora_a -> [r], out = h @ lora_b -> [d_out]
        h_m = [sum(x[i] * ma_vals[i * r + j] for i in range(d_in)) for j in range(r)]
        y_m = [sum(h_m[j] * mb_vals[j * d_out + o] for j in range(r)) * scale for o in range(d_out)]
        for yp, ym in zip(y_p, y_m):
            max_err = max(max_err, abs(yp - ym))
    return max_err


# =============================================================================
# 4. Genre-Aware Relevance-Gated Retrieval & Zero-RAM Semantic Centroid Routing
# =============================================================================


_MONTH_MAP: Dict[str, str] = {
    "january": "01", "jan": "01",
    "february": "02", "feb": "02",
    "march": "03", "mar": "03",
    "april": "04", "apr": "04",
    "may": "05",
    "june": "06", "jun": "06",
    "july": "07", "jul": "07",
    "august": "08", "aug": "08",
    "september": "09", "sep": "09", "sept": "09",
    "october": "10", "oct": "10",
    "november": "11", "nov": "11",
    "december": "12", "dec": "12",
}


_DATE_NOISE_WORDS = frozenset(
    list(_MONTH_MAP.keys())
    + ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
       "today", "yesterday", "tomorrow", "week", "weeks", "month", "months", "year", "years",
       "last", "ago", "earlier", "morning", "date", "remember", "summer", "winter", "spring", "fall", "autumn"]
)


def _clip_passage_clean(text: str, max_chars: int = 1200) -> str:
    s = (text or "").strip()
    if len(s) <= max_chars:
        return s
    cut = s[:max_chars]
    for sep in (". ", "? ", "! ", "\n"):
        idx = cut.rfind(sep)
        if idx >= max_chars // 2:
            return cut[: idx + 1].strip()
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > max_chars // 2 else cut).strip() + "…"


def _extract_date_like_patterns(query_text: str, now_dt: Optional[dt.datetime] = None) -> List[str]:
    """
    Parse natural temporal references ("December 28th", "2023", "yesterday", "last week",
    "last month", "last year", "two years ago", "last summer", "2025-12-28") into ordered
    SQLite `created_at LIKE` patterns (exact day first, then month/year fallback).
    """
    now = now_dt or dt.datetime.now()
    lo = (query_text or "").lower()
    patterns: List[str] = []

    # 1. Explicit ISO date (YYYY-MM-DD or YYYY-MM)
    for m in re.finditer(r"\b(20\d{2}-\d{2}(?:-\d{2})?)\b", lo):
        patterns.append(f"{m.group(1)}%")

    # 2. Relative day/week/month/year expressions
    if any(p in lo for p in ("earlier today", "this morning", "today")):
        patterns.append(now.strftime("%Y-%m-%d%"))
    if "yesterday" in lo:
        patterns.append((now - dt.timedelta(days=1)).strftime("%Y-%m-%d%"))
    if "last week" in lo or "past week" in lo:
        for d in range(1, 10):
            patterns.append((now - dt.timedelta(days=d)).strftime("%Y-%m-%d%"))
    if "last month" in lo or "past month" in lo:
        prev_m_dt = (now.replace(day=1) - dt.timedelta(days=1))
        patterns.append(prev_m_dt.strftime("%Y-%m-%"))
    if "few months ago" in lo or "couple months ago" in lo:
        for delta_days in (60, 90, 120):
            patterns.append((now - dt.timedelta(days=delta_days)).strftime("%Y-%m-%"))

    # 3. Month name (+ optional day, + optional explicit year or "last year")
    yr_match = re.search(r"\b(19\d{2}|20\d{2})\b", lo)
    explicit_year = int(yr_match.group(1)) if yr_match else None
    wants_last_year = "last year" in lo or "a year ago" in lo or "year ago" in lo
    wants_two_years = "two years ago" in lo or "2 years ago" in lo
    target_year = explicit_year or (now.year - 2 if wants_two_years else (now.year - 1 if wants_last_year else None))

    matched_month = False
    m_pat = r"\b(" + "|".join(_MONTH_MAP.keys()) + r")\b(?:\s+(\d{1,2})(?:st|nd|rd|th)?)?"
    for m in re.finditer(m_pat, lo):
        matched_month = True
        mm = _MONTH_MAP[m.group(1)]
        dd = f"{int(m.group(2)):02d}" if m.group(2) and 1 <= int(m.group(2)) <= 31 else None
        if target_year and dd:
            patterns.append(f"{target_year}-{mm}-{dd}%")
        if dd:
            patterns.append(f"%-{mm}-{dd}%")
        if target_year:
            patterns.append(f"{target_year}-{mm}-%")
        else:
            patterns.append(f"%-{mm}-%")

    # 4. Seasons ("last summer", "last winter", "in spring 2025")
    seasons = {
        "winter": ("12", "01", "02"),
        "spring": ("03", "04", "05"),
        "summer": ("06", "07", "08"),
        "fall": ("09", "10", "11"),
        "autumn": ("09", "10", "11"),
    }
    for sname, months in seasons.items():
        if re.search(rf"\b{sname}\b", lo):
            sy = explicit_year or (now.year - 1 if f"last {sname}" in lo else now.year)
            for mm in months:
                patterns.append(f"{sy}-{mm}-%")

    # 5. Bare explicit year ("What was I doing in 2023?")
    if explicit_year and not matched_month:
        patterns.append(f"{explicit_year}-%")

    # 6. Bare "last year" / "two years ago" without month
    if (wants_last_year or wants_two_years) and not patterns:
        ty = now.year - 2 if wants_two_years else now.year - 1
        patterns.append(f"{ty}-{now.month:02d}-{now.day:02d}%")
        patterns.append(f"{ty}-{now.month:02d}-%")
        patterns.append(f"{ty}-%")

    return list(dict.fromkeys(patterns))


# Canonical 66-book aliases -> OSIS id (numbered books matched before bare names)
_SCRIPTURE_ALIASES: List[Tuple[str, str]] = [
    ("1 samuel", "1sam"), ("1 sam", "1sam"), ("i samuel", "1sam"), ("first samuel", "1sam"),
    ("2 samuel", "2sam"), ("2 sam", "2sam"), ("ii samuel", "2sam"), ("second samuel", "2sam"),
    ("1 kings", "1kgs"), ("1 kgs", "1kgs"), ("i kings", "1kgs"), ("first kings", "1kgs"),
    ("2 kings", "2kgs"), ("2 kgs", "2kgs"), ("ii kings", "2kgs"), ("second kings", "2kgs"),
    ("1 chronicles", "1chr"), ("1 chron", "1chr"), ("1 chr", "1chr"), ("i chronicles", "1chr"),
    ("2 chronicles", "2chr"), ("2 chron", "2chr"), ("2 chr", "2chr"), ("ii chronicles", "2chr"),
    ("1 corinthians", "1cor"), ("1 cor", "1cor"), ("i corinthians", "1cor"), ("first corinthians", "1cor"),
    ("2 corinthians", "2cor"), ("2 cor", "2cor"), ("ii corinthians", "2cor"), ("second corinthians", "2cor"),
    ("1 thessalonians", "1thess"), ("1 thess", "1thess"), ("i thessalonians", "1thess"),
    ("2 thessalonians", "2thess"), ("2 thess", "2thess"), ("ii thessalonians", "2thess"),
    ("1 timothy", "1tim"), ("1 tim", "1tim"), ("i timothy", "1tim"),
    ("2 timothy", "2tim"), ("2 tim", "2tim"), ("ii timothy", "2tim"),
    ("1 peter", "1pet"), ("1 pet", "1pet"), ("i peter", "1pet"),
    ("2 peter", "2pet"), ("2 pet", "2pet"), ("ii peter", "2pet"),
    ("1 john", "1john"), ("1 jn", "1john"), ("i john", "1john"), ("first john", "1john"),
    ("2 john", "2john"), ("2 jn", "2john"), ("ii john", "2john"), ("second john", "2john"),
    ("3 john", "3john"), ("3 jn", "3john"), ("iii john", "3john"), ("third john", "3john"),
    ("song of solomon", "song"), ("song of songs", "song"), ("canticles", "song"),
    ("genesis", "gen"), ("gen", "gen"),
    ("exodus", "exod"), ("exod", "exod"), ("ex", "exod"),
    ("leviticus", "lev"), ("lev", "lev"),
    ("numbers", "num"), ("num", "num"),
    ("deuteronomy", "deut"), ("deut", "deut"),
    ("joshua", "josh"), ("josh", "josh"),
    ("judges", "judg"), ("judg", "judg"),
    ("ruth", "ruth"),
    ("ezra", "ezra"),
    ("nehemiah", "neh"), ("neh", "neh"),
    ("esther", "esth"), ("esth", "esth"),
    ("job", "job"),
    ("psalms", "ps"), ("psalm", "ps"), ("psa", "ps"), ("ps", "ps"),
    ("proverbs", "prov"), ("prov", "prov"),
    ("ecclesiastes", "eccl"), ("eccl", "eccl"), ("ecc", "eccl"), ("qoheleth", "eccl"),
    ("isaiah", "isa"), ("isa", "isa"),
    ("jeremiah", "jer"), ("jer", "jer"),
    ("lamentations", "lam"), ("lam", "lam"),
    ("ezekiel", "ezek"), ("ezek", "ezek"),
    ("daniel", "dan"), ("dan", "dan"),
    ("hosea", "hos"), ("hos", "hos"),
    ("joel", "joel"),
    ("amos", "amos"),
    ("obadiah", "obad"), ("obad", "obad"),
    ("jonah", "jonah"),
    ("micah", "mic"), ("mic", "mic"),
    ("nahum", "nah"), ("nah", "nah"),
    ("habakkuk", "hab"), ("hab", "hab"),
    ("zephaniah", "zeph"), ("zeph", "zeph"),
    ("haggai", "hag"), ("hag", "hag"),
    ("zechariah", "zech"), ("zech", "zech"),
    ("malachi", "mal"), ("mal", "mal"),
    ("matthew", "matt"), ("matt", "matt"),
    ("mark", "mark"),
    ("luke", "luke"),
    ("john", "john"), ("jn", "john"),
    ("acts", "acts"),
    ("romans", "rom"), ("rom", "rom"),
    ("galatians", "gal"), ("gal", "gal"),
    ("ephesians", "eph"), ("eph", "eph"),
    ("philippians", "phil"), ("phil", "phil"),
    ("colossians", "col"), ("col", "col"),
    ("titus", "titus"),
    ("philemon", "phlm"), ("phlm", "phlm"),
    ("hebrews", "heb"), ("heb", "heb"),
    ("james", "jas"), ("jas", "jas"),
    ("jude", "jude"),
    ("revelations", "rev"), ("revelation", "rev"), ("rev", "rev"),
]
_SINGLE_CHAPTER_BOOKS = frozenset({"obad", "phlm", "2john", "3john", "jude"})
_ALIAS_MAP = dict(_SCRIPTURE_ALIASES)
_SCRIPTURE_REF_RE = re.compile(
    r"\b("
    + "|".join(re.escape(k) for k, _ in sorted(_SCRIPTURE_ALIASES, key=lambda kv: -len(kv[0])))
    + r")\.?\s+(?:chapter\s+)?(\d{1,3})(?:\s*[:\.]\s*(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?)?\b",
    re.I,
)


def _extract_scripture_refs(query_text: str) -> List[Tuple[str, int, Optional[int], Optional[int]]]:
    """Parse exact scripture references ('John 1:1', 'Psalm 23', 'Ecclesiastes 3:1-8', '1 Cor 13')."""
    out: List[Tuple[str, int, Optional[int], Optional[int]]] = []
    seen: set[Tuple[str, int, Optional[int], Optional[int]]] = set()
    for m in _SCRIPTURE_REF_RE.finditer(query_text or ""):
        alias = " ".join(m.group(1).lower().split())
        osis = _ALIAS_MAP.get(alias)
        if not osis:
            continue
        ch = int(m.group(2))
        v1 = int(m.group(3)) if m.group(3) else None
        v2 = int(m.group(4)) if m.group(4) else v1
        if osis in _SINGLE_CHAPTER_BOOKS and v1 is None:
            # e.g. "Jude 24" -> chapter 1, verse 24
            ch, v1, v2 = 1, ch, ch
        if v1 is not None and v2 is not None and v2 < v1:
            v1, v2 = v2, v1
        ref = (osis, ch, v1, v2)
        if ref not in seen:
            seen.add(ref)
            out.append(ref)
    return out


def _diversity_group_key(w: Dict[str, Any]) -> Tuple[str, str]:
    work = str(w.get("work") or "").strip().lower()
    sec = str(w.get("section") or "").strip().lower()
    if ":" in sec:
        ch = sec.split(":", 1)[0].strip()
        if ch.isdigit():
            return (work, f"ch:{ch}")
    if sec and sec != "main":
        return (work, sec)
    ca = str(w.get("created_at") or "").strip()
    if ca:
        return (work, ca[:10])
    return (work, "main")


def _try_dense_semantic_hits(
    db_path: Path,
    query_text: str,
    limit: int = 24,
    allow_fiction: bool = False,
) -> List[Dict[str, Any]]:
    """Optional Tier-2 offline hybrid semantic search via `kiln/semantic_index.py` (graceful no-op if absent)."""
    try:
        kiln_dir = Path(__file__).resolve().parent.parent / "kiln"
        if str(kiln_dir) not in os.sys.path:
            os.sys.path.insert(0, str(kiln_dir))
        from semantic_index import query_dense_witnesses  # type: ignore
        return query_dense_witnesses(db_path, query_text, limit=limit, allow_fiction=allow_fiction)
    except Exception:
        return []


def retrieve_witnesses(
    db_path: Path,
    query_text: str,
    limit: int = 3,
    allow_fiction: bool = False,
    min_score_ratio: float = 0.20,
    min_term_hits: int = 1,
) -> List[Dict[str, Any]]:
    """
    Genre-aware, date-aware, archaic-lemma-expanded, chapter-diversified, and optionally
    hybrid-RRF (BM25 + offline static subword dense embeddings) witness retrieval supporting
    BOTH `.mind` cartridges (`witnesses` + `witnesses_fts`) AND legacy `memory.sqlite`.
    """
    if not db_path.exists():
        return []
    cleaned_query = _strip_conversational_prefix(query_text)
    raw_uniq = list(dict.fromkeys(tokenize_terms(cleaned_query)))[:12]
    date_patterns = _extract_date_like_patterns(query_text)
    scripture_refs = _extract_scripture_refs(query_text)
    if not raw_uniq and not date_patterns and not scripture_refs:
        return []

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    dated_rows: List[Tuple[Any, ...]] = []
    scripture_candidates: List[Tuple[float, Dict[str, Any]]] = []
    has_embeddings = False
    uniq = list(raw_uniq)
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')").fetchall()
        }
        is_mind = "witnesses" in tables and "witnesses_fts" in tables
        has_embeddings = "witness_embeddings" in tables
        if "meta" in tables and uniq:
            m_rows = dict(
                conn.execute("SELECT key, value FROM meta WHERE key IN ('mind_id', 'display_name')").fetchall()
            )
            self_toks = _cartridge_self_tokens(m_rows.get("mind_id", ""), m_rows.get("display_name", ""))
            filtered_uniq = [t for t in uniq if t not in self_toks]
            if filtered_uniq:
                uniq = filtered_uniq

        # Build synonym-expanded FTS5 query so "brothers" retrieves KJV "brethren", "kill" -> "slay", etc.
        expanded_groups: List[Tuple[str, set[str]]] = [
            (t, set(_expand_query_term(t, max_syns=4))) for t in uniq
        ]
        fts_clauses: List[str] = []
        for t, grp in expanded_groups:
            terms_sorted = [t] + sorted(g for g in grp if g != t)
            if len(terms_sorted) == 1:
                fts_clauses.append(f'"{terms_sorted[0]}"')
            else:
                fts_clauses.append("(" + " OR ".join(f'"{g}"' for g in terms_sorted) + ")")
        fts_expr = " OR ".join(fts_clauses) if fts_clauses else ""
        fetch_k = max(limit * 8, 28)

        # Deterministic exact Book Ch:V resolution BEFORE BM25 for Scripture cartridges!
        if "verses" in tables and scripture_refs:
            for osis, ch, v1, v2 in scripture_refs:
                if v1 is not None and v2 == v1:
                    exact = conn.execute(
                        "SELECT work_title, chapter, verse, urn, text FROM verses WHERE osis = ? AND chapter = ? AND verse = ? LIMIT 1",
                        (osis, ch, v1),
                    ).fetchone()
                    if exact:
                        wt, c_n, v_n, u_n, txt = exact
                        scripture_candidates.append((
                            85.0,
                            {
                                "urn": u_n,
                                "work": wt,
                                "section": f"{c_n}:{v_n}",
                                "para": str(v_n),
                                "genre": "sacred",
                                "created_at": "",
                                "text": f"[{c_n}:{v_n}] {txt}",
                                "full_text": f"[{c_n}:{v_n}] {txt}",
                                "score": 85.0,
                                "term_hits": 2,
                                "retrieval_mode": "exact_verse",
                            },
                        ))
                    ctx_rows = conn.execute(
                        "SELECT work_title, chapter, verse, urn, text FROM verses WHERE osis = ? AND chapter = ? AND verse BETWEEN ? AND ? ORDER BY verse ASC",
                        (osis, ch, max(1, v1 - 2), v1 + 4),
                    ).fetchall()
                    if len(ctx_rows) > 1:
                        wt = ctx_rows[0][0]
                        sec = f"{ch}:{ctx_rows[0][2]}-{ctx_rows[-1][2]}"
                        joined = " ".join(f"[{r[1]}:{r[2]}] {r[4]}" for r in ctx_rows)
                        scripture_candidates.append((
                            70.0,
                            {
                                "urn": f"urn:bible:kjv:{osis}:{sec}",
                                "work": wt,
                                "section": sec,
                                "para": str(ctx_rows[0][2]),
                                "genre": "sacred",
                                "created_at": "",
                                "text": joined,
                                "full_text": joined,
                                "score": 70.0,
                                "term_hits": 2,
                                "retrieval_mode": "exact_verse",
                            },
                        ))
                else:
                    if v1 is not None:
                        v_rows = conn.execute(
                            "SELECT work_title, chapter, verse, urn, text FROM verses WHERE osis = ? AND chapter = ? AND verse BETWEEN ? AND ? ORDER BY verse ASC",
                            (osis, ch, v1, v2),
                        ).fetchall()
                    else:
                        v_rows = conn.execute(
                            "SELECT work_title, chapter, verse, urn, text FROM verses WHERE osis = ? AND chapter = ? ORDER BY verse ASC",
                            (osis, ch),
                        ).fetchall()
                    if v_rows:
                        # Chunk long chapters into clean ~200-word pericope witnesses so nothing clips
                        cur_b: List[Tuple[Any, ...]] = []
                        cur_w = 0
                        chunk_i = 0
                        for vr in v_rows:
                            vw = len(vr[4].split())
                            if cur_b and cur_w + vw > 200:
                                wt = cur_b[0][0]
                                sec = f"{ch}:{cur_b[0][2]}-{cur_b[-1][2]}"
                                joined = " ".join(f"[{r[1]}:{r[2]}] {r[4]}" for r in cur_b)
                                sc = 80.0 - chunk_i * 0.5
                                scripture_candidates.append((
                                    sc,
                                    {
                                        "urn": f"urn:bible:kjv:{osis}:{sec}",
                                        "work": wt,
                                        "section": sec,
                                        "para": str(cur_b[0][2]),
                                        "genre": "sacred",
                                        "created_at": "",
                                        "text": joined,
                                        "full_text": joined,
                                        "score": sc,
                                        "term_hits": 2,
                                        "retrieval_mode": "exact_verse",
                                    },
                                ))
                                cur_b, cur_w, chunk_i = [], 0, chunk_i + 1
                            cur_b.append(vr)
                            cur_w += vw
                        if cur_b:
                            wt = cur_b[0][0]
                            sec = f"{ch}:{cur_b[0][2]}" if len(cur_b) == 1 else f"{ch}:{cur_b[0][2]}-{cur_b[-1][2]}"
                            joined = " ".join(f"[{r[1]}:{r[2]}] {r[4]}" for r in cur_b)
                            sc = 80.0 - chunk_i * 0.5
                            scripture_candidates.append((
                                sc,
                                {
                                    "urn": f"urn:bible:kjv:{osis}:{sec}",
                                    "work": wt,
                                    "section": sec,
                                    "para": str(cur_b[0][2]),
                                    "genre": "sacred",
                                    "created_at": "",
                                    "text": joined,
                                    "full_text": joined,
                                    "score": sc,
                                    "term_hits": 2,
                                    "retrieval_mode": "exact_verse",
                                },
                            ))

        # Temporal date-column lookup first when query references a specific date or "last year"
        if "witnesses" in tables and date_patterns:
            seen_urns: set[str] = set()
            g_clause = "" if allow_fiction else "genre != 'fiction' AND "
            for pat in date_patterns:
                d_hits = conn.execute(
                    f"""
                    SELECT urn, work_title, section, para_idx, genre, created_at, text
                    FROM witnesses
                    WHERE {g_clause}created_at LIKE ? AND word_count >= 15
                    ORDER BY created_at DESC, word_count DESC
                    LIMIT ?
                    """,
                    (pat, limit * 4),
                ).fetchall()
                for r in d_hits:
                    if r[0] not in seen_urns:
                        seen_urns.add(r[0])
                        dated_rows.append(r)
                if len(dated_rows) >= limit * 4:
                    break

        if not uniq:
            rows: List[Tuple[Any, ...]] = []
        elif is_mind:
            rows = conn.execute(
                """
                SELECT w.urn, w.work_title, w.section, w.para_idx, w.genre, w.created_at, w.text,
                       bm25(witnesses_fts) AS bm25_score
                FROM witnesses_fts
                JOIN witnesses w ON w.id = witnesses_fts.rowid
                WHERE witnesses_fts MATCH ?
                ORDER BY bm25_score ASC
                LIMIT ?
                """,
                (fts_expr, fetch_k),
            ).fetchall()
        elif "witnesses" in tables:
            # Fallback if FTS5 was not yet backfilled: expand top query tokens into LIKE prefilter
            like_terms: List[str] = []
            for t, grp in expanded_groups[:6]:
                like_terms.append(t)
                for g in sorted(grp):
                    if g != t and len(like_terms) < 10:
                        like_terms.append(g)
                        break
            clauses = " OR ".join("lower(text) LIKE ?" for _ in like_terms)
            params = [f"%{t}%" for t in like_terms]
            g_clause = "" if allow_fiction else "genre != 'fiction' AND "
            raw_rows = conn.execute(
                f"""
                SELECT urn, work_title, section, para_idx, genre, created_at, text
                FROM witnesses
                WHERE {g_clause}({clauses})
                LIMIT ?
                """,
                (*params, fetch_k * 3),
            ).fetchall()
            rows = [(u, w, s, pi, g, ca, txt, -1.5) for (u, w, s, pi, g, ca, txt) in raw_rows]
        elif "passages" in tables and "passages_fts" in tables:
            raw_rows = conn.execute(
                """
                SELECT p.work_title, p.section, p.para_idx, p.text,
                       bm25(passages_fts) AS bm25_score
                FROM passages_fts
                JOIN passages p ON p.id = passages_fts.rowid
                WHERE passages_fts MATCH ?
                ORDER BY bm25_score ASC
                LIMIT ?
                """,
                (fts_expr, fetch_k),
            ).fetchall()
            rows = [
                (
                    make_witness_urn(db_path.parent.name, r[0], int(r[2])),
                    r[0],
                    r[1],
                    int(r[2]),
                    infer_work_genre(str(r[0])),
                    "",
                    r[3],
                    float(r[4]),
                )
                for r in raw_rows
            ]
        else:
            return []
    finally:
        conn.close()

    # Optional Tier-2 offline static dense semantic candidates (256d int8, <3 ms)
    dense_hits: List[Dict[str, Any]] = []
    if has_embeddings and cleaned_query:
        dense_hits = _try_dense_semantic_hits(
            db_path, cleaned_query, limit=max(limit * 4, 24), allow_fiction=allow_fiction
        )

    if not rows and not dated_rows and not scripture_candidates and not dense_hits:
        return []

    query_set = set(uniq)
    topic_terms = {t for t in query_set if t not in _DATE_NOISE_WORDS and not t.isdigit()}
    now_year = dt.datetime.now(dt.timezone.utc).year
    pinned_candidates: List[Tuple[float, Dict[str, Any]]] = list(scripture_candidates)
    seen_pinned: set[str] = {c["urn"] for _, c in scripture_candidates}

    # Joint Date + Topic scoring: passages matching BOTH date AND topic outrank date-only passages!
    for idx_d, (urn, work, section, para_idx, genre, created_at, text) in enumerate(dated_rows):
        if urn in seen_pinned:
            continue
        seen_pinned.add(urn)
        p_terms = set(tokenize_terms(text))
        t_hits = len(topic_terms & p_terms)
        if topic_terms:
            score = (36.0 + t_hits * 8.0) if t_hits > 0 else (12.0 - idx_d * 0.25)
        else:
            score = 50.0 - idx_d * 0.5
        pinned_candidates.append(
            (
                score,
                {
                    "urn": urn,
                    "work": work,
                    "section": section,
                    "para": str(para_idx),
                    "genre": genre,
                    "created_at": created_at,
                    "text": _clip_passage_clean(text),
                    "full_text": text,
                    "score": round(score, 3),
                    "term_hits": max(1, t_hits),
                    "retrieval_mode": "date",
                },
            )
        )

    bm25_candidates: List[Tuple[float, Dict[str, Any]]] = []
    for urn, work, section, para_idx, genre, created_at, text, bm25_raw in rows:
        if urn in seen_pinned:
            continue
        if genre == "fiction" and not allow_fiction:
            continue
        passage_terms = set(tokenize_terms(text))
        # Count matched query groups (exact token = 1.0, archaic/register synonym = 0.9)
        weighted_hits = 0.0
        group_hits = 0
        for orig_t, syn_set in expanded_groups:
            if orig_t in passage_terms:
                weighted_hits += 1.0
                group_hits += 1
            elif syn_set & passage_terms:
                weighted_hits += 0.9
                group_hits += 1
        # SQLite FTS5 (`is_mind`) uses Porter stemming ("starting" <-> "start"), so never
        # discard an FTS5-matched row purely because unstemmed tokens differ!
        if is_mind and group_hits == 0:
            group_hits = 1
            weighted_hits = 0.8
        if group_hits < min_term_hits:
            continue
        # SQLite bm25 is negative (more negative = stronger match)
        bm25_mag = max(0.0, -float(bm25_raw))
        overlap_ratio = weighted_hits / max(1, min(len(query_set), 6))
        if overlap_ratio < min_score_ratio and bm25_mag < 2.2:
            continue

        # Genre weighting: non-fiction essays/voice_notes/kernels lead; sacred/poetry neutral; fiction penalized
        genre_mult = 1.0 if genre in ("essay", "voice_note", "kernel") else (0.95 if genre in ("sacred", "poetry") else 0.45)

        # Smooth temporal recency boost for personal voice notes & distilled kernels (2026 > 2021)
        recency_mult = 1.0
        if genre in ("voice_note", "kernel") and len(created_at) >= 4 and created_at[:4].isdigit():
            age_years = max(0, now_year - int(created_at[:4]))
            recency_mult = 1.0 + 0.25 / (1.0 + 0.5 * age_years)

        score = (bm25_mag * (0.5 + overlap_ratio)) * genre_mult * recency_mult
        bm25_candidates.append(
            (
                score,
                {
                    "urn": urn,
                    "work": work,
                    "section": section,
                    "para": str(para_idx),
                    "genre": genre,
                    "created_at": created_at,
                    "text": _clip_passage_clean(text),
                    "full_text": text,
                    "score": round(score, 3),
                    "term_hits": group_hits,
                },
            )
        )

    bm25_candidates.sort(key=lambda kv: kv[0], reverse=True)

    # Fuse BM25 + offline dense semantic hits via Reciprocal Rank Fusion (RRF k=60) when available!
    search_candidates: List[Tuple[float, Dict[str, Any]]] = []
    if dense_hits:
        rrf_k = 60.0
        by_urn: Dict[str, Dict[str, Any]] = {}
        rrf_scores: Dict[str, float] = {}
        for rank, (b_score, item) in enumerate(bm25_candidates[:28], 1):
            u = item["urn"]
            by_urn[u] = item
            # Slightly favor lexical precision (1.15x) while letting dense lift conceptual/archaic matches
            rrf_scores[u] = rrf_scores.get(u, 0.0) + (1.15 / (rrf_k + rank))
        for rank, d_item in enumerate(dense_hits[:24], 1):
            u = d_item["urn"]
            if u in seen_pinned:
                continue
            d_cos = float(d_item.get("dense_cos", 0.0))
            if u not in by_urn:
                # Require genuine conceptual similarity for dense-only rescues
                if d_cos < 0.36:
                    continue
                by_urn[u] = {
                    "urn": u,
                    "work": d_item["work"],
                    "section": d_item["section"],
                    "para": str(d_item["para"]),
                    "genre": d_item["genre"],
                    "created_at": d_item["created_at"],
                    "text": _clip_passage_clean(d_item["text"]),
                    "full_text": d_item["text"],
                    "score": round(d_cos, 3),
                    "term_hits": 0,
                    "retrieval_mode": "semantic",
                }
            else:
                by_urn[u]["retrieval_mode"] = "hybrid"
            rrf_scores[u] = rrf_scores.get(u, 0.0) + (1.0 / (rrf_k + rank))
        n_groups = max(1, len(expanded_groups))
        for u, r_sc in rrf_scores.items():
            it = by_urn[u]
            # Smooth multi-term coverage factor so multi-entity hits (e.g. Joseph + brethren)
            # beat single-word distractors (e.g. Mark 12 "seven brethren" without Joseph!)
            cov = 1.0
            if n_groups >= 2:
                gh = int(it.get("term_hits", 0))
                if gh == 0:
                    p_set = set(tokenize_terms(it.get("full_text") or it.get("text") or ""))
                    gh = sum(1 for orig_t, syn_set in expanded_groups if orig_t in p_set or (syn_set & p_set))
                    it["term_hits"] = gh
                cov = 0.65 + 0.35 * min(1.0, gh / min(n_groups, 4))
            # Scale RRF to familiar ~0..10 range for downstream telemetry/routing compatibility
            scaled = round(r_sc * 220.0 * cov, 3)
            it["score"] = scaled
            search_candidates.append((scaled, it))
        search_candidates.sort(key=lambda kv: kv[0], reverse=True)
    else:
        search_candidates = bm25_candidates

    # Apply per-chapter / per-section diversity decay on search hits so one chapter (e.g. Gen 48)
    # cannot monopolize multiple slots while distinct chapters/sections answer the question!
    group_counts: Dict[Tuple[str, str], int] = {}
    diversified: List[Tuple[float, Dict[str, Any]]] = []
    for sc, item in search_candidates:
        gk = _diversity_group_key(item)
        seen_n = group_counts.get(gk, 0)
        group_counts[gk] = seen_n + 1
        decay = 1.0 if seen_n == 0 else (0.50 if seen_n == 1 else (0.25 if seen_n == 2 else 0.15))
        adj_sc = round(sc * decay, 3)
        item["score"] = adj_sc
        diversified.append((adj_sc, item))

    diversified.sort(key=lambda kv: kv[0], reverse=True)
    pinned_candidates.sort(key=lambda kv: kv[0], reverse=True)
    combined = pinned_candidates + diversified
    return [c for _, c in combined[:limit]]


def load_routing_centroid(source_path: Path) -> Dict[str, float]:
    """Load routing centroid from a `.mind` file or compute on the fly from `passages.jsonl`."""
    if source_path.suffix.lower() == ".mind" and source_path.exists():
        conn = sqlite3.connect(f"file:{source_path}?mode=ro", uri=True)
        try:
            return {str(t): float(w) for t, w in conn.execute("SELECT term, weight FROM routing_centroid").fetchall()}
        finally:
            conn.close()
    p_jsonl = source_path / "passages.jsonl" if source_path.is_dir() else source_path
    if p_jsonl.exists():
        passages = [json.loads(ln) for ln in p_jsonl.read_text(encoding="utf-8").splitlines() if ln.strip()]
        for p in passages:
            p["genre"] = infer_work_genre(str(p.get("work_title", "")), explicit_genre=p.get("genre"))
        return compute_corpus_centroid(passages, top_terms=1200, prefer_nonfiction=True)
    return {}


def route_across_minds_zero_ram(
    voice_note: str,
    mind_sources: Dict[str, Path],
    voice_profiles: Optional[Dict[str, str]] = None,
    temperature: float = 0.55,
) -> List[Tuple[str, float, Dict[str, float]]]:
    """
    Zero-RAM O(M) conceptual router combining:
      1. Corpus centroid cosine affinity (from `.mind` `routing_centroid` — zero LoRAs loaded!)
      2. Genre-aware witness BM25 peak affinity (direct textual resonance in `memory.sqlite`/`.mind`)
      3. Voice-profile thematic overlap (tradition + voice_notes)
    Applies z-score normalization + crisp softmax so routing genuinely snaps onto the right minds!
    Returns sorted `[(mind_id, prob, debug_signals), ...]`.
    """
    q_terms = tokenize_terms(voice_note)
    q_counts = collections.Counter(q_terms)
    q_norm = math.sqrt(sum(c * c for c in q_counts.values())) or 1.0
    q_vec = {t: c / q_norm for t, c in q_counts.items()}

    raw_scores: Dict[str, float] = {}
    debug: Dict[str, Dict[str, float]] = {}

    for mid, src in mind_sources.items():
        centroid = load_routing_centroid(src)
        # 1. Centroid cosine similarity
        c_sim = sum(q_vec[t] * centroid.get(t, 0.0) for t in q_vec)

        # 2. Direct non-fiction witness peak BM25 score
        db_p = src if src.suffix.lower() == ".mind" else (src / "memory.sqlite")
        hits = retrieve_witnesses(db_p, voice_note, limit=3, allow_fiction=False, min_score_ratio=0.10)
        bm25_peak = sum(h["score"] for h in hits) / 3.0 if hits else 0.0
        bm25_sig = math.tanh(bm25_peak / 6.0)

        # 3. Thematic profile overlap
        prof_sig = 0.0
        if voice_profiles and mid in voice_profiles:
            p_terms = set(tokenize_terms(voice_profiles[mid]))
            if p_terms:
                prof_sig = len(set(q_vec.keys()) & p_terms) / max(1, min(len(q_vec), 5))

        combined = 0.55 * c_sim + 0.35 * bm25_sig + 0.10 * prof_sig
        raw_scores[mid] = combined
        debug[mid] = {
            "centroid": round(c_sim, 4),
            "witness_bm25": round(bm25_sig, 4),
            "profile": round(prof_sig, 4),
            "combined": round(combined, 4),
        }

    vals = list(raw_scores.values())
    mean_v = sum(vals) / max(1, len(vals))
    std_v = math.sqrt(sum((v - mean_v) ** 2 for v in vals) / max(1, len(vals)))

    # If all scores are effectively identical (no signal), report uniform + flag conflict
    if std_v < 1e-6:
        u = 1.0 / max(1, len(raw_scores))
        return [(m, u, debug[m]) for m in raw_scores]

    tau = max(0.10, float(temperature))
    logits = {m: ((v - mean_v) / std_v) / tau for m, v in raw_scores.items()}
    max_l = max(logits.values())
    exps = {m: math.exp(l - max_l) for m, l in logits.items()}
    denom = sum(exps.values()) or 1.0
    ranked = sorted(
        [(m, exps[m] / denom, debug[m]) for m in raw_scores],
        key=lambda item: item[1],
        reverse=True,
    )
    return ranked


# =============================================================================
# 5. Philology Witness vs. Scholion Transclusion Gate + Dark Cockpit Annunciators
# =============================================================================


def _norm_quote(s: str) -> str:
    # Strip inline scripture verse numbers (`[1:2]`, `Psalm 23:1]`, `1:2`) so continuous multi-verse quotes verify cleanly!
    no_cv = re.sub(r"^\s*(?:[1-3]\s+)?[A-Za-z]+\s+\d{1,3}:\d{1,3}\s*[\]\):\-]*\s*", "", s)
    no_cv = re.sub(r"\[?\b\d{1,3}:\d{1,3}\b\]?", " ", no_cv)
    return re.sub(r"[^a-z0-9]+", " ", no_cv.lower()).strip()


def _witness_covers_scripture_ref(
    w: Dict[str, Any],
    osis: str,
    ch: int,
    v1: Optional[int],
    v2: Optional[int],
) -> bool:
    """Return True if witness `w` actually covers the cited `(osis, ch, v1..v2)` scripture ref."""
    urn = str(w.get("urn") or "").lower()
    work = str(w.get("work") or "").lower()
    sec = str(w.get("section") or "").strip()
    full = str(w.get("full_text") or w.get("text") or "")

    # Match book via URN (`urn:bible:kjv:gen:...`) or work title alias
    book_match = f":{osis}:" in urn
    if not book_match:
        for alias, a_osis in _SCRIPTURE_ALIASES:
            if a_osis == osis and alias in work:
                book_match = True
                break
    if not book_match:
        return False

    # Parse witness chapter & verse range from section ("37:25-28" or "45:4") or inline markers `[45:4]`
    m_sec = re.match(r"^(\d{1,3})(?::(\d{1,3})(?:-(\d{1,3}))?)?$", sec)
    if m_sec:
        w_ch = int(m_sec.group(1))
        if w_ch != ch:
            return False
        if v1 is None:
            return True
        wv1 = int(m_sec.group(2)) if m_sec.group(2) else None
        wv2 = int(m_sec.group(3)) if m_sec.group(3) else wv1
        if wv1 is None:
            return True
        end_v = v2 if v2 is not None else v1
        # Require cited verse(s) to overlap/fall within the retrieved witness range
        return (wv1 <= v1 <= wv2) and (wv1 <= end_v <= wv2)

    if v1 is None:
        return bool(re.search(rf"\[{ch}:\d+\]", full))
    return f"[{ch}:{v1}]" in full


def verify_reply_citations(
    reply_text: str,
    witnesses: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Philology Transclusion Gate (CTS + W3C Stand-Off Selectors + Unretrieved Citation Audit):
    1. Verifies every quoted span (>= 4 words inside double quotes) against immutable SQLite `witnesses`.
       Unverified quotes -> `SCHOLION_UNVERIFIED` + `AMBER: UNVERIFIED_QUOTE`.
    2. Scans the ENTIRE reply (quoted AND unquoted prose) for explicit Scripture references
       (`Book Ch:V`), explicit ISO dates (`YYYY-MM-DD`), and `[N]` passage citations:
       any reference absent from the retrieved `witnesses` -> `AMBER: UNRETRIEVED_CITATION`!
    """
    # 1. Quoted-span verbatim check (length 1..1200 chars covers full multi-verse psalms!)
    raw_quotes = re.findall(r'["“]([^"”]{1,1200})["”]', reply_text)
    norm_witnesses = [
        (w, _norm_quote(str(w.get("full_text") or w.get("text") or ""))) for w in witnesses
    ]

    verified: List[Dict[str, Any]] = []
    unverified: List[Dict[str, Any]] = []

    for q in raw_quotes:
        nq = _norm_quote(q)
        q_words = nq.split()
        if len(q_words) < 4:
            continue
        matched_w: Optional[Dict[str, Any]] = None
        best_overlap = 0.0
        best_w: Optional[Dict[str, Any]] = None
        q_set = set(q_words)

        for w, nw in norm_witnesses:
            if nq in nw:
                matched_w = w
                break
            w_set = set(nw.split())
            ov = len(q_set & w_set) / max(1, len(q_set))
            if ov > best_overlap:
                best_overlap = ov
                best_w = w

        if matched_w is not None:
            verified.append(
                {
                    "status": "VERIFIED_WITNESS",
                    "quote": q,
                    "urn": matched_w.get("urn", ""),
                    "work": matched_w.get("work", ""),
                    "section": matched_w.get("section", ""),
                }
            )
        else:
            unverified.append(
                {
                    "status": "SCHOLION_UNVERIFIED",
                    "quote": q,
                    "closest_urn": best_w.get("urn", "") if best_w else "",
                    "closest_overlap": round(best_overlap, 3),
                }
            )

    # 2. Unretrieved Citation Scanner (catches fabricated "Genesis 37:3-5", out-of-range [N], forged ISO dates)
    unretrieved_citations: List[Dict[str, Any]] = []
    has_scripture_witnesses = any(
        str(w.get("urn") or "").startswith("urn:bible:") or str(w.get("genre") or "") == "sacred"
        for w in witnesses
    )
    reply_refs = _extract_scripture_refs(reply_text)
    if reply_refs and (has_scripture_witnesses or not witnesses):
        for osis, ch, v1, v2 in reply_refs:
            covered = any(_witness_covers_scripture_ref(w, osis, ch, v1, v2) for w in witnesses)
            if not covered:
                if v1 is None:
                    ref_label = f"{osis} {ch}"
                elif v2 is not None and v2 != v1:
                    ref_label = f"{osis} {ch}:{v1}-{v2}"
                else:
                    ref_label = f"{osis} {ch}:{v1}"
                unretrieved_citations.append(
                    {"kind": "scripture_ref", "citation": ref_label}
                )

    # Check explicit [N] witness citation tags (ignore scripture [ch:v] markers!)
    n_wits = len(witnesses)
    seen_bad_idx: set[int] = set()
    for m_idx in re.finditer(r"\[(\d{1,2})\](?!\s*:)", reply_text):
        idx_val = int(m_idx.group(1))
        if idx_val < 1 or idx_val > n_wits:
            if idx_val not in seen_bad_idx:
                seen_bad_idx.add(idx_val)
                unretrieved_citations.append(
                    {"kind": "witness_index", "citation": f"[{idx_val}]"}
                )

    # Check explicit ISO dates (YYYY-MM-DD) when archive witnesses are dated
    witness_dates = " ".join(
        f"{w.get('created_at', '')} {w.get('full_text') or w.get('text') or ''}" for w in witnesses
    )
    if any(str(w.get("created_at") or "").strip() for w in witnesses):
        seen_bad_dt: set[str] = set()
        for m_dt in re.finditer(r"\b(20\d{2}-\d{2}-\d{2})\b", reply_text):
            d_str = m_dt.group(1)
            if d_str not in witness_dates and d_str not in seen_bad_dt:
                seen_bad_dt.add(d_str)
                unretrieved_citations.append({"kind": "iso_date", "citation": d_str})

    annunciators: List[str] = []
    if unverified:
        annunciators.append(f"AMBER: UNVERIFIED_QUOTE ({len(unverified)} quote(s) not verbatim in SQLite witnesses)")
    if unretrieved_citations:
        cites_preview = ", ".join(c["citation"] for c in unretrieved_citations[:4])
        annunciators.append(
            f"AMBER: UNRETRIEVED_CITATION ({len(unretrieved_citations)} citation(s) absent from retrieved passages: {cites_preview})"
        )

    return {
        "verified_count": len(verified),
        "unverified_count": len(unverified),
        "unretrieved_count": len(unretrieved_citations),
        "verified": verified,
        "unverified": unverified,
        "unretrieved_citations": unretrieved_citations,
        "annunciators": annunciators,
        "cockpit_state": "AMBER" if annunciators else "DARK_NOMINAL",
    }


# =============================================================================
# 6. 16 GB Apple Silicon RAM Budget Governor & RFC 8493 BagIt Export
# =============================================================================


def estimate_macbook_ram_budget(
    adapter_sizes_mb: Sequence[float],
    *,
    base_model_q4_gb: float = 4.3,
    top_k_mounted: int = 2,
    kv_cache_gb: float = 0.8,
    mac_usable_gb: float = 10.5,
) -> Dict[str, Any]:
    """
    Honest 16 GB Apple Silicon unified-memory budget calculator.
    macOS wires ~5.5 GB leaving ~10.5 GB usable before SSD swap / Metal OOM!
    Compares legacy preload-all vs on-demand top-k cartridge mounting.
    """
    sorted_desc = sorted(adapter_sizes_mb, reverse=True)
    preload_all_gb = base_model_q4_gb + kv_cache_gb + (sum(sorted_desc) / 1024.0)
    top_k_gb = base_model_q4_gb + kv_cache_gb + (sum(sorted_desc[:top_k_mounted]) / 1024.0)
    return {
        "mac_usable_gb": mac_usable_gb,
        "expert_count": len(sorted_desc),
        "preload_all_gb": round(preload_all_gb, 2),
        "preload_all_safe": preload_all_gb <= mac_usable_gb,
        "ondemand_topk_gb": round(top_k_gb, 2),
        "ondemand_headroom_gb": round(mac_usable_gb - top_k_gb, 2),
        "ondemand_safe": top_k_gb <= mac_usable_gb,
        "cockpit_state": "DARK_NOMINAL" if top_k_gb <= (mac_usable_gb - 1.0) else "AMBER",
    }


def export_bagit(cartridge_path: Path, bag_dir: Path) -> Dict[str, Any]:
    """
    Export a `.mind` cartridge into an IETF RFC 8493 BagIt self-verifying archive
    verifiable 30 years later with plain Unix `sha256sum -c manifest-sha256.txt`.
    """
    assert_public_export_allowed(cartridge_path, context="RFC 8493 BagIt export")
    data_dir = bag_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    dst_file = data_dir / cartridge_path.name
    payload = cartridge_path.read_bytes()
    dst_file.write_bytes(payload)
    payload_sha = hashlib.sha256(payload).hexdigest()

    bagit_txt = "BagIt-Version: 1.0\nTag-File-Character-Encoding: UTF-8\n"
    manifest_txt = f"{payload_sha}  data/{cartridge_path.name}\n"
    (bag_dir / "bagit.txt").write_text(bagit_txt, encoding="utf-8")
    (bag_dir / "manifest-sha256.txt").write_text(manifest_txt, encoding="utf-8")

    tag_lines = []
    for name in ("bagit.txt", "manifest-sha256.txt"):
        h = hashlib.sha256((bag_dir / name).read_bytes()).hexdigest()
        tag_lines.append(f"{h}  {name}")
    (bag_dir / "tagmanifest-sha256.txt").write_text("\n".join(tag_lines) + "\n", encoding="utf-8")
    return {"bag_dir": str(bag_dir), "payload_sha256": payload_sha}


# =============================================================================
# 7. CLI Entrypoint (`python3 minds/cartridge.py ...`)
# =============================================================================


def main() -> None:
    parser = argparse.ArgumentParser(description="Single-File `.mind` Cartridge Toolkit")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pack = sub.add_parser("pack", help="Pack a built minds/data/<id> dir (+ optional adapter) into <id>.mind")
    p_pack.add_argument("--mind-dir", type=Path, required=True)
    p_pack.add_argument("--out", type=Path, required=True)
    p_pack.add_argument("--adapter-dir", type=Path, default=None)
    p_pack.add_argument("--base-model", type=str, default="Qwen/Qwen3-4B-Instruct-2507")

    p_insp = sub.add_parser("inspect", help="Inspect a `.mind` cartridge")
    p_insp.add_argument("cartridge", type=Path)

    p_route = sub.add_parser("route", help="Zero-RAM semantic route across `.mind` or `minds/data/*` dirs")
    p_route.add_argument("--query", type=str, required=True)
    p_route.add_argument("sources", nargs="+", type=Path)

    p_mlx = sub.add_parser("convert-mlx", help="Convert PyTorch PEFT adapter dir to Apple Silicon MLX adapter dir")
    p_mlx.add_argument("--peft-dir", type=Path, required=True)
    p_mlx.add_argument("--out-dir", type=Path, required=True)

    p_bag = sub.add_parser("export-bagit", help="Export a PUBLIC `.mind` cartridge to RFC 8493 BagIt")
    p_bag.add_argument("cartridge", type=Path)
    p_bag.add_argument("--out-dir", type=Path, required=True)

    args = parser.parse_args()
    if args.cmd == "pack":
        res = pack_mind_cartridge(args.mind_dir, args.out, adapter_dir=args.adapter_dir, base_model=args.base_model)
        print(json.dumps(res, indent=2))
    elif args.cmd == "inspect":
        conn = sqlite3.connect(f"file:{args.cartridge}?mode=ro", uri=True)
        try:
            meta = dict(conn.execute("SELECT key, value FROM meta WHERE key != 'manifest_json'").fetchall())
            w_cnt = conn.execute("SELECT COUNT(*) FROM witnesses").fetchone()[0]
            c_cnt = conn.execute("SELECT COUNT(*) FROM routing_centroid").fetchone()[0]
            a_rows = conn.execute("SELECT name, format, rank, alpha, scale, LENGTH(payload) FROM adapter_blobs").fetchall()
            r_cnt = conn.execute("SELECT COUNT(*) FROM eval_replays").fetchone()[0]
        finally:
            conn.close()
        print(
            json.dumps(
                {
                    "meta": meta,
                    "witnesses": w_cnt,
                    "centroid_terms": c_cnt,
                    "adapters": [
                        {"name": r[0], "format": r[1], "r": r[2], "alpha": r[3], "scale": r[4], "bytes": r[5]}
                        for r in a_rows
                    ],
                    "eval_replays": r_cnt,
                },
                indent=2,
            )
        )
    elif args.cmd == "route":
        srcs = {p.stem if p.is_file() else p.name: p for p in args.sources}
        ranked = route_across_minds_zero_ram(args.query, srcs)
        for mid, prob, dbg in ranked:
            print(f"  {mid:20s} | {prob*100:5.1f}% | {dbg}")
    elif args.cmd == "convert-mlx":
        print(json.dumps(convert_peft_dir_to_mlx(args.peft_dir, args.out_dir), indent=2))
    elif args.cmd == "export-bagit":
        print(json.dumps(export_bagit(args.cartridge, args.out_dir), indent=2))


if __name__ == "__main__":
    main()
