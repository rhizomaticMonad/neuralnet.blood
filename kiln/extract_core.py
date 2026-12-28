#!/usr/bin/env python3
"""
Local L0 -> L1/L2 Close-Reading Core Extractor (`kiln/extract_core.py`)
=======================================================================

Domain-agnostic Hierarchical Memory Modeling (HMM) inspired by **New Criticism**
(Close Reading: tension, paradox, organic voice, concrete imagery, and turn of thought / *volta*):
  - Never pigeonholes humans into one discipline—works equally for philosophy, sociology,
    anthropology, craft, poetry, leadership, relational wisdom, or oral-history storytelling.
  - L0 (`me.private.mind`): All raw episodic voice memos & notes (stays untouched for full recall).
  - L1/L2 (`me_core.private.mind`): High-signal verbatim passages carrying genuine human tension,
    original voice, and lasting resonance—filtered 100% locally with ZERO AI rewriting!

Two-Pass Local Pipeline:
  Pass 1 (Domain-Agnostic Hygiene & Structural Signal, <1s):
    - Drops mundane errands, checklists, code dumps, bare URLs, and tiny fragments (<35 words).
    - Uses domain-agnostic structural texture (contrast/tension markers like "but/yet/however/wonder/paradox",
      first-person reflective density, lexical variety, and recency)—NO narrow philosophy-only gate!
  Pass 2 (Local MLX New-Criticism Close-Reading Scorer, zero cloud, zero rewriting):
    - Emits ONLY strict JSON:
      `{"tension": 1-5, "voice": 1-5, "resonance": 1-5, "lens": "<open domain>", "note": "..."}`
    - Calibrated strictly (3 = ordinary observation, 4 = sharp genuine insight, 5 = rare timeless keeper).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Tuple


DEFAULT_MLX_MODEL = "mlx-community/Qwen3-4B-Instruct-2507-4bit"

MUNDANE_RE = re.compile(
    r"\b(?:"
    r"car wash|detailer|detailing|kinkos|broccoli|tuna|chicken breast|protein shake|preworkout|"
    r"grocery|groceries|laundry|oil change|parking ticket|dentist|haircut|uber|doordash|chipotle|"
    r"homework|syllabus|midterm|quizlet|flashcards|slides|professor said|steam deck|xbox|playstation|"
    r"w-2g|tax form|venmo|receipt|invoice number"
    r")\b",
    re.I,
)

# Domain-agnostic structural cues of living thought (New Criticism: tension, turn/volta, questioning, imagery)
TENSION_MARKERS = (
    " but ", " yet ", " however ", " instead ", " rather than ", " paradox", " tension", " irony",
    " realize", " realized", " wonder", " question", " what if ", " why do ", " notice", " noticed",
    " between ", " versus ", " vs ", " not just ", " whereas ", " although ", " even though ",
    " strange", " curious", " feels like ", " means to ", " pattern", " culture", " society", " people ",
    " human ", " language", " story", " meaning", " truth", " memory", " time ", " mind ", " world ",
)


def deterministic_candidate_score(w: Dict[str, Any], now_year: int) -> float:
    """Domain-agnostic structural close-reading pre-filter (works across sociology, anthropology, craft, poetry, philosophy, story)."""
    text = w["text"].strip()
    words = text.split()
    n_words = len(words)
    if n_words < 35 or n_words > 420:
        return -1.0
    if MUNDANE_RE.search(text):
        return -1.0
    low = f" {text.lower()} "
    if low.count("http://") + low.count("https://") >= 2 or low.count("{") >= 4:
        return -1.0

    # 1. Textual tension / volta / questioning cues (domain-agnostic!)
    tension_hits = sum(1 for m in TENSION_MARKERS if m in low)
    question_bonus = min(3.0, float(text.count("?")) * 1.2)
    # 2. Lexical richness (unique word ratio guards against repetitive filler rambles)
    uniq_ratio = len({re.sub(r"[^a-z]+", "", tok.lower()) for tok in words if len(tok) > 2}) / max(1, n_words)
    if tension_hits == 0 and question_bonus == 0.0 and uniq_ratio < 0.52:
        return -1.0

    score = float(tension_hits) * 1.6 + question_bonus + (uniq_ratio * 8.0)
    if 55 <= n_words <= 240:
        score += 3.0
    created = w["created_at"] or ""
    if len(created) >= 4 and created[:4].isdigit() and int(created[:4]) >= now_year:
        score += 2.0
    return score


def parse_json_score(raw: str) -> Tuple[int, int, int, str]:
    clean = raw.replace("<think>", "").replace("</think>", "").strip()
    m = re.search(r"\{[^{}]+\}", clean, re.S)
    if not m:
        return 0, 0, 0, "other"
    try:
        obj = json.loads(m.group(0))
        tension = int(obj.get("tension", obj.get("depth", 0)))
        voice = int(obj.get("voice", tension))
        resonance = int(obj.get("resonance", obj.get("timeless", 0)))
        lens = re.sub(r"[^a-zA-Z0-9 _-]+", "", str(obj.get("lens", obj.get("theme", "general")))).strip().lower()[:32] or "general"
        return (
            max(0, min(5, tension)),
            max(0, min(5, voice)),
            max(0, min(5, resonance)),
            lens,
        )
    except Exception:
        return 0, 0, 0, "other"


def score_candidates_mlx(
    candidates: List[Dict[str, Any]],
    model_id: str,
    offline: bool,
    lens_focus: str = "all",
) -> List[Dict[str, Any]]:
    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from mlx_lm import generate, load  # local Apple Silicon only

    print(f"  [close-reading] Loading local `{model_id}` to score {len(candidates)} candidates (ZERO text rewriting, lens={lens_focus})...")
    model, tok = load(model_id)
    lens_line = (
        "Open to ALL human domains: philosophy, sociology, anthropology, psychology, craft, poetics, "
        "culture, strategy, relationships, ethics, lived story, or metaphysics."
        if lens_focus == "all"
        else f"Prioritize passages illuminating these human lenses: {lens_focus} (while remaining open to any sharp human insight)."
    )
    sys_p = (
        "You are performing a strict **New Criticism close reading** of a raw human passage to curate a lasting personal core. "
        f"{lens_line} "
        "Do NOT judge by academic jargon; judge strictly by the living texture inside the words. "
        "Output ONLY valid JSON: {\"tension\": 1-5, \"voice\": 1-5, \"resonance\": 1-5, \"lens\": \"1-2 word domain\"}.\n"
        "STRICT CALIBRATION (be stingy with 4s and 5s! Most ordinary notes are 2 or 3):\n"
        "- tension: 5=holds genuine paradox, irony, or sharp human turn of thought (volta); 3=ordinary opinion; 1=errand/flat log.\n"
        "- voice: 5=unmistakable lived cadence, original imagery, or felt honesty; 3=generic phrasing; 1=dry status update.\n"
        "- resonance: 5=still illuminates what it means to be human 5 years later; 3=mildly interesting today; 1=fleeting context."
    )

    scored: List[Dict[str, Any]] = []
    for i, w in enumerate(candidates, 1):
        clip = " ".join(w["text"].split()[:220])
        msgs = [
            {"role": "system", "content": sys_p},
            {"role": "user", "content": f"Passage:\n\"{clip}\"\n\nReturn strict JSON now:"},
        ]
        try:
            prompt_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except TypeError:
            prompt_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        raw = generate(model, tok, prompt=prompt_str, max_tokens=56, verbose=False)
        tension, voice, resonance, lens = parse_json_score(raw)
        item = dict(w)
        item["tension"] = tension
        item["voice"] = voice
        item["resonance"] = resonance
        item["lens"] = lens
        item["total_score"] = tension + voice + resonance
        scored.append(item)
        if i % 40 == 0 or i == len(candidates):
            kept_so_far = sum(1 for x in scored if x["total_score"] >= 12)
            print(f"    [close-reading] scored {i}/{len(candidates)} -> {kept_so_far} keepers (score>=12/15)")

    del model
    return scored


def load_mind_witnesses(mind_path: Path) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(f"file:{mind_path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT urn, work_title, section, genre, created_at, word_count, text "
            "FROM witnesses WHERE genre != 'fiction' ORDER BY id ASC"
        ).fetchall()
    finally:
        conn.close()
    return [
        {
            "urn": r[0],
            "work_title": r[1] or "",
            "section": r[2] or "",
            "genre": r[3] or "essay",
            "created_at": r[4] or "",
            "word_count": int(r[5] or 0),
            "text": (r[6] or "").strip(),
        }
        for r in rows
        if (r[6] or "").strip()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="100% Local Domain-Agnostic New-Criticism Close-Reading Core Extractor (L0 -> L1/L2)")
    parser.add_argument("--mind-file", type=Path, required=True, help="Source L0 .mind cartridge (e.g. me.private.mind)")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output dir for clean core Markdown files")
    parser.add_argument("--review-md", type=Path, required=True, help="Human-readable Basted Review Sheet (.md)")
    parser.add_argument("--model", type=str, default=DEFAULT_MLX_MODEL)
    parser.add_argument("--lens", type=str, default="all", help="Human domain focus ('all' or comma-separated e.g. 'sociology,anthropology,poetics,philosophy')")
    parser.add_argument("--max-candidates", type=int, default=400, help="Top structural close-reading candidates to score locally")
    parser.add_argument("--min-total", type=int, default=12, help="Minimum combined score out of 15 (tension+voice+resonance)")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--no-llm", action="store_true", help="Deterministic Pass-1 only (instant dry test)")
    args = parser.parse_args()

    now_year = dt.datetime.now(dt.timezone.utc).year
    witnesses = load_mind_witnesses(args.mind_file)
    print(f"[extract_core] Loaded {len(witnesses):,} L0 witnesses from {args.mind_file.name}")

    ranked: List[Tuple[float, Dict[str, Any]]] = []
    for w in witnesses:
        sc = deterministic_candidate_score(w, now_year)
        if sc > 0:
            ranked.append((sc, w))
    ranked.sort(key=lambda x: x[0], reverse=True)
    candidates = [w for _, w in ranked[: args.max_candidates]]
    print(f"[extract_core] Pass 1 close-reading filter: {len(ranked):,} textured hits -> top {len(candidates)} candidates")

    if args.no_llm:
        selected = [dict(w, tension=4, voice=4, resonance=4, total_score=12, lens="general") for w in candidates]
    else:
        scored = score_candidates_mlx(candidates, args.model, offline=args.offline, lens_focus=args.lens)
        selected = [x for x in scored if x["total_score"] >= args.min_total]
        selected.sort(key=lambda x: (x["total_score"], x["created_at"]), reverse=True)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for old in args.out_dir.glob("*.md"):
        old.unlink()

    by_lens: Dict[str, List[Dict[str, Any]]] = {}
    total_words = 0
    for idx, item in enumerate(selected, 1):
        lens = item["lens"]
        by_lens.setdefault(lens, []).append(item)
        total_words += len(item["text"].split())
        date_tag = item["created_at"][:10] if len(item["created_at"]) >= 10 else "2026-01-01"
        slug = re.sub(r"[^a-z0-9]+", "_", lens).strip("_")[:24] or "core"
        out_file = args.out_dir / f"{date_tag}_{slug}_{idx:04d}.md"
        out_file.write_text(item["text"] + "\n", encoding="utf-8")

    lines = [
        "# Close-Reading Core Extraction — Basted Review Sheet\n",
        f"- **Source L0 Archive:** `{args.mind_file.name}` (`{len(witnesses):,}` total passages)",
        f"- **Lens Scope:** `{args.lens}` (New Criticism rubric: *tension · voice · resonance*)",
        f"- **Extracted L1/L2 Core:** **`{len(selected)}` verbatim passages** (`{total_words:,}` untouched human words)",
        f"- **Gate:** `tension + voice + resonance >= {args.min_total}/15` (0 words rewritten by AI)\n",
    ]
    for lens, items in sorted(by_lens.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"\n## {lens.title()} ({len(items)})\n")
        for it in items:
            lines.append(
                f"- **[{it['created_at'] or 'undated'} | T={it['tension']} V={it['voice']} R={it['resonance']} ({it['total_score']}/15)]** {it['text']}\n"
            )

    args.review_md.parent.mkdir(parents=True, exist_ok=True)
    args.review_md.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"[OK] Extracted {len(selected)} close-reading core passages ({total_words:,} words) across "
        f"{len(by_lens)} human lenses -> {args.out_dir} | Review sheet -> {args.review_md}"
    )


if __name__ == "__main__":
    main()
