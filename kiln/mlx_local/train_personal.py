#!/usr/bin/env python3
"""
100% Local Private Apple Silicon MLX LoRA Kiln (`kiln/mlx_local/train_personal.py`)
===================================================================================

Resolves the private-training deadlock cleanly:
  - `colab/train_mind.py` rightly blocks PRIVATE personal minds from ever touching cloud CUDA.
  - This trainer runs 100% locally on a 16 GB Apple Silicon MacBook using `mlx_lm.lora`
    on a 4B 4-bit base (`mlx-community/Qwen3-4B-Instruct-2507-4bit`, ~5-7 GB peak RAM!).
  - Supports **chronological recency weighting** (recent thoughts/kernels weighted 2x so
    `me.mind` reflects who you are becoming, while full history stays searchable in SQLite).
  - Embeds the trained MLX adapter (and optional GGUF LoRA for `llama-server`) directly back
    into `<id>.private.mind` atomically, preserving all witnesses, replays, and lineage.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import platform
import random
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_MLX_BASE = "mlx-community/Qwen3-4B-Instruct-2507-4bit"


def assert_local_private_host() -> None:
    """Data Diode: refuse to run private personal training on Colab / cloud CUDA hosts."""
    if os.environ.get("COLAB_RELEASE_TAG") or Path("/content/drive").exists():
        raise RuntimeError("[DATA DIODE DENY] Refusing to train PRIVATE personal mind inside Google Colab!")


def load_witnesses_from_mind(mind_path: Path) -> Tuple[Dict[str, str], List[Dict[str, Any]]]:
    conn = sqlite3.connect(f"file:{mind_path}?mode=ro", uri=True)
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        rows = conn.execute(
            "SELECT urn, work_title, section, genre, created_at, word_count, text "
            "FROM witnesses WHERE genre != 'fiction' ORDER BY id ASC"
        ).fetchall()
    finally:
        conn.close()
    witnesses = [
        {
            "urn": r[0],
            "work_title": r[1],
            "section": r[2],
            "genre": r[3],
            "created_at": r[4] or "",
            "word_count": int(r[5] or 0),
            "text": r[6] or "",
        }
        for r in rows
        if (r[6] or "").strip()
    ]
    return meta, witnesses


def recency_multiplier(created_at: str, now_year: int, boost: float) -> int:
    """Weight recent thoughts (last 18 months / current & prior year) higher in training order."""
    if boost <= 1.0 or len(created_at) < 4 or not created_at[:4].isdigit():
        return 1
    yr = int(created_at[:4])
    if yr >= now_year - 1:
        return max(1, int(round(boost)))
    return 1


def chunk_words(text: str, max_words: int = 260, min_words: int = 18) -> List[str]:
    """Split long voice-memo paragraphs cleanly so prompt+response NEVER exceeds max_seq_length (zero --mask-prompt NaN!)."""
    words = text.split()
    if len(words) <= max_words:
        return [text] if len(words) >= min_words else []
    out: List[str] = []
    for i in range(0, len(words), max_words):
        seg = words[i : i + max_words]
        if len(seg) >= min_words:
            out.append(" ".join(seg))
    return out


def build_mlx_dataset(
    meta: Dict[str, str],
    witnesses: List[Dict[str, Any]],
    data_dir: Path,
    recency_boost: float,
    seed: int,
) -> Dict[str, Any]:
    """
    Create MLX-compatible `train.jsonl` and `valid.jsonl` mixing:
      - Chronologically weighted primary voice completions (CPT-in-chat form)
      - RAFT-style grounded self-reflection prompts (oracle + distractor witness)
    All segments are bounded (~260 words) so `system + user + assistant` stays well inside
    `max_seq_length=1024` with zero truncation and valid non-NaN masked validation loss!
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    display_name = meta.get("display_name", "Personal Mind")
    sys_prompt = (
        f"You are speaking in the grounded, unvarnished voice and conceptual perspective of {display_name}. "
        "Never flatter, never use generic assistant filler, and never fabricate quotes."
    )

    now_year = dt.datetime.now(dt.timezone.utc).year
    rng = random.Random(seed)
    examples: List[Dict[str, Any]] = []

    for idx, w in enumerate(witnesses):
        chunks = chunk_words(w["text"].strip(), max_words=260, min_words=18)
        if not chunks:
            continue
        mult = recency_multiplier(w["created_at"], now_year, recency_boost)
        for c_idx, text in enumerate(chunks):
            user_q = (
                f"Speak plainly in your own cadence on the core idea inside your note "
                f"({w['work_title']} — {w['section']})."
            )
            sys_use = sys_prompt
            if (idx + c_idx) % 2 == 0 and len(witnesses) >= 3:
                dist = witnesses[(idx + max(1, len(witnesses) // 3)) % len(witnesses)]
                oracle_clip = " ".join(text.split()[:120])
                dist_clip = " ".join(dist["text"].split()[:100])
                sys_use = (
                    f"{sys_prompt}\n\nVerified Verbatim Witnesses:\n"
                    f"[1] ({w['work_title']} — {w['section']}): {oracle_clip}\n"
                    f"[2] ({dist['work_title']} — {dist['section']}): {dist_clip}"
                )

            row = {
                "messages": [
                    {"role": "system", "content": sys_use},
                    {"role": "user", "content": user_q},
                    {"role": "assistant", "content": text},
                ]
            }
            for _ in range(mult):
                examples.append(row)

    if len(examples) < 4:
        raise RuntimeError(f"Need at least 4 clean witnesses in `{meta.get('mind_id', '?')}` to train (got {len(examples)}).")

    rng.shuffle(examples)
    val_n = max(1, min(32, len(examples) // 10))
    valid_rows = examples[:val_n]
    train_rows = examples[val_n:]

    for fname, rows in (("train.jsonl", train_rows), ("valid.jsonl", valid_rows)):
        tmp = data_dir / f"{fname}.tmp"
        with tmp.open("w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, data_dir / fname)

    return {
        "witnesses_used": len(witnesses),
        "train_examples": len(train_rows),
        "valid_examples": len(valid_rows),
        "recency_boost": recency_boost,
    }


def embed_adapters_into_mind(
    mind_path: Path,
    adapter_dir: Path,
    base_model: str,
    gguf_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Atomically embed trained MLX (and optional GGUF) adapter blobs back into `<id>.private.mind`."""
    mlx_st = adapter_dir / "adapters.safetensors"
    mlx_cfg_p = adapter_dir / "adapter_config.json"
    if not mlx_st.exists():
        raise FileNotFoundError(f"Expected trained MLX weights at {mlx_st}")

    mlx_bytes = mlx_st.read_bytes()
    mlx_sha = hashlib.sha256(mlx_bytes).hexdigest()
    cfg_txt = mlx_cfg_p.read_text(encoding="utf-8") if mlx_cfg_p.exists() else "{}"
    cfg = json.loads(cfg_txt)
    lparams = cfg.get("lora_parameters", {})
    rank = int(lparams.get("rank", cfg.get("rank", 16)))
    scale = float(lparams.get("scale", 2.0))
    alpha = scale * rank

    conn = sqlite3.connect(str(mind_path))
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute(
            """
            INSERT OR REPLACE INTO adapter_blobs (name, format, rank, alpha, scale, sha256, config_json, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("mlx", "mlx_safetensors", rank, alpha, scale, mlx_sha, cfg_txt, mlx_bytes),
        )
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('base_model', ?)", (base_model,))
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_r', ?)", (str(rank),))
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_scale', ?)", (f"{scale:.6f}",))
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_sha256', ?)", (mlx_sha,))

        embedded = {"mlx_bytes": len(mlx_bytes), "mlx_sha256": mlx_sha}
        if gguf_path and gguf_path.exists():
            gguf_bytes = gguf_path.read_bytes()
            gguf_sha = hashlib.sha256(gguf_bytes).hexdigest()
            conn.execute(
                """
                INSERT OR REPLACE INTO adapter_blobs (name, format, rank, alpha, scale, sha256, config_json, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("gguf", "gguf_lora", rank, alpha, scale, gguf_sha, cfg_txt, gguf_bytes),
            )
            embedded["gguf_bytes"] = len(gguf_bytes)
            embedded["gguf_sha256"] = gguf_sha

        now_utc = dt.datetime.now(dt.timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO lineage (created_utc, kind, materials_json, products_json, payload_json) VALUES (?, ?, ?, ?, ?)",
            (
                now_utc,
                "train_personal_mlx_local",
                json.dumps({"base_model": base_model, "host": platform.machine()}),
                json.dumps(embedded),
                json.dumps({"trainer": "kiln/mlx_local/train_personal.py", "offline": True}),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return embedded


def main() -> None:
    assert_local_private_host()
    parser = argparse.ArgumentParser(description="100% Local Offline Apple Silicon MLX LoRA Kiln for Private .mind Cartridges")
    parser.add_argument("--mind-file", type=Path, required=True, help="Path to <id>.private.mind cartridge")
    parser.add_argument("--model", type=str, default=DEFAULT_MLX_BASE, help="Local/cached 4-bit MLX base model")
    parser.add_argument("--work-dir", type=Path, default=Path(".local_kiln_work"), help="Local scratch dir for dataset & adapter")
    parser.add_argument("--iters", type=int, default=0, help="0 = auto epoch-capped (~2.0 epochs); >0 overrides")
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--num-layers", type=int, default=16, help="Number of transformer layers to adapt (16 fits 16 GB easily)")
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--max-seq-length", type=int, default=1024)
    parser.add_argument("--recency-boost", type=float, default=2.0, help="Weight multiplier for recent (last 2 yrs) notes")
    parser.add_argument("--offline", action="store_true", help="Set HF_HUB_OFFLINE=1 (Airplane Mode, requires pre-cached base)")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--dry-run", action="store_true", help="Build dataset and print exact mlx_lm.lora command without training")
    args = parser.parse_args()

    meta, witnesses = load_witnesses_from_mind(args.mind_file)
    mind_id = meta.get("mind_id", args.mind_file.stem)
    data_dir = args.work_dir / mind_id / "data"
    adapter_dir = args.work_dir / mind_id / "adapter"
    adapter_dir.mkdir(parents=True, exist_ok=True)

    stats = build_mlx_dataset(meta, witnesses, data_dir, recency_boost=args.recency_boost, seed=args.seed)
    auto_iters = max(40, min(600, int(math.ceil((stats["train_examples"] * 2.0) / max(1, args.batch_size)))))
    eff_iters = args.iters if args.iters > 0 else auto_iters

    cmd = [
        sys.executable, "-m", "mlx_lm", "lora",
        "--model", args.model,
        "--data", str(data_dir),
        "--train",
        "--fine-tune-type", "lora",
        "--optimizer", "adamw",
        "--mask-prompt",
        "--batch-size", str(args.batch_size),
        "--grad-accumulation-steps", "4",
        "--num-layers", str(args.num_layers),
        "--iters", str(eff_iters),
        "--learning-rate", str(args.lr),
        "--max-seq-length", str(args.max_seq_length),
        "--grad-checkpoint",
        "--steps-per-report", "10",
        "--steps-per-eval", "50",
        "--save-every", "50",
        "--adapter-path", str(adapter_dir),
        "--seed", str(args.seed),
    ]

    print(f"=== Local Private MLX Kiln (`{mind_id}`) ===")
    print(f"  Base model : {args.model} (4-bit, ~5-7 GB peak on 16 GB Mac)")
    print(f"  Dataset    : {stats['train_examples']} train / {stats['valid_examples']} val (recency_boost={args.recency_boost}x)")
    print(f"  Iterations : {eff_iters} (batch={args.batch_size}, grad_checkpoint=ON)")

    if args.dry_run:
        print("  [dry-run] Command:", " ".join(cmd))
        return

    env = os.environ.copy()
    if args.offline:
        env["HF_HUB_OFFLINE"] = "1"
        env["TRANSFORMERS_OFFLINE"] = "1"

    subprocess.run(cmd, env=env, check=True)
    embedded = embed_adapters_into_mind(args.mind_file, adapter_dir, base_model=args.model)
    print(f"[OK] Embedded local MLX adapter into `{args.mind_file}` -> {json.dumps(embedded)}")


if __name__ == "__main__":
    main()
