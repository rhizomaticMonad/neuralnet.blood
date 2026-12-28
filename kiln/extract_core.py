#!/usr/bin/env python3
"""
Local L0 -> L1/L2 Philosophical & Worldview Core Extractor (`kiln/extract_core.py`)
===================================================================================

Implements Hierarchical Memory Modeling (HMM) cleanly on 100% local hardware:
  - L0 (`me.private.mind`): All raw episodic voice memos & notes (stays untouched for full recall).
  - L1/L2 (`me_core.private.mind`): Only timeless, high-depth philosophical, metaphysical,
    agency, and worldview passages—filtered 100% locally with ZERO AI rewriting of the author's words!

Two-Pass Local Pipeline:
  Pass 1 (Deterministic, <1s):
    - Drops everyday errands, logistics, checklists, bare links, and short fragments (<35 words).
    - Scores every witness on philosophical/reflective density + recency + intentional-source bonus.
  Pass 2 (Local MLX "Filter-Only" Scorer on Apple Silicon, zero cloud):
    - Runs the cached local 4-bit model to emit ONLY JSON `{depth: 1-5, timeless: 1-5, theme: "..."}`.
    - NEVER rewrites or edits a single word of the author's real passage.
    - Keeps passages meeting `--min-depth` & `--min-timeless`, writes a readable Basted Review Sheet
      (`me_core_review.md`), and exports clean dated Markdown ready for `neuralnet mind personal`!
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

CONCEPT_TERMS = (
    "mind", "consciousness", "awareness", "perspective", "monad", "agency", "freedom", "sovereign",
    "memory", "time", "meaning", "truth", "reality", "pattern", "patterns", "system", "systems",
    "attention", "presence", "stillness", "silence", "solitude", "ego", "fear", "clarity", "intention",
    "creation", "craft", "philosophy", "metaphys", "spirit", "soul", "universe", "emerg", "recursive",
    "mirror", "thought", "thinking", "understand", "wisdom", "compassion", "boundary", "boundaries",
    "evolution", "identity", "self", "human", "future", "language", "symbol", "alchemy", "gnosis",
    "chronomancer", "purpose", "discipline", "authentic", "connection", "love", "death", "infinite",
)


def deterministic_candidate_score(w: Dict[str, Any], now_year: int) -> float:
    text = w["text"].strip()
    words = text.split()
    n_words = len(words)
    if n_words < 35 or n_words > 420:
        return -1.0
    if MUNDANE_RE.search(text):
        return -1.0
    low = text.lower()
    # Skip code dumps or raw URL noise
    if low.count("http://") + low.count("https://") >= 2 or low.count("{") >= 4:
        return -1.0

    concept_hits = sum(1 for term in CONCEPT_TERMS if term in low)
    if concept_hits == 0:
        return -1.0

    score = float(concept_hits) * 2.0
    # Reward medium-length coherent thoughts (60..240 words)
    if 60 <= n_words <= 240:
        score += 3.0
    # Intentional philosophical folders / recent reflections get priority
    work_low = (w["work_title"] or "").lower()
    if "chronomancer" in work_low or "pattern" in work_low or "gnosis" in work_low:
        score += 4.0
    created = w["created_at"] or ""
    if len(created) >= 4 and created[:4].isdigit() and int(created[:4]) >= now_year:
        score += 2.0
    # Slight density normalization so long rambles don't win purely by length
    density = concept_hits / max(1.0, n_words / 50.0)
    score += min(6.0, density * 1.5)
    return score


def parse_json_score(raw: str) -> Tuple[int, int, str]:
    clean = raw.replace("<think>", "").replace("</think>", "").strip()
    m = re.search(r"\{[^{}]+\}", clean, re.S)
    if not m:
        return 0, 0, "other"
    try:
        obj = json.loads(m.group(0))
        depth = int(obj.get("depth", 0))
        timeless = int(obj.get("timeless", 0))
        theme = re.sub(r"[^a-zA-Z0-9 _-]+", "", str(obj.get("theme", "general"))).strip().lower()[:32] or "general"
        return max(0, min(5, depth)), max(0, min(5, timeless)), theme
    except Exception:
        return 0, 0, "other"


def score_candidates_mlx(
    candidates: List[Dict[str, Any]],
    model_id: str,
    offline: bool,
) -> List[Dict[str, Any]]:
    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from mlx_lm import generate, load  # local Apple Silicon only

    print(f"  [filter-only] Loading local `{model_id}` to score {len(candidates)} candidates (ZERO text rewriting)...")
    model, tok = load(model_id)
    sys_p = (
        "You are a strict archival curator scoring a human passage for inclusion in a timeless philosophical core. "
        "Output ONLY a single JSON object with keys: "
        '{"depth": 1-5, "timeless": 1-5, "theme": "2-word-topic"}. '
        "depth=5 means genuine philosophical, metaphysical, psychological, or agency insight; depth=1 means casual chatter or logistics. "
        "timeless=5 means still meaningful 5 years from now without knowing what happened that day; timeless=1 means tied to a mundane errand or fleeting event. "
        "Output ONLY valid JSON."
    )

    scored: List[Dict[str, Any]] = []
    for i, w in enumerate(candidates, 1):
        clip = " ".join(w["text"].split()[:220])
        msgs = [
            {"role": "system", "content": sys_p},
            {"role": "user", "content": f"Passage:\n\"{clip}\"\n\nReturn JSON now:"},
        ]
        try:
            prompt_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except TypeError:
            prompt_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        raw = generate(model, tok, prompt=prompt_str, max_tokens=48, verbose=False)
        depth, timeless, theme = parse_json_score(raw)
        item = dict(w)
        item["depth"] = depth
        item["timeless"] = timeless
        item["theme"] = theme
        scored.append(item)
        if i % 40 == 0 or i == len(candidates):
            kept_so_far = sum(1 for x in scored if x["depth"] >= 4 and x["timeless"] >= 4)
            print(f"    [filter-only] scored {i}/{len(candidates)} -> {kept_so_far} high-signal (depth>=4 & timeless>=4)")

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
    parser = argparse.ArgumentParser(description="100% Local Philosophical & Worldview Core Extractor (L0 -> L1/L2)")
    parser.add_argument("--mind-file", type=Path, required=True, help="Source L0 .mind cartridge (e.g. me.private.mind)")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output dir for clean core Markdown files")
    parser.add_argument("--review-md", type=Path, required=True, help="Human-readable Basted Review Sheet (.md)")
    parser.add_argument("--model", type=str, default=DEFAULT_MLX_MODEL)
    parser.add_argument("--max-candidates", type=int, default=400, help="Top deterministic candidates to LLM-score locally")
    parser.add_argument("--min-depth", type=int, default=4)
    parser.add_argument("--min-timeless", type=int, default=4)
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
    print(f"[extract_core] Pass 1 deterministic filter: {len(ranked):,} reflective hits -> top {len(candidates)} candidates")

    if args.no_llm:
        selected = [dict(w, depth=4, timeless=4, theme="reflective") for w in candidates]
    else:
        scored = score_candidates_mlx(candidates, args.model, offline=args.offline)
        selected = [
            x for x in scored if x["depth"] >= args.min_depth and x["timeless"] >= args.min_timeless
        ]
        # Sort by depth+timeless desc, then newest first
        selected.sort(key=lambda x: (x["depth"] + x["timeless"], x["created_at"]), reverse=True)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    # Clear stale exports in out_dir so incremental re-runs stay pure
    for old in args.out_dir.glob("*.md"):
        old.unlink()

    by_theme: Dict[str, List[Dict[str, Any]]] = {}
    total_words = 0
    for idx, item in enumerate(selected, 1):
        theme = item["theme"]
        by_theme.setdefault(theme, []).append(item)
        total_words += len(item["text"].split())
        date_tag = item["created_at"][:10] if len(item["created_at"]) >= 10 else "2026-01-01"
        slug = re.sub(r"[^a-z0-9]+", "_", theme).strip("_")[:24] or "core"
        out_file = args.out_dir / f"{date_tag}_{slug}_{idx:04d}.md"
        out_file.write_text(item["text"] + "\n", encoding="utf-8")

    # Write clean, inspectable Basted Review Sheet grouped by theme (zero words altered!)
    lines = [
        f"# Pure Philosophical & Worldview Core — Basted Review Sheet\n",
        f"- **Source L0 Archive:** `{args.mind_file.name}` (`{len(witnesses):,}` total passages)",
        f"- **Extracted L1/L2 Core:** **`{len(selected)}` verbatim passages** (`{total_words:,}` untouched human words)",
        f"- **Gate:** `depth >= {args.min_depth}` AND `timeless >= {args.min_timeless}` (0 words rewritten by AI)\n",
    ]
    for theme, items in sorted(by_theme.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"\n## {theme.title()} ({len(items)})\n")
        for it in items:
            lines.append(f"- **[{it['created_at'] or 'undated'} | depth={it['depth']} timeless={it['timeless']}]** {it['text']}\n")

    args.review_md.parent.mkdir(parents=True, exist_ok=True)
    args.review_md.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"[OK] Extracted {len(selected)} pure philosophical passages ({total_words:,} words) across "
        f"{len(by_theme)} themes -> {args.out_dir} | Review sheet -> {args.review_md}"
    )


if __name__ == "__main__":
    main()
