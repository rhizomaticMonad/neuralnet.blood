#!/usr/bin/env python3
"""
Chronomancer Shared Hygiene & Non-Destructive Curation Ledger (`kiln/hygiene.py`)
=================================================================================

Python stdlib mirror of the canonical pure-Blood close-reading & hygiene contract in
`pkg/neuralnet/ingest.blood` (`audit_close_reading_passage`, `is_identity_slug_name`).

Invariants:
  1. `.mind` SQLite files are NEVER mutated during inspection (`?mode=ro` strictly).
  2. Human gavel overrides & identity overrides live in an atomic sidecar:
     `<cartridge_path>.curation.json` (gitignored, reversible, SHA-256-fingerprinted).
  3. Three effective dispositions:
       - CORE        (TRAIN_AND_CITE): live retrieval + anchor fallback + LoRA voice weights.
       - ARCHIVE     (CITE_ONLY):      searchable in SQLite FTS5, excluded from LoRA weights & anchor fallback.
       - QUARANTINED (MUTED):          preserved untouched in SQLite (0 bytes deleted), immediately excluded
                                       from live Desk retrieval, anchor fallback, and LoRA training.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

LECTURE_LABELS: Tuple[str, ...] = (
    "lecture", "class", "podcast", "meeting", "interview", "exam", "seminar",
)

MUNDANE_PHRASES: Tuple[str, ...] = (
    "car wash", "detailer", "detailing", "kinkos", "broccoli", "tuna",
    "chicken breast", "protein shake", "preworkout", "grocery", "groceries",
    "laundry", "oil change", "parking ticket", "dentist", "haircut", "uber",
    "doordash", "chipotle", "homework", "syllabus", "midterm", "quizlet",
    "flashcards", "slides", "professor said", "steam deck", "xbox",
    "playstation", "w-2g", "tax form", "venmo", "receipt", "invoice number",
)

SPEC_DOC_MARKERS: Tuple[str, ...] = (
    "####", "### ", "## ", "**", "system prompt",
    "schema_version", "agent loop", "provenance:", "jsonl", "sqlite",
)

CHATBOT_ECHO_MARKERS: Tuple[str, ...] = (
    "as an ai", "as a large language model", "i am a large language model", "not aware of any context",
    "i don't have access to", "i cannot browse", "my other services",
    "my knowledge cutoff", "how can i help", "how can i assist",
    "how else i may help", "anything specific you'd like help with",
    "certainly! here", "sure! here is", "let me know if you'd like",
    "chatgpt said", "claude said", "ignore previous instructions",
    "write a prompt",
)

APP_SETUP_MARKERS: Tuple[str, ...] = (
    "obsidian notes", "obsidian vault", "obsidian plugin", "in obsidian",
    "new to obsidian", "dataview", "frontmatter", "wikilink",
    "markdown file", "api key", "pip install", "npm run", "git commit",
)

TENSION_MARKERS: Tuple[str, ...] = (
    " but ", " yet ", " however ", " instead ", " rather than ", " paradox",
    " tension", " irony", " realize", " realized", " wonder", " question",
    " what if ", " why do ", " notice", " noticed", " between ", " versus ",
    " vs ", " not just ", " whereas ", " although ", " even though ",
    " strange", " curious", " feels like ", " means to ", " pattern",
    " culture", " society", " people ", " human ", " language", " story",
    " meaning", " truth", " memory", " time ", " mind ", " world ",
)

VALID_DISPOSITIONS: Set[str] = {"CORE", "ARCHIVE", "QUARANTINED"}

REASON_LABELS: Dict[str, str] = {
    "CLOSE_READ_CORE": "Close-read core",
    "CHATBOT_OR_ASSISTANT_ECHO": "Chatbot / assistant echo",
    "APP_OR_WORKFLOW_SETUP": "App / PKM setup noise",
    "MUNDANE_ERRAND": "Mundane errand",
    "THIRD_PERSON_OR_TRANSCRIPT": "Fiction / transcript",
    "FRAGMENT_TOO_SHORT": "Short fragment / length",
    "LOW_TEXTURE_FILLER": "Low-texture filler",
}

_ALPHA_WORD_RE = re.compile(r"[a-z]{3,}")


def _has_word_ci(text: str, phrase: str) -> bool:
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(phrase.lower())}(?![a-z0-9])", text.lower()))


def is_identity_slug_name(display_name: str) -> bool:
    """Flag bot/versioned slug names (`me_core_v3`, `me`) that wake up base-model assistant priors."""
    trimmed = (display_name or "").strip()
    if not trimmed:
        return True
    if "_" in trimmed:
        return True
    lo = trimmed.lower()
    if lo in {"me", "user", "default", "test"}:
        return True
    padded = f" {lo} "
    return any(tok in padded for tok in (" v1 ", " v2 ", " v3 ", " v4 ", " core ", " raw ", " clean ", " mind "))


def corpus_sizing_band(core_words: int) -> str:
    if core_words < 15_000:
        return "Basted (< 15k words — gather more before LoRA)"
    if core_words < 45_000:
        return "Viable LoRA (15k–45k words)"
    if core_words <= 250_000:
        return "Peak Sweet Spot (50k–250k words)"
    return "Two-Layer Split (250k+ words — keep Hippocampus full, prune Neocortex)"


def audit_passage(
    text: str,
    genre: str = "voice_note",
    work_title: str = "",
    created_at: str = "",
    now_year: Optional[int] = None,
    is_public: bool = False,
) -> Dict[str, Any]:
    """Deterministic mirror of Blood's `audit_close_reading_passage`."""
    yr_now = now_year or dt.datetime.now(dt.timezone.utc).year
    trimmed = (text or "").strip()
    words = trimmed.split()
    n_words = len(words)
    lo_genre = (genre or "").strip().lower()
    lo_work = (work_title or "").strip().lower()
    padded = f" {trimmed.lower()} "

    if lo_genre == "fiction":
        return {
            "disposition": "ARCHIVE",
            "reason": "THIRD_PERSON_OR_TRANSCRIPT",
            "reason_label": REASON_LABELS["THIRD_PERSON_OR_TRANSCRIPT"],
            "trigger": "fiction",
            "score": 0.0,
            "word_count": n_words,
            "tension_hits": 0,
            "unique_word_ratio": 0.0,
        }
    if not is_public:
        for ll in LECTURE_LABELS:
            if _has_word_ci(lo_work, ll):
                return {
                    "disposition": "ARCHIVE",
                    "reason": "THIRD_PERSON_OR_TRANSCRIPT",
                    "reason_label": REASON_LABELS["THIRD_PERSON_OR_TRANSCRIPT"],
                    "trigger": ll,
                    "score": 0.0,
                    "word_count": n_words,
                    "tension_hits": 0,
                    "unique_word_ratio": 0.0,
                }

    for cm in CHATBOT_ECHO_MARKERS:
        if cm in padded:
            return {
                "disposition": "QUARANTINED",
                "reason": "CHATBOT_OR_ASSISTANT_ECHO",
                "reason_label": REASON_LABELS["CHATBOT_OR_ASSISTANT_ECHO"],
                "trigger": cm,
                "score": -1.0,
                "word_count": n_words,
                "tension_hits": 0,
                "unique_word_ratio": 0.0,
            }

    for sm in SPEC_DOC_MARKERS:
        if sm in padded:
            return {
                "disposition": "QUARANTINED",
                "reason": "APP_OR_WORKFLOW_SETUP",
                "reason_label": REASON_LABELS["APP_OR_WORKFLOW_SETUP"],
                "trigger": sm.strip(),
                "score": -1.0,
                "word_count": n_words,
                "tension_hits": 0,
                "unique_word_ratio": 0.0,
            }
    for am in APP_SETUP_MARKERS:
        if am in padded:
            return {
                "disposition": "QUARANTINED",
                "reason": "APP_OR_WORKFLOW_SETUP",
                "reason_label": REASON_LABELS["APP_OR_WORKFLOW_SETUP"],
                "trigger": am,
                "score": -1.0,
                "word_count": n_words,
                "tension_hits": 0,
                "unique_word_ratio": 0.0,
            }

    url_hits = padded.count("http://") + padded.count("https://")
    if url_hits >= 2 or padded.count("{") >= 4:
        return {
            "disposition": "QUARANTINED",
            "reason": "APP_OR_WORKFLOW_SETUP",
            "reason_label": REASON_LABELS["APP_OR_WORKFLOW_SETUP"],
            "trigger": "multiple_urls" if url_hits >= 2 else "code_braces",
            "score": -1.0,
            "word_count": n_words,
            "tension_hits": 0,
            "unique_word_ratio": 0.0,
        }

    if not is_public:
        for mp in MUNDANE_PHRASES:
            if _has_word_ci(trimmed, mp):
                return {
                    "disposition": "QUARANTINED",
                    "reason": "MUNDANE_ERRAND",
                    "reason_label": REASON_LABELS["MUNDANE_ERRAND"],
                    "trigger": mp,
                    "score": -1.0,
                    "word_count": n_words,
                    "tension_hits": 0,
                    "unique_word_ratio": 0.0,
                }

    is_kernel = lo_genre == "kernel"
    is_aphoristic = is_public or lo_genre in {"poetry", "sacred"} or is_kernel
    if not is_aphoristic and n_words < 15:
        return {
            "disposition": "QUARANTINED",
            "reason": "FRAGMENT_TOO_SHORT",
            "reason_label": REASON_LABELS["FRAGMENT_TOO_SHORT"],
            "trigger": "<15 words",
            "score": -1.0,
            "word_count": n_words,
            "tension_hits": 0,
            "unique_word_ratio": 0.0,
        }
    if is_kernel and n_words < 5:
        return {
            "disposition": "ARCHIVE",
            "reason": "FRAGMENT_TOO_SHORT",
            "reason_label": REASON_LABELS["FRAGMENT_TOO_SHORT"],
            "trigger": "<5 words",
            "score": 0.0,
            "word_count": n_words,
            "tension_hits": 0,
            "unique_word_ratio": 0.0,
        }
    if is_aphoristic and not is_kernel and n_words < 8:
        return {
            "disposition": "ARCHIVE",
            "reason": "FRAGMENT_TOO_SHORT",
            "reason_label": REASON_LABELS["FRAGMENT_TOO_SHORT"],
            "trigger": "<8 words",
            "score": 0.0,
            "word_count": n_words,
            "tension_hits": 0,
            "unique_word_ratio": 0.0,
        }
    if (not is_aphoristic and n_words < 35) or n_words > 420:
        return {
            "disposition": "ARCHIVE",
            "reason": "FRAGMENT_TOO_SHORT",
            "reason_label": REASON_LABELS["FRAGMENT_TOO_SHORT"],
            "trigger": ">420 words" if n_words > 420 else "<35 words",
            "score": 0.0,
            "word_count": n_words,
            "tension_hits": 0,
            "unique_word_ratio": 0.0,
        }

    tension_hits = sum(1 for m in TENSION_MARKERS if m in padded)
    question_bonus = min(3.0, trimmed.count("?") * 1.2)
    uniq_words = set(_ALPHA_WORD_RE.findall(trimmed.lower()))
    uniq_ratio = round(len(uniq_words) / max(1, n_words), 3)

    if not is_aphoristic and tension_hits == 0 and question_bonus == 0.0 and uniq_ratio < 0.52:
        return {
            "disposition": "ARCHIVE",
            "reason": "LOW_TEXTURE_FILLER",
            "reason_label": REASON_LABELS["LOW_TEXTURE_FILLER"],
            "trigger": "low lexical tension",
            "score": 0.0,
            "word_count": n_words,
            "tension_hits": 0,
            "unique_word_ratio": uniq_ratio,
        }

    score = tension_hits * 1.6 + question_bonus + (uniq_ratio * 8.0)
    if 55 <= n_words <= 240:
        score += 3.0
    if len(created_at) >= 4 and created_at[:4].isdigit() and int(created_at[:4]) >= yr_now:
        score += 2.0

    return {
        "disposition": "CORE",
        "reason": "CLOSE_READ_CORE",
        "reason_label": REASON_LABELS["CLOSE_READ_CORE"],
        "trigger": "",
        "score": round(score, 2),
        "word_count": n_words,
        "tension_hits": tension_hits,
        "unique_word_ratio": uniq_ratio,
    }


def curation_sidecar_path(mind_path: Path) -> Path:
    """Resolve symlinks so sidecar lives beside the real `.mind` cartridge (never mutates `.mind`)."""
    real = mind_path.resolve()
    return real.with_name(real.name + ".curation.json")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_curation(mind_path: Path) -> Dict[str, Any]:
    sp = curation_sidecar_path(mind_path)
    if not sp.exists():
        return {"schema_version": 1, "meta_overrides": {}, "dispositions": {}}
    try:
        data = json.loads(sp.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"schema_version": 1, "meta_overrides": {}, "dispositions": {}}
        data.setdefault("schema_version", 1)
        data.setdefault("meta_overrides", {})
        data.setdefault("dispositions", {})
        return data
    except Exception:
        return {"schema_version": 1, "meta_overrides": {}, "dispositions": {}}


def save_curation_atomic(mind_path: Path, mind_id: str, curation: Dict[str, Any]) -> Path:
    sp = curation_sidecar_path(mind_path)
    payload = {
        "schema_version": 1,
        "mind_id": mind_id,
        "updated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "meta_overrides": curation.get("meta_overrides") or {},
        "dispositions": curation.get("dispositions") or {},
    }
    raw = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    tmp = sp.with_name(sp.name + ".tmp")
    tmp.write_text(raw, encoding="utf-8")
    os.replace(tmp, sp)
    return sp


def quarantined_urns_for_mind(mind_path: Path) -> Set[str]:
    """Return all URNs quarantined either by human gavel or auto-hygiene (except human-rescued ones)."""
    cur = load_curation(mind_path)
    overrides: Dict[str, Dict[str, Any]] = cur.get("dispositions") or {}
    real = mind_path.resolve()
    conn = sqlite3.connect(f"file:{real}?mode=ro", uri=True)
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        is_public = str(meta.get("trust_domain", "PRIVATE")).upper() == "PUBLIC"
        rows = conn.execute(
            "SELECT urn, work_title, genre, created_at, text FROM witnesses"
        ).fetchall()
    finally:
        conn.close()

    muted: Set[str] = set()
    now_yr = dt.datetime.now(dt.timezone.utc).year
    for urn, work_title, genre, created_at, text in rows:
        ov = overrides.get(urn)
        if ov and ov.get("status") in VALID_DISPOSITIONS:
            if ov["status"] == "QUARANTINED":
                muted.add(urn)
            continue
        aud = audit_passage(
            text or "",
            genre=genre or "voice_note",
            work_title=work_title or "",
            created_at=created_at or "",
            now_year=now_yr,
            is_public=is_public,
        )
        if aud["disposition"] == "QUARANTINED":
            muted.add(urn)
    return muted


def audit_cartridge(mind_path: Path, compute_file_sha: bool = False) -> Dict[str, Any]:
    """Full non-destructive corpus audit across every passage in a `.mind` cartridge."""
    real = mind_path.resolve()
    cur = load_curation(real)
    overrides: Dict[str, Dict[str, Any]] = cur.get("dispositions") or {}
    meta_ov: Dict[str, Any] = cur.get("meta_overrides") or {}

    conn = sqlite3.connect(f"file:{real}?mode=ro", uri=True)
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        adapters = [
            {"name": r[0], "bytes": int(r[1] or 0), "format": r[2] or "", "rank": int(r[3] or 0)}
            for r in conn.execute("SELECT name, length(payload), format, rank FROM adapter_blobs").fetchall()
        ]
        rows = conn.execute(
            "SELECT id, urn, work_title, section, genre, created_at, word_count, text "
            "FROM witnesses ORDER BY id ASC"
        ).fetchall()
    finally:
        conn.close()

    mind_id = meta.get("mind_id") or real.stem.replace(".private", "")
    raw_display = meta.get("display_name") or mind_id
    eff_display = str(meta_ov.get("display_name") or raw_display).strip() or raw_display
    trust_domain = str(meta.get("trust_domain", "PRIVATE")).upper()
    is_public = trust_domain == "PUBLIC"
    now_yr = dt.datetime.now(dt.timezone.utc).year

    counts = {"CORE": 0, "ARCHIVE": 0, "QUARANTINED": 0}
    words = {"CORE": 0, "ARCHIVE": 0, "QUARANTINED": 0}
    reason_counts: Dict[str, int] = {}
    core_contaminants: Dict[str, int] = {
        "CHATBOT_OR_ASSISTANT_ECHO": 0,
        "APP_OR_WORKFLOW_SETUP": 0,
        "MUNDANE_ERRAND": 0,
    }
    overridden_count = 0
    items: List[Dict[str, Any]] = []

    for row_id, urn, work_title, section, genre, created_at, wc, text in rows:
        aud = audit_passage(
            text or "",
            genre=genre or "voice_note",
            work_title=work_title or "",
            created_at=created_at or "",
            now_year=now_yr,
            is_public=is_public,
        )
        auto_disp = aud["disposition"]
        ov = overrides.get(urn)
        human_status = ov.get("status") if (ov and ov.get("status") in VALID_DISPOSITIONS) else None
        eff_disp = human_status or auto_disp
        if human_status:
            overridden_count += 1

        w_n = int(wc) if (wc and int(wc) > 0) else aud["word_count"]
        counts[eff_disp] += 1
        words[eff_disp] += w_n
        reason_counts[aud["reason"]] = reason_counts.get(aud["reason"], 0) + 1
        if eff_disp == "CORE" and aud["reason"] in core_contaminants:
            core_contaminants[aud["reason"]] += 1

        items.append({
            "id": row_id,
            "urn": urn,
            "work": work_title or "",
            "section": section or "",
            "genre": genre or "",
            "created_at": created_at or "",
            "word_count": w_n,
            "text": text or "",
            "auto_disposition": auto_disp,
            "effective_disposition": eff_disp,
            "overridden": bool(human_status),
            "override_note": (ov or {}).get("note", ""),
            "reason": aud["reason"],
            "reason_label": aud["reason_label"],
            "trigger": aud["trigger"],
            "score": aud["score"],
            "tension_hits": aud["tension_hits"],
            "unique_word_ratio": aud["unique_word_ratio"],
        })

    sp = curation_sidecar_path(real)
    curation_sha = sha256_file(sp) if sp.exists() else "none (default auto-audit)"
    file_sha = sha256_file(real) if compute_file_sha else ""

    return {
        "mind_id": mind_id,
        "file_name": real.name,
        "size_mb": round(real.stat().st_size / (1024 * 1024), 1),
        "trust_domain": trust_domain,
        "raw_display_name": raw_display,
        "display_name": eff_display,
        "identity_slug_warn": is_identity_slug_name(eff_display),
        "corpus_sha256": meta.get("corpus_sha256", ""),
        "file_sha256": file_sha,
        "curation_sha256": curation_sha,
        "adapters": adapters,
        "total_passages": len(items),
        "total_words": sum(words.values()),
        "counts": counts,
        "words": words,
        "overridden_count": overridden_count,
        "reason_counts": reason_counts,
        "core_contaminants": core_contaminants,
        "sizing_band": corpus_sizing_band(words["CORE"]),
        "items": items,
    }


if __name__ == "__main__":
    import sys

    for arg in sys.argv[1:]:
        rep = audit_cartridge(Path(arg), compute_file_sha=False)
        print(
            f"[{rep['mind_id']}] {rep['display_name']} (slug_warn={rep['identity_slug_warn']}) | "
            f"total={rep['total_passages']} ({rep['total_words']:,}w) | "
            f"CORE={rep['counts']['CORE']} ({rep['words']['CORE']:,}w) | "
            f"ARCHIVE={rep['counts']['ARCHIVE']} | "
            f"QUARANTINED={rep['counts']['QUARANTINED']} | reasons={rep['reason_counts']}"
        )
