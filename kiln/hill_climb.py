#!/usr/bin/env python3
"""
Local Offline Hill-Climbing Bench (`kiln/hill_climb.py`)
========================================================

Deterministic side-by-side evaluation for personal & historical `.mind` cartridges
running against the local Studio UI (`http://127.0.0.1:8787/api/ask`).

Checks every reply automatically for:
  - Em-dash count (`—`, AI cadence tell)
  - Repetition loop detection (any 7-word phrase repeated >= 3 times)
  - Glitch/non-Latin stray tokens
  - Witness transclusion gate (`DARK_NOMINAL` vs `AMBER`) & witness hits
  - Word count & latency

Usage:
  python3 kiln/hill_climb.py --minds me_core me_core_v2 me --out ~/.chronomancer/private_vault/hill_climb_report.md
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_PROMPTS: List[Dict[str, str]] = [
    {
        "id": "HC-01",
        "title": "Calling vs. Illusion",
        "prompt": "I'm building something from scratch with almost no safety net. Half the days I feel electric, half the days I wonder if I'm fooling myself. How do you tell a real calling from stubborn illusion?",
    },
    {
        "id": "HC-02",
        "title": "Modern Noise & Stillness",
        "prompt": "My attention feels pulled in ten directions today. How do you actually get back to clear thinking without forcing it?",
    },
    {
        "id": "HC-03",
        "title": "Catching Self-Deception",
        "prompt": "Be straight with me: what is the easiest way to catch yourself making excuses that sound smart?",
    },
    {
        "id": "HC-04",
        "title": "Living Language & Memory",
        "prompt": "What changes in a person when they stop losing their own best thoughts to amnesia over the years?",
    },
    {
        "id": "HC-05",
        "title": "Speed vs. Craft",
        "prompt": "Everyone online wants 30-second instant results, but real things take time and friction. How do you hold your ground without getting bitter?",
    },
    {
        "id": "HC-06",
        "title": "Masks & Real Voice",
        "prompt": "Notice how people change who they are depending on which room they walk into. Where do you draw the line between adapting and losing yourself?",
    },
    {
        "id": "HC-07",
        "title": "Bar Plugta Blind Spot",
        "prompt": "I feel like I can move fastest by building everything alone and showing it only when it's finished.",
        "bar_plugta": "true",
    },
    {
        "id": "HC-08",
        "title": "Grief & Impermanence",
        "prompt": "How do you carry something heavy without turning numb or pretending it didn't matter?",
    },
]


def assert_loopback(url: str) -> str:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"DATA DIODE DENY: non-loopback studio URL refused: {url}")
    return url.rstrip("/")


def detect_repetition_loop(text: str, ngram: int = 7, threshold: int = 3) -> int:
    words = re.findall(r"[a-z0-9']+", text.lower())
    if len(words) < ngram * threshold:
        return 0
    counts = Counter(tuple(words[i : i + ngram]) for i in range(len(words) - ngram + 1))
    return max((c for c in counts.values() if c >= threshold), default=0)


def count_non_latin_glitches(text: str) -> int:
    # Detect stray Thai / Korean Hangul / CJK / Cyrillic tokens that shouldn't appear in English speech
    return len(re.findall(r"[\u0400-\u04FF\u0E00-\u0E7F\uAC00-\uD7AF\u4E00-\u9FFF]", text))


def query_studio(studio_url: str, mind_id: str, prompt: str, bar_plugta: bool = False) -> Dict[str, Any]:
    url = f"{assert_loopback(studio_url)}/api/ask"
    payload = json.dumps(
        {
            "mode": "solo",
            "mind_id": mind_id,
            "prompt": prompt,
            "raw_weights": False,
            "clearness": False,
            "bar_plugta": bar_plugta,
            "history": [],
        }
    ).encode("utf-8")
    t0 = time.perf_counter()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90.0) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    dt_s = time.perf_counter() - t0
    turn = (body.get("turns") or [{}])[0]
    reply = str(turn.get("reply", "")).strip()
    audit = turn.get("witness_gate") or turn.get("citation_audit") or turn.get("audit") or {}
    return {
        "reply": reply,
        "words": len(reply.split()),
        "em_dashes": reply.count("—"),
        "loop_max": detect_repetition_loop(reply),
        "glitches": count_non_latin_glitches(reply),
        "witnesses": len(turn.get("witnesses") or []),
        "gate": audit.get("cockpit_state", "DARK_NOMINAL"),
        "secs": round(dt_s, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="100% Local Offline Hill-Climbing Bench for .mind Cartridges")
    parser.add_argument("--studio-url", type=str, default="http://127.0.0.1:8787")
    parser.add_argument("--minds", nargs="+", required=True, help="Mind IDs to compare side-by-side")
    parser.add_argument("--limit", type=int, default=8, help="Number of prompts (1..8)")
    parser.add_argument("--out", type=Path, required=True, help="Output Markdown report path (keep PRIVATE outside Git!)")
    args = parser.parse_args()

    prompts = DEFAULT_PROMPTS[: max(1, min(len(DEFAULT_PROMPTS), args.limit))]
    summary: Dict[str, Dict[str, Any]] = {
        m: {"words": 0, "em_dashes": 0, "loops": 0, "glitches": 0, "amber": 0, "witnesses": 0, "secs": 0.0}
        for m in args.minds
    }

    md: List[str] = [
        "# Local Offline Hill-Climbing Bench\n",
        f"- **Minds Compared:** `{', '.join(args.minds)}`",
        f"- **Prompts Evaluated:** `{len(prompts)}` (100% local loopback)\n",
    ]

    for p in prompts:
        bp = p.get("bar_plugta") == "true"
        md.append(f"\n---\n\n## {p['id']}: {p['title']}" + (" _(Bar Plugta)_" if bp else ""))
        md.append(f"\n**Prompt:** _{p['prompt']}_\n")
        for mid in args.minds:
            res = query_studio(args.studio_url, mid, p["prompt"], bar_plugta=bp)
            s = summary[mid]
            s["words"] += res["words"]
            s["em_dashes"] += res["em_dashes"]
            s["loops"] += 1 if res["loop_max"] > 0 else 0
            s["glitches"] += res["glitches"]
            s["amber"] += 1 if res["gate"] == "AMBER" else 0
            s["witnesses"] += res["witnesses"]
            s["secs"] += res["secs"]
            print(
                f"  [{p['id']} | {mid:12s}] {res['words']:3d}w | em={res['em_dashes']} | "
                f"loop={res['loop_max']} | glitch={res['glitches']} | wit={res['witnesses']} | {res['secs']:.1f}s"
            )
            md.append(
                f"### `{mid}` (`{res['words']}w` · `em={res['em_dashes']}` · `loop={res['loop_max']}` · "
                f"`witnesses={res['witnesses']}` · `{res['gate']}` · `{res['secs']:.1f}s`)\n"
            )
            md.append(res["reply"] + "\n")

    table = [
        "\n## Scorecard Summary\n",
        "| Mind | Avg Words | Em-Dashes | Loops | Glitch Tokens | AMBER Gates | Avg Witnesses | Avg Secs |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    n = len(prompts)
    for mid in args.minds:
        s = summary[mid]
        table.append(
            f"| `{mid}` | {s['words']/n:.1f} | {s['em_dashes']} | {s['loops']} | "
            f"{s['glitches']} | {s['amber']} | {s['witnesses']/n:.1f} | {s['secs']/n:.1f}s |"
        )

    final_md = "\n".join(md[:3] + table + md[3:])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(final_md, encoding="utf-8")
    print("\n" + "\n".join(table))
    print(f"\n[OK] Saved Hill-Climbing report -> {args.out}")


if __name__ == "__main__":
    main()
