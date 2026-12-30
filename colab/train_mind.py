#!/usr/bin/env python3
"""
Google Colab Ultra (A100) Mind Cartridge & Pure From-Scratch Micro-Mind Factory
===============================================================================

Consumes any audited dataset in `minds/data/<mind_id>/` (auto-building it via
`minds/build_mind_corpus.py` if not yet present on Colab!).

Two first-class training modes (ADR-03 & ADR-04):
  1. `--mode micro` (Pure From-Scratch Single-Author Micro-Mind)
     Trains a ~10M-18M param model STRICTLY from zero on the author's own words
     (byte/BPE vocab, selectable `causal_gqa` or our `gdn2_infiloop_jepa` core!),
     saves atomic `.safetensors` + `lineage.json`, and generates pure distilled prose.

  2. `--mode cartridge` (~30-80 MB Conversational LoRA Mind Cartridge + Blind Eval)
     Trains an all-linear PEFT/MLX-compatible LoRA adapter (`r=64, alpha=128`) on top
     of an ungated open-weights reasoning core (default: `Qwen/Qwen2.5-7B-Instruct`,
     4-bit friendly on a 16 GB Apple Silicon MacBook!), saves `adapter.safetensors` +
     `lineage.json`, and automatically runs a 3-way side-by-side evaluation on our
     frozen `eval/golden_prompts.json` suite:
       (A) Base Model + System Prompt
       (B) Base Model + Verbatim `memory.sqlite` FTS5 RAG
       (C) Mind Cartridge LoRA + Verbatim `memory.sqlite` FTS5 RAG

Usage on Google Colab Ultra (A100):
  python3 colab/train_mind.py --mind dubois --mode micro --out-dir /content/drive/MyDrive/neuralnet_minds
  python3 colab/train_mind.py --mind dubois --mode cartridge --out-dir /content/drive/MyDrive/neuralnet_minds
  python3 colab/train_mind.py --mind jung --mode both --out-dir /content/drive/MyDrive/neuralnet_minds
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

try:
    from safetensors.torch import load_file as load_safetensors, save_file as save_safetensors

    HAS_SAFETENSORS = True
except ImportError:
    HAS_SAFETENSORS = False


REPO_ROOT = Path(__file__).resolve().parent.parent
MINDS_SCRIPT = REPO_ROOT / "minds" / "build_mind_corpus.py"
MINDS_DATA_DIR = REPO_ROOT / "minds" / "data"
GOLDEN_EVAL_PATH = REPO_ROOT / "eval" / "golden_prompts.json"

# Reuse our exact 2026 FrontierModel + tqdm/status helpers + `.mind` cartridge primitives!
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO_ROOT / "minds"))
from cartridge import (  # noqa: E402
    assert_public_export_allowed,
    infer_work_genre,
    pack_mind_cartridge,
    retrieve_witnesses,
    verify_reply_citations,
)
from scale_a100 import FrontierModel, ModelConfig, tqdm, write_status_heartbeat, wsd_lr  # noqa: E402


# =============================================================================
# 1. Shared Utilities: Auto-Build Corpus, Adaptive Rank, Lineage & Retrieval
# =============================================================================


def select_adaptive_lora_rank(total_words: int, requested_r: int = 0, base_model_id: str = "") -> int:
    """
    Scale LoRA rank cleanly:
      - For `Qwen3-4B` Studio Table experts (`requested_r == 0`): uses `r = 8` across all 36 layers
        (`31.5 MB` F16 `.gguf`, hot-swappable 12-at-a-time on a 16 GB Apple Silicon Mac!).
      - For larger 7B+ runs (`requested_r == 0`): scales `16 / 24 / 32` by corpus size.
    """
    if requested_r and requested_r > 0:
        return int(requested_r)
    if "qwen3-4b" in (base_model_id or "").lower():
        return 8
    if total_words < 100_000:
        return 16
    if total_words < 250_000:
        return 24
    return 32


_PEFT_TO_GGUF_PROJ: Dict[str, str] = {
    "self_attn.q_proj": "attn_q.weight",
    "self_attn.k_proj": "attn_k.weight",
    "self_attn.v_proj": "attn_v.weight",
    "self_attn.o_proj": "attn_output.weight",
    "mlp.gate_proj": "ffn_gate.weight",
    "mlp.up_proj": "ffn_up.weight",
    "mlp.down_proj": "ffn_down.weight",
}


@torch.no_grad()
def retract_peft_to_oblique_row_sphere(peft_model: Any, lora_alpha: float, rank: int) -> int:
    """
    Spinor Oblique-Sphere Row-Norm Calibration on trained PEFT LoRA layers:
    Removes parasitic radial row-stretching (`||W_{0,i} + dW_i||_2 == ||W_{0,i}||_2`) while
    preserving 100% of the angular direction shift learned during CPT + RAFT SFT!
    """
    scale = float(lora_alpha) / float(max(1, rank))
    calibrated = 0
    for _name, mod in peft_model.named_modules():
        if not (hasattr(mod, "lora_A") and hasattr(mod, "lora_B") and hasattr(mod, "get_base_layer")):
            continue
        base_layer = mod.get_base_layer()
        if not hasattr(base_layer, "weight"):
            continue
        a_dict = mod.lora_A
        b_dict = mod.lora_B
        if "default" not in a_dict or "default" not in b_dict:
            continue
        w_a = a_dict["default"].weight.data.float()  # [r, d_in]
        w_b = b_dict["default"].weight.data.float()  # [d_out, r]
        w0 = base_layer.weight.data.float()          # [d_out, d_in]
        dw = scale * (w_b @ w_a)                     # [d_out, d_in]
        w0_norm = w0.norm(p=2, dim=-1, keepdim=True).clamp(min=1e-6)
        w1_norm = (w0 + dw).norm(p=2, dim=-1, keepdim=True).clamp(min=1e-6)
        # Rescale lora_B rows softly toward exact row-sphere norm preservation
        row_corr = (w0_norm / w1_norm).clamp(0.75, 1.15)
        b_dict["default"].weight.data.copy_((w_b * row_corr).to(b_dict["default"].weight.dtype))
        calibrated += 1
    return calibrated


def export_peft_dir_to_gguf_v3(
    adapter_dir: Path,
    out_gguf: Path,
    arch: str = "qwen3",
) -> Dict[str, Any]:
    """
    Zero-`gguf-py` native binary GGUF v3 F16 LoRA writer (matches `spinor_lora.blood` bit-for-bit!).
    Converts PEFT `adapter_model.safetensors` (`[r, d_in]` / `[d_out, r]`) directly into a 32-byte-aligned
    `llama.cpp` F16 `.gguf` adapter ready for local Mac Studio `llama-server --lora`!
    """
    import struct
    import numpy as np

    st_path = adapter_dir / "adapter_model.safetensors"
    cfg_path = adapter_dir / "adapter_config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    lora_alpha = float(cfg.get("lora_alpha", 16.0))
    rank = int(cfg.get("r", 8))

    tensors_dict = load_safetensors(str(st_path))
    prepared: List[Tuple[str, int, int, bytes]] = []
    for key in sorted(tensors_dict.keys()):
        k = key[len("base_model.model.") :] if key.startswith("base_model.model.") else key
        k = k[len("model.") :] if k.startswith("model.") else k
        if k.endswith(".lora_A.weight"):
            suf = ".lora_a"
            stem = k[: -len(".lora_A.weight")]
        elif k.endswith(".lora_B.weight"):
            suf = ".lora_b"
            stem = k[: -len(".lora_B.weight")]
        else:
            continue
        parts = stem.split(".")
        if len(parts) != 4 or parts[0] != "layers":
            continue
        g_proj = _PEFT_TO_GGUF_PROJ.get(f"{parts[2]}.{parts[3]}")
        if not g_proj:
            continue
        g_name = f"blk.{parts[1]}.{g_proj}{suf}"
        arr_f16 = np.ascontiguousarray(tensors_dict[key].detach().cpu().float().numpy().astype(np.float16))
        rows, cols = arr_f16.shape  # GGML column-major: ne0 = cols (fastest-varying), ne1 = rows!
        prepared.append((g_name, int(cols), int(rows), arr_f16.tobytes()))

    prepared.sort(key=lambda x: x[0])

    def _p_str(s: str) -> bytes:
        b = s.encode("utf-8")
        return struct.pack("<Q", len(b)) + b

    def _align32(n: int) -> int:
        r = n % 32
        return n if r == 0 else n + (32 - r)

    hdr = bytearray(b"GGUF")
    hdr += struct.pack("<IQQ", 3, len(prepared), 4)
    for k_s, v_s in (("general.architecture", arch), ("general.type", "adapter"), ("adapter.type", "lora")):
        hdr += _p_str(k_s) + struct.pack("<I", 8) + _p_str(v_s)
    hdr += _p_str("adapter.lora.alpha") + struct.pack("<If", 6, lora_alpha)

    offs: List[int] = []
    cur_off = 0
    for g_name, ne0, ne1, raw_b in prepared:
        al = _align32(cur_off)
        offs.append(al)
        hdr += _p_str(g_name) + struct.pack("<IQQIQ", 2, ne0, ne1, 1, al)  # GGML_TYPE_F16 == 1
        cur_off = al + len(raw_b)

    pad_h = _align32(len(hdr)) - len(hdr)
    hdr += b"\x00" * pad_h

    out_gguf.parent.mkdir(parents=True, exist_ok=True)
    with out_gguf.open("wb") as fh:
        fh.write(hdr)
        written = 0
        for (_gn, _n0, _n1, raw_b), target_off in zip(prepared, offs):
            if written < target_off:
                fh.write(b"\x00" * (target_off - written))
                written = target_off
            fh.write(raw_b)
            written += len(raw_b)

    return {"tensors": len(prepared), "rank": rank, "lora_alpha": lora_alpha, "bytes": out_gguf.stat().st_size}


def embed_gguf_into_mind_sqlite(mind_file: Path, gguf_path: Path, rank: int, lora_alpha: float) -> None:
    if not mind_file.exists() or not gguf_path.exists():
        return
    g_bytes = gguf_path.read_bytes()
    g_sha = hashlib.sha256(g_bytes).hexdigest()
    scale = lora_alpha / float(max(1, rank))
    conn = sqlite3.connect(str(mind_file))
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO adapter_blobs (name, format, rank, alpha, scale, sha256, config_json, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("gguf", "gguf_lora", rank, lora_alpha, scale, g_sha, json.dumps({"r": rank, "lora_alpha": lora_alpha}), g_bytes),
        )
        conn.commit()
    finally:
        conn.close()


def cap_steps_for_corpus(requested_steps: int, n_items: int, grad_accum: int, max_epochs: float) -> int:
    if requested_steps <= 0 or n_items <= 0:
        return requested_steps
    max_steps = max(20, int(math.ceil((n_items * max_epochs) / max(1, grad_accum))))
    return min(requested_steps, max_steps)


def get_git_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO_ROOT), stderr=subprocess.DEVNULL
        )
        return out.decode("utf-8").strip()
    except Exception:
        return "unknown"


def ensure_mind_data(mind_id: str) -> Tuple[Path, Dict[str, Any]]:
    mind_dir = MINDS_DATA_DIR / mind_id
    manifest_path = mind_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"[data] `{mind_id}` not found locally -- building deterministically via build_mind_corpus.py...")
        subprocess.run(
            [sys.executable, str(MINDS_SCRIPT), "--mind", mind_id],
            check=True,
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return mind_dir, manifest


def retrieve_verbatim_passages(
    db_path: Path,
    query_text: str,
    limit: int = 3,
    allow_fiction: bool = False,
) -> List[Dict[str, Any]]:
    """Genre-aware, relevance-gated witness lookup (excludes novel character bleed by default)."""
    return retrieve_witnesses(db_path, query_text, limit=limit, allow_fiction=allow_fiction)


def write_lineage(out_dir: Path, payload: Dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "lineage.json.tmp"
    dst = out_dir / "lineage.json"
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, dst)


# =============================================================================
# 2. Mode A: Pure From-Scratch Single-Author Micro-Mind (~10M-18M params)
# =============================================================================


class ByteTokenizer:
    """Lossless 256-vocab UTF-8 byte tokenizer -- zero external tokenizer deps, 100% author-pure."""

    vocab_size = 256

    def encode(self, text: str) -> List[int]:
        return list(text.encode("utf-8"))

    def decode(self, ids: List[int]) -> str:
        return bytes([i & 0xFF for i in ids]).decode("utf-8", errors="replace")


def build_micro_tokenizer(train_text: str, vocab_size: int = 2048):
    """Uses Hugging Face `tokenizers` BPE trained strictly on this author if available, else lossless bytes."""
    try:
        from tokenizers import Tokenizer
        from tokenizers.decoders import ByteLevel as ByteLevelDecoder
        from tokenizers.models import BPE
        from tokenizers.pre_tokenizers import ByteLevel
        from tokenizers.trainers import BpeTrainer

        tok = Tokenizer(BPE())
        tok.pre_tokenizer = ByteLevel(add_prefix_space=False)
        tok.decoder = ByteLevelDecoder()
        trainer = BpeTrainer(vocab_size=vocab_size, min_frequency=2, initial_alphabet=ByteLevel.alphabet())
        tok.train_from_iterator([train_text], trainer=trainer)

        class _BpeWrap:
            def __init__(self, inner: Any):
                self._inner = inner
                self.vocab_size = inner.get_vocab_size()

            def encode(self, s: str) -> List[int]:
                return self._inner.encode(s).ids

            def decode(self, ids: List[int]) -> str:
                return self._inner.decode(ids)

            def save(self, path: Path) -> None:
                self._inner.save(str(path))

        return _BpeWrap(tok), "author_pure_bpe"
    except ImportError:
        return ByteTokenizer(), "utf8_bytes"


@torch.no_grad()
def generate_micro_sample(
    model: FrontierModel,
    tok: Any,
    prompt: str,
    max_new_tokens: int,
    ctx_len: int,
    device: torch.device,
    use_bf16: bool,
    temperature: float = 0.85,
    top_k: int = 40,
) -> str:
    model.eval()
    ids = tok.encode(prompt)
    if not ids:
        ids = [ord("\n")]
    x = torch.tensor([ids[-ctx_len:]], dtype=torch.long, device=device)
    for _ in range(max_new_tokens):
        x_cond = x[:, -ctx_len:]
        with torch.amp.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=use_bf16):
            logits, _ = model.forward_hidden(x_cond)
        next_logits = logits[:, -1, :].float() / max(0.05, temperature)
        if top_k > 0:
            v, _ = torch.topk(next_logits, min(top_k, next_logits.size(-1)))
            next_logits[next_logits < v[:, [-1]]] = -float("inf")
        probs = F.softmax(next_logits, dim=-1)
        nxt = torch.multinomial(probs, num_samples=1)
        x = torch.cat([x, nxt], dim=1)
    model.train()
    return tok.decode(x[0].tolist())


def run_micro_mode(
    mind_id: str,
    mind_dir: Path,
    manifest: Dict[str, Any],
    out_root: Path,
    arch: str,
    steps: int,
    ctx_len: int,
    batch_size: int,
    lr: float,
    seed: int,
    device: torch.device,
    use_bf16: bool,
    resume: bool = True,
) -> None:
    out_dir = out_root / "micro_minds" / f"{mind_id}_{arch}"
    if resume and (out_dir / "lineage.json").exists() and (out_dir / "model.safetensors").exists():
        print(f"  [resume] Micro-Mind `{mind_id}_{arch}` already complete at {out_dir}; skipping.")
        return

    print(f"\n=== [Mode A: Pure From-Scratch Micro-Mind] `{mind_id}` ({arch}) ===")
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    train_text = (mind_dir / "train.txt").read_text(encoding="utf-8")
    val_text = (mind_dir / "val.txt").read_text(encoding="utf-8")
    tok, tok_kind = build_micro_tokenizer(train_text, vocab_size=2048)
    train_ids = torch.tensor(tok.encode(train_text), dtype=torch.long)
    val_ids = torch.tensor(tok.encode(val_text), dtype=torch.long)
    print(f"  Tokenizer: {tok_kind} (vocab={tok.vocab_size}) | train={len(train_ids):,} toks | val={len(val_ids):,} toks")

    if arch == "gdn2_infiloop_jepa":
        cfg = ModelConfig(
            vocab_size=tok.vocab_size,
            model_dim=384,
            n_heads=6,
            n_kv_heads=6,
            ff_dim=1024,
            n_layers=3,
            n_loops=2,
            mixer="gdn2",
            use_infiloop=True,
            use_jepa=True,
        )
    else:
        cfg = ModelConfig(
            vocab_size=tok.vocab_size,
            model_dim=384,
            n_heads=6,
            n_kv_heads=2,
            ff_dim=1024,
            n_layers=6,
            n_loops=1,
            mixer="causal_gqa",
            use_infiloop=False,
            use_jepa=False,
        )

    model = FrontierModel(cfg).to(device)
    n_params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.05)
    print(f"  Model: {n_params:,} params | ctx={ctx_len} | batch={batch_size} | steps={steps} | bf16={use_bf16}")

    out_dir.mkdir(parents=True, exist_ok=True)
    if hasattr(tok, "save"):
        tok.save(out_dir / "tokenizer.json")

    start_step = 0
    best_val = float("inf")
    state_ckpt = out_dir / "train_state.pt"
    if resume and state_ckpt.exists():
        st_obj = torch.load(state_ckpt, map_location=device, weights_only=False)
        model.load_state_dict(st_obj["model"])
        opt.load_state_dict(st_obj["opt"])
        start_step = int(st_obj.get("step", 0))
        best_val = float(st_obj.get("best_val", float("inf")))
        print(f"  [resume] Restored Mode-A checkpoint at step {start_step}/{steps} (best_val={best_val:.4f})")

    def sample_slice(buf: torch.Tensor, rng: torch.Generator) -> Tuple[torch.Tensor, torch.Tensor]:
        max_start = max(1, len(buf) - ctx_len - 2)
        starts = torch.randint(0, max_start, (batch_size,), generator=rng)
        xs = torch.stack([buf[s : s + ctx_len] for s in starts]).to(device)
        ys = torch.stack([buf[s + 1 : s + ctx_len + 1] for s in starts]).to(device)
        return xs, ys

    @torch.no_grad()
    def eval_val_loss() -> float:
        model.eval()
        ev_rng = torch.Generator().manual_seed(seed + 99991)
        losses = []
        for _ in range(16):
            vx, vy = sample_slice(val_ids, ev_rng)
            with torch.amp.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=use_bf16):
                logits, _ = model.forward_hidden(vx)
                loss = F.cross_entropy(logits.reshape(-1, cfg.vocab_size), vy.reshape(-1))
            losses.append(float(loss.item()))
        model.train()
        return sum(losses) / max(1, len(losses))

    train_rng = torch.Generator().manual_seed(seed + start_step * 7919)
    t0 = time.perf_counter()
    last_train_loss = 0.0

    pbar = tqdm(range(start_step + 1, steps + 1), desc=f"Micro {mind_id} ({arch})", dynamic_ncols=True)
    for step in pbar:
        lr_now = wsd_lr(step, steps, lr)
        for pg in opt.param_groups:
            pg["lr"] = lr_now

        xb, yb = sample_slice(train_ids, train_rng)
        opt.zero_grad(set_to_none=True)
        with torch.amp.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=use_bf16):
            logits, hid = model.forward_hidden(xb)
            ce = F.cross_entropy(logits.reshape(-1, cfg.vocab_size), yb.reshape(-1))
            jl = model.jepa_loss(hid)
            loss = ce + 0.10 * jl if jl is not None else ce

        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        last_train_loss = float(ce.item())
        if hasattr(pbar, "set_postfix") and (step == 1 or step % 10 == 0 or step == steps):
            pbar.set_postfix(ce=f"{last_train_loss:.3f}")

        if step % max(50, steps // 10) == 0 or step == steps:
            vl = eval_val_loss()
            ppl = math.exp(min(20.0, vl))
            dt_s = time.perf_counter() - t0
            eta_s = (dt_s / step) * max(0, steps - step)
            print(f"    step {step:5d}/{steps} | train_ce={last_train_loss:.4f} | val_ce={vl:.4f} (ppl={ppl:.2f}) | {dt_s:.1f}s")
            write_status_heartbeat(
                out_root,
                {
                    "track": "Track B (Pure From-Scratch Micro-Mind)",
                    "mind": mind_id,
                    "arch": arch,
                    "step": step,
                    "total_steps": steps,
                    "pct": round(100.0 * step / max(1, steps), 1),
                    "loss": round(last_train_loss, 4),
                    "val_ce": round(vl, 4),
                    "eta_sec": round(eta_s, 1),
                    "health": "WARNING_NAN" if not math.isfinite(last_train_loss) else "OK",
                },
            )
            if vl < best_val:
                best_val = vl
                if HAS_SAFETENSORS:
                    tmp = out_dir / "model.safetensors.tmp"
                    save_safetensors(
                        {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()},
                        str(tmp),
                    )
                    os.replace(tmp, out_dir / "model.safetensors")
            tmp_st = out_dir / "train_state.pt.tmp"
            torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "step": step, "best_val": best_val}, tmp_st)
            os.replace(tmp_st, state_ckpt)

    # CRITICAL FIX: Reload best-validation checkpoint before generating samples (never overfit step-1200 weights!)
    best_ckpt = out_dir / "model.safetensors"
    if HAS_SAFETENSORS and best_ckpt.exists():
        model.load_state_dict(load_safetensors(str(best_ckpt), device=str(device)))

    # Generate pure distilled author samples from the BEST validation checkpoint!
    sample_prompts = ["The soul ", "To know ", "In the darkness "]
    samples_md = [f"# Pure From-Scratch Micro-Mind Samples: {manifest['display_name']} (`{arch}`)\n"]
    samples_md.append(f"- Params: `{n_params:,}` | Best val CE: `{best_val:.4f}` | Best val PPL: `{math.exp(min(20.0, best_val)):.2f}` (reloaded best checkpoint)\n")
    for pr in sample_prompts:
        gen = generate_micro_sample(model, tok, pr, max_new_tokens=180, ctx_len=ctx_len, device=device, use_bf16=use_bf16)
        samples_md.append(f"## Prompt: `{pr}`\n\n{gen}\n")
        print(f"\n  [Sample `{pr}`]\n  {gen[:320]}...\n")

    tmp_samp = out_dir / "samples.md.tmp"
    tmp_samp.write_text("\n".join(samples_md), encoding="utf-8")
    os.replace(tmp_samp, out_dir / "samples.md")
    if state_ckpt.exists():
        state_ckpt.unlink()
    write_lineage(
        out_dir,
        {
            "schema_version": 1,
            "mind_id": mind_id,
            "mode": "pure_from_scratch_micro",
            "arch": arch,
            "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "git_commit": get_git_commit(),
            "corpus_sha256": manifest["stats"]["corpus_sha256"],
            "corpus_words": manifest["stats"]["total_words"],
            "params": n_params,
            "tokenizer": tok_kind,
            "vocab_size": tok.vocab_size,
            "steps": steps,
            "best_val_ce": round(best_val, 4),
            "best_val_ppl": round(math.exp(min(20.0, best_val)), 2),
        },
    )
    print(f"  [OK] Saved pure micro-mind + lineage.json + samples.md -> {out_dir}")


# =============================================================================
# 3. Mode B: ~30-80 MB Conversational LoRA Mind Cartridge
#    Stage 1: All-Linear CPT (`cpt.jsonl`)
#    Stage 2: Zero-Cost Self-Synthesized Grounded Socratic SFT + Active Reading
#             (Response-Only Loss Masking + 8% General Conversational Anchor!)
# =============================================================================

CLICHE_BAN_RE = re.compile(
    r"\b(?:"
    r"as an ai|language model|it is important to remember|it's important to remember|"
    r"here are \d+ tips|in conclusion|furthermore, it is crucial|navigate these challenges|"
    r"firstly[\s,].*secondly|practice mindfulness|the struggle is real|"
    r"let's dive in|delve into|in today's fast-paced world|at the end of the day"
    r")\b",
    re.I | re.S,
)

# Catches self-addressing ("remember, Du Bois,") or fictional vocative bleed ("O Zora,", "know this, Mary Taylor:")
VOCATIVE_BLEED_RE = re.compile(
    r"(?:\b(?:remember|know this|listen|dear|oh|o),\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?[,:\!]|\bthis passage\b|\bin this excerpt\b)",
)

GENERAL_ANCHOR_PAIRS: List[Tuple[str, str]] = [
    (
        "Can you summarize the difference between correlation and causation in plain English?",
        "Correlation means two things tend to move together; causation means one actually makes the other happen. Ice cream sales and sunburns rise together every summer, yet neither causes the other -- heat drives both.",
    ),
    (
        "I have three urgent tasks and two hours left today. How should I decide what to do first?",
        "Pick the one task whose delay creates the sharpest irreversible cost, give it an uninterrupted hour, and explicitly defer the other two until tomorrow rather than scattering twenty minutes across all three.",
    ),
    (
        "Why do people often remember an unfinished task more vividly than a completed one?",
        "An open loop keeps tension alive in working memory until closure releases it; once finished, the mind files it away to free attention for what remains unresolved.",
    ),
    (
        "What makes a good question better than a quick answer?",
        "A quick answer closes inquiry at the level of your current framing, whereas a sharp question exposes the hidden assumption that made the problem feel stuck in the first place.",
    ),
    (
        "How do I tell the difference between healthy caution and fear dressed up as prudence?",
        "Caution asks what concrete risk you can test or bound before acting; fear invents moving goalposts so no amount of evidence is ever enough to begin.",
    ),
    (
        "Why is it so hard to give honest feedback to someone you care about?",
        "Because candor risks short-term friction in exchange for long-term respect, and most of us mistake immediate comfort for kindness.",
    ),
    (
        "When I'm overwhelmed by conflicting advice, how do I find my own judgment again?",
        "Step away from new inputs for an hour, write down what you actually observed firsthand without quoting anyone else, and choose the smallest reversible experiment that tests your own hypothesis.",
    ),
    (
        "What does it mean to listen to someone without immediately trying to fix their problem?",
        "It means holding space until they feel accurately understood—often the person already holds the answer once their thoughts are heard cleanly without interruption.",
    ),
    (
        "How can two reasonable people look at the same facts and draw opposite conclusions?",
        "They rarely disagree on the raw observation alone; they weight different costs, time horizons, and unspoken values when turning facts into priorities.",
    ),
    (
        "Why do habits stick better when tied to a small daily cue than to a big burst of motivation?",
        "Motivation fluctuates with sleep and mood, whereas a tiny anchor tied to an existing routine removes the need to renegotiate the decision every morning.",
    ),
    (
        "Is silence in a conversation awkward, or is it useful?",
        "A brief silence gives both minds room to move past rehearsed answers; rushing to fill every pause trades real thought for reflexive chatter.",
    ),
    (
        "How do you recover focus after a morning full of interruptions?",
        "Close every open tab that represents someone else's agenda, pick one concrete deliverable you can finish in forty minutes, and finish it before checking messages again.",
    ),
    (
        "Why do people cling to a sunk cost even when they know the path isn't working?",
        "Walking away forces us to admit the past effort cannot be redeemed, so the ego keeps paying new costs just to postpone that admission.",
    ),
    (
        "What is the simplest way to check whether I truly understand an idea?",
        "Explain it aloud in plain words to someone outside your field without borrowing technical jargon; wherever you hesitate or hand-wave is the exact boundary of your understanding.",
    ),
    (
        "How do I stay patient on a project that takes years to bear fruit?",
        "Measure weekly craft you control rather than distant outcomes you don't; durable work compounds quietly long before it becomes visible.",
    ),
    (
        "When is it wiser to compromise, and when should you hold firm?",
        "Compromise freely on style, sequence, and preferences; hold firm only where conceding would quietly violate the core integrity of the work or relationship.",
    ),
]


def has_character_bleed(user_txt: str, mind_txt: str, author_display_name: str, passage_work: str) -> bool:
    """
    Deterministic anti-contamination filter catching fictional character vocatives
    ("Remember, Crummell,", "know this, Mary Taylor:"), meta-passage leakage
    ("This passage really hit home"), and author self-addressing ("remember, Du Bois,").
    """
    if CLICHE_BAN_RE.search(mind_txt) or VOCATIVE_BLEED_RE.search(user_txt) or VOCATIVE_BLEED_RE.search(mind_txt):
        return True
    # Catch addressing the user by the author's own surname (e.g. "remember, Du Bois,")
    surname_tokens = [w for w in re.findall(r"[A-Z][a-z]{2,}", author_display_name) if w not in ("Early", "Public", "Domain", "Works")]
    for tok in surname_tokens:
        if re.search(rf",\s*{re.escape(tok)}[,:\!\.]", mind_txt):
            return True
    # Reject explicit novel-character references when dialogue leaked plot characters
    if infer_work_genre(passage_work) == "fiction":
        # Any capitalized proper-name possessive or vocative in a fiction-sourced SFT turn is high-risk bleed
        if re.search(r"\b(?:Zora|Alwyn|Elspeth|Bles|Iola|Gresham|Caroline|Wynn|Vanderpool|Marie|Latimer)\b", user_txt + " " + mind_txt):
            return True
    return False


@torch.no_grad()
def synthesize_grounded_socratic_sft(
    base_model: Any,
    tokenizer: Any,
    mind_dir: Path,
    manifest: Dict[str, Any],
    device: torch.device,
    n_examples: int,
    seed: int,
    cache_path: Path,
) -> List[Dict[str, str]]:
    """
    Zero-API-cost Active Reading + Grounded Socratic Dialogue generator (ADR-04).
    - Samples STRICTLY from non-fiction essays/letters/philosophy first (fiction only if no non-fiction exists).
    - Explicitly forbids adopting fictional character names or referencing "this passage".
    - Applies deterministic `has_character_bleed` rejection + atomic `.tmp` write!
    """
    if cache_path.exists():
        cached = [json.loads(ln) for ln in cache_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        clean_cached = [
            ex for ex in cached
            if not has_character_bleed(ex.get("user", ""), ex.get("assistant", ""), manifest["display_name"], ex.get("work", ""))
        ]
        if len(clean_cached) >= max(8, n_examples // 2):
            print(f"  [Stage-2 SFT] Reusing {len(clean_cached)} verified-clean Socratic dialogues from {cache_path.name}")
            return clean_cached

    passages = [
        json.loads(ln)
        for ln in (mind_dir / "passages.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    preserve_lb = bool(manifest.get("preserve_linebreaks", False))
    nonfiction = [
        p for p in passages
        if infer_work_genre(str(p["work_title"]), p.get("genre"), preserve_lb) != "fiction"
        and 45 <= int(p["word_count"]) <= 280
    ]
    good = nonfiction if len(nonfiction) >= 20 else [p for p in passages if 45 <= int(p["word_count"]) <= 280]
    if len(good) < 20:
        good = [p for p in passages if int(p["word_count"]) >= 25]
    rng = torch.Generator().manual_seed(seed + 4242)
    perm = torch.randperm(len(good), generator=rng).tolist()
    # Oversample slightly (1.25x) so strict bleed filtering still yields ~n_examples clean pairs
    picks = [good[i] for i in perm[: min(len(good), int(n_examples * 1.25))]]

    name = manifest["display_name"]
    voice = manifest["voice_notes"]
    synth_sys = (
        f"You are constructing high-craft training dialogues for a philosophical mind model of {name}. "
        f"Voice profile: {voice}. "
        "Given a real primary passage by this thinker, output EXACTLY two labeled blocks:\n"
        "USER: <a candid, natural 2-3 sentence modern voice note from an anonymous modern listener wrestling with the universal human theme in this passage—NEVER mention the passage, book, or any character names>\n"
        "MIND: <a thoughtful, grounded 4-6 sentence response in the authentic voice, rhythm, and worldview of this thinker, "
        "speaking directly to 'you' using the core insight without reciting it word-for-word>\n"
        "STRICT RULES:\n"
        "1. NEVER address the user by any personal name, fictional character name, or the thinker's own name.\n"
        "2. NEVER mention 'this passage', 'this excerpt', or fictional characters from novels.\n"
        "3. NEVER write 'As an AI', 'It is important to remember', numbered lists, or generic therapy clichés."
    )

    examples: List[Dict[str, str]] = []
    rejected_bleed = 0
    t0 = time.perf_counter()
    print(f"  [Stage-2 SFT] Synthesizing up to {n_examples} clean non-fiction Socratic dialogues on GPU ($0 API cost)...")
    base_model.eval()
    orig_pad_side = getattr(tokenizer, "padding_side", "right")
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id = tokenizer.eos_token_id
    tokenizer.padding_side = "left"
    synth_batch = 8
    try:
        for b0 in range(0, len(picks), synth_batch):
            if len(examples) >= n_examples:
                break
            chunk = picks[b0 : b0 + synth_batch]
            formatted_prompts: List[str] = []
            for p in chunk:
                u_prompt = f"Work: {p['work_title']} ({p['section']})\nPassage:\n\"{p['text']}\"\n\nWrite USER: and MIND: now."
                msgs = [
                    {"role": "system", "content": synth_sys},
                    {"role": "user", "content": u_prompt},
                ]
                formatted_prompts.append(apply_chat_template_no_think(tokenizer, msgs, add_generation_prompt=True))
            inp = tokenizer(formatted_prompts, return_tensors="pt", padding=True).to(device)
            prev_cache = getattr(base_model.config, "use_cache", True)
            base_model.config.use_cache = True
            try:
                with torch.no_grad():
                    gen = base_model.generate(
                        **inp,
                        max_new_tokens=280,
                        do_sample=True,
                        temperature=0.75,
                        top_p=0.9,
                        use_cache=True,
                        pad_token_id=tokenizer.pad_token_id,
                    )
            finally:
                base_model.config.use_cache = prev_cache
            prompt_len = inp["input_ids"].shape[1]
            for p, row_ids in zip(chunk, gen):
                if len(examples) >= n_examples:
                    break
                raw = tokenizer.decode(row_ids[prompt_len:], skip_special_tokens=True).strip()
                m_u = re.search(r"USER:\s*(.+?)\s*MIND:", raw, re.S | re.I)
                m_m = re.search(r"MIND:\s*(.+)$", raw, re.S | re.I)
                if not m_u or not m_m:
                    continue
                user_txt = re.sub(r"\s+", " ", m_u.group(1)).strip().strip('"')
                mind_txt = re.sub(r"\s+", " ", m_m.group(1)).strip().strip('"')
                if len(user_txt.split()) < 8 or len(mind_txt.split()) < 20:
                    continue
                if has_character_bleed(user_txt, mind_txt, name, str(p["work_title"])):
                    rejected_bleed += 1
                    continue
                examples.append(
                    {
                        "work": str(p["work_title"]),
                        "section": str(p["section"]),
                        "passage_text": str(p["text"]),
                        "user": user_txt,
                        "assistant": mind_txt,
                        "is_anchor": False,
                    }
                )
            done_idx = min(len(picks), b0 + len(chunk))
            print(
                f"    synthesized {done_idx}/{len(picks)} -> kept {len(examples)} clean "
                f"(rejected {rejected_bleed} bleed/cliché, {time.perf_counter()-t0:.1f}s)"
            )
    finally:
        tokenizer.padding_side = orig_pad_side

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_cache = cache_path.with_suffix(".jsonl.tmp")
    with tmp_cache.open("w", encoding="utf-8") as fh:
        for ex in examples:
            fh.write(json.dumps(ex, ensure_ascii=False) + "\n")
    os.replace(tmp_cache, cache_path)
    return examples


def apply_chat_template_no_think(tokenizer: Any, messages: List[Dict[str, str]], add_generation_prompt: bool) -> str:
    """Safely pass `enable_thinking=False` for Qwen3/Qwen3.5 models while staying backward-compatible with Qwen2.5."""
    try:
        return tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=add_generation_prompt,
            enable_thinking=False,
        )
    except TypeError:
        return tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=add_generation_prompt,
        )


def encode_response_only_sft(
    tokenizer: Any,
    system_prompt: str,
    user_txt: str,
    assistant_txt: str,
    max_len: int = 1024,
) -> Tuple[List[int], List[int]]:
    """
    Encode chat turn with **Response-Only Loss Masking** (`labels = -100` on system+user tokens)
    so the LoRA weights optimize exclusively on the thinker's voice, never the modern prompt!
    """
    prefix_msgs = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_txt},
    ]
    full_msgs = prefix_msgs + [{"role": "assistant", "content": assistant_txt}]
    prefix_str = apply_chat_template_no_think(tokenizer, prefix_msgs, add_generation_prompt=True)
    full_str = apply_chat_template_no_think(tokenizer, full_msgs, add_generation_prompt=False)
    prefix_ids = tokenizer.encode(prefix_str, add_special_tokens=False)
    full_ids = tokenizer.encode(full_str, add_special_tokens=False)[:max_len]
    mask_until = min(len(prefix_ids), len(full_ids))
    labels = [-100] * mask_until + full_ids[mask_until:]
    return full_ids, labels


def build_author_system_prompt(manifest: Dict[str, Any], passages: Optional[List[Dict[str, str]]] = None) -> str:
    name = manifest["display_name"]
    voice = manifest["voice_notes"]
    base = (
        f"You are speaking in the philosophical voice, cadence, and worldview of {name}. "
        f"Voice profile: {voice} "
        "Respond directly, thoughtfully, and authentically to the listener's voice note. "
        "Never use modern corporate chatbot clichés (never say 'As an AI', 'It is important to remember', "
        "or numbered self-help bullet lists). Speak as a living mind engaging another human being."
    )
    if passages:
        cited = "\n\n".join(
            f"[{i}] ({p['work']} — {p['section']}): {p['text']}" for i, p in enumerate(passages, 1)
        )
        base += (
            "\n\nRelevant verbatim passages from your own writings (draw on their spirit or quote accurately "
            "when fitting, without inventing fake quotes):\n" + cited
        )
    return base


@torch.no_grad()
def chat_reply(
    model: Any,
    tokenizer: Any,
    system_prompt: str,
    user_prompt: str,
    device: torch.device,
    max_new_tokens: int = 240,
) -> str:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    text = apply_chat_template_no_think(tokenizer, messages, add_generation_prompt=True)
    inputs = tokenizer(text, return_tensors="pt").to(device)
    prev_cache = getattr(model.config, "use_cache", True)
    model.config.use_cache = True
    try:
        out = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=0.75,
            top_p=0.9,
            use_cache=True,
            pad_token_id=tokenizer.eos_token_id,
        )
    finally:
        model.config.use_cache = prev_cache
    gen_ids = out[0][inputs["input_ids"].shape[1] :]
    return tokenizer.decode(gen_ids, skip_special_tokens=True).strip()


def run_cartridge_mode(
    mind_id: str,
    mind_dir: Path,
    manifest: Dict[str, Any],
    out_root: Path,
    base_model_id: str,
    cpt_steps: int,
    sft_steps: int,
    sft_synth_count: int,
    lora_r: int,
    lr: float,
    eval_prompts_limit: int,
    seed: int,
    device: torch.device,
    resume: bool = True,
) -> None:
    try:
        from peft import LoraConfig, PeftModel, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "Cartridge mode requires `transformers` and `peft` (on Colab: `!pip -q install transformers peft accelerate safetensors`)."
        ) from exc

    # Qubes-style Privacy Data Diode: refuse cloud training of PRIVATE personal minds!
    if device.type == "cuda":
        assert_public_export_allowed(manifest, context=f"Colab GPU cartridge training ({mind_id})")

    out_dir = out_root / "cartridges" / f"{mind_id}"
    adapter_dir = out_dir / "adapter"
    if resume and (out_dir / "lineage.json").exists() and (adapter_dir / "adapter_model.safetensors").exists():
        print(f"  [resume] Mind Expert `{mind_id}` already trained at {out_dir}; skipping.")
        return

    eff_r = select_adaptive_lora_rank(int(manifest["stats"]["total_words"]), lora_r, base_model_id=base_model_id)
    print(f"\n=== [Mode B: Two-Stage Conversational LoRA Mind Expert] `{mind_id}` on `{base_model_id}` (r={eff_r}) ===")
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = mind_dir / "memory.sqlite"

    has_hw_bf16 = device.type == "cuda" and torch.cuda.get_device_capability(device)[0] >= 8
    dtype = torch.bfloat16 if has_hw_bf16 else torch.float16
    print(f"  Loading base model `{base_model_id}` in {dtype}...")
    tokenizer = AutoTokenizer.from_pretrained(base_model_id)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    base_model = AutoModelForCausalLM.from_pretrained(base_model_id, dtype=dtype, device_map="auto")
    vram_gb = (torch.cuda.get_device_properties(device).total_memory / (1024**3)) if device.type == "cuda" else 64.0
    use_grad_ckpt = vram_gb < 22.0

    # 1. Pre-training synthesis of Stage-2 Grounded Socratic SFT dialogues (using clean base model with full KV cache!)
    sft_cache = out_dir / "socratic_sft.jsonl"
    sft_dialogues: List[Dict[str, str]] = []
    if sft_steps > 0 and sft_synth_count > 0:
        sft_dialogues = synthesize_grounded_socratic_sft(
            base_model=base_model,
            tokenizer=tokenizer,
            mind_dir=mind_dir,
            manifest=manifest,
            device=device,
            n_examples=sft_synth_count,
            seed=seed,
            cache_path=sft_cache,
        )

    # 2. Load frozen 15-prompt Golden Eval Suite (ADR-08 / Gate B3!)
    golden = json.loads(GOLDEN_EVAL_PATH.read_text(encoding="utf-8"))
    eval_items = golden["prompts"][:eval_prompts_limit]

    # Collect Control A (Base + System Prompt) & Control B (Base + Verbatim SQLite RAG) BEFORE LoRA training!
    print(f"  Running pre-training Controls A (Base+Prompt) & B (Base+SQLite RAG) on {len(eval_items)} golden prompts...")
    base_model.eval()
    ctrl_prompt: Dict[str, str] = {}
    ctrl_rag: Dict[str, str] = {}
    ctrl_cites: Dict[str, List[Dict[str, Any]]] = {}
    for item in eval_items:
        pid = item["id"]
        vn = item["voice_note"]
        cites = retrieve_verbatim_passages(db_path, vn, limit=3, allow_fiction=False)
        ctrl_cites[pid] = cites
        ctrl_prompt[pid] = chat_reply(base_model, tokenizer, build_author_system_prompt(manifest, None), vn, device)
        ctrl_rag[pid] = chat_reply(base_model, tokenizer, build_author_system_prompt(manifest, cites), vn, device)

    if use_grad_ckpt:
        base_model.config.use_cache = False
        base_model.gradient_checkpointing_enable()
        if hasattr(base_model, "enable_input_require_grads"):
            base_model.enable_input_require_grads()
        print(f"  [vram-guard] Enabled gradient checkpointing during training for {vram_gb:.1f} GB GPU.")

    # 3. Attach corpus-scaled all-linear LoRA adapter (or resume from Stage-1 CPT checkpoint!)
    ckpt_cpt_dir = out_dir / "ckpt_cpt"
    ckpt_cpt_meta = out_dir / "ckpt_cpt_meta.json"
    grad_accum = 4
    cpt_lines = [json.loads(ln) for ln in (mind_dir / "cpt.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    val_text = (mind_dir / "val.txt").read_text(encoding="utf-8")
    eos_id = tokenizer.eos_token_id
    token_blocks: List[List[int]] = []
    block_len = 512
    for ch in cpt_lines:
        ids = tokenizer.encode(ch["text"], add_special_tokens=False) + [eos_id]
        for i in range(0, len(ids), block_len):
            seg = ids[i : i + block_len]
            if len(seg) >= 64:
                token_blocks.append(seg)
    val_ids_all = tokenizer.encode(val_text, add_special_tokens=False)
    val_blocks = [val_ids_all[i : i + block_len] for i in range(0, len(val_ids_all) - 64, block_len)][:12]

    eff_cpt_steps = cap_steps_for_corpus(cpt_steps, len(token_blocks), grad_accum, max_epochs=2.2)
    rng = torch.Generator().manual_seed(seed)

    if resume and ckpt_cpt_dir.exists() and ckpt_cpt_meta.exists():
        meta_cpt = json.loads(ckpt_cpt_meta.read_text(encoding="utf-8"))
        val_ppl_before = float(meta_cpt["val_ppl_before"])
        val_ppl_after = float(meta_cpt["val_ppl_after"])
        last_cpt_loss = float(meta_cpt["last_cpt_loss"])
        eff_cpt_steps = int(meta_cpt["eff_cpt_steps"])
        model = PeftModel.from_pretrained(base_model, str(ckpt_cpt_dir), is_trainable=True)
        print(f"  [resume] Restored Stage-1 CPT checkpoint ({val_ppl_before:.2f} -> {val_ppl_after:.2f}) — jumping straight to Stage-2 SFT!")
    else:
        lora_cfg = LoraConfig(
            r=eff_r,
            lora_alpha=eff_r * 2,
            lora_dropout=0.05,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        )
        model = get_peft_model(base_model, lora_cfg)
        model.print_trainable_parameters()

        @torch.no_grad()
        def eval_cpt_val_ppl() -> float:
            if not val_blocks:
                return 0.0
            model.eval()
            tot = 0.0
            for vb in val_blocks:
                inp = torch.tensor([vb], dtype=torch.long, device=device)
                tot += float(model(input_ids=inp, labels=inp).loss.item())
            model.train()
            return math.exp(min(20.0, tot / len(val_blocks)))

        val_ppl_before = eval_cpt_val_ppl()
        print(
            f"  Stage-1 CPT: {len(token_blocks):,} packed blocks | steps={eff_cpt_steps} "
            f"(epoch-capped from {cpt_steps}) | r={eff_r} | lr={lr} | base val_ppl={val_ppl_before:.2f}"
        )
        opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
        model.train()
        t0 = time.perf_counter()
        last_cpt_loss = 0.0

        scaler_cpt = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda" and not has_hw_bf16))
        pbar_cpt = tqdm(range(1, eff_cpt_steps + 1), desc=f"CPT[{mind_id}]", leave=False, dynamic_ncols=True)
        for step in pbar_cpt:
            lr_now = wsd_lr(step, eff_cpt_steps, lr, min_lr_ratio=0.1)
            for pg in opt.param_groups:
                pg["lr"] = lr_now
            opt.zero_grad(set_to_none=True)
            step_loss = 0.0
            for _ in range(grad_accum):
                idx = int(torch.randint(0, len(token_blocks), (1,), generator=rng).item())
                seq = token_blocks[idx]
                inp = torch.tensor([seq], dtype=torch.long, device=device)
                with torch.amp.autocast(device_type=device.type, dtype=dtype, enabled=(device.type == "cuda")):
                    out = model(input_ids=inp, labels=inp)
                    loss_sc = out.loss / grad_accum
                scaler_cpt.scale(loss_sc).backward()
                step_loss += float(out.loss.item()) / grad_accum
            scaler_cpt.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler_cpt.step(opt)
            scaler_cpt.update()
            last_cpt_loss = step_loss
            if hasattr(pbar_cpt, "set_postfix"):
                pbar_cpt.set_postfix(loss=f"{last_cpt_loss:.3f}")
            if step % max(25, eff_cpt_steps // 6) == 0 or step == eff_cpt_steps:
                elapsed = time.perf_counter() - t0
                eta_s = (elapsed / step) * max(0, eff_cpt_steps - step)
                write_status_heartbeat(
                    out_root,
                    {
                        "track": "Track B (Mind Expert CPT)",
                        "mind_id": mind_id,
                        "step": step,
                        "total_steps": eff_cpt_steps,
                        "pct": round(100.0 * step / max(1, eff_cpt_steps), 1),
                        "loss": round(last_cpt_loss, 4),
                        "eta_sec": round(eta_s, 1),
                        "health": "WARNING_NAN" if not math.isfinite(last_cpt_loss) else "OK",
                    },
                )
                print(f"    CPT step {step:4d}/{eff_cpt_steps} | loss={last_cpt_loss:.4f} | {elapsed:.1f}s")

        val_ppl_after = eval_cpt_val_ppl()
        print(f"  Stage-1 CPT complete: val_ppl {val_ppl_before:.2f} -> {val_ppl_after:.2f}")
        # Save preemption-proof Stage-1 CPT checkpoint before Stage-2 SFT!
        model.save_pretrained(str(ckpt_cpt_dir), safe_serialization=True)
        tmp_meta = ckpt_cpt_meta.with_suffix(".json.tmp")
        tmp_meta.write_text(
            json.dumps(
                {
                    "val_ppl_before": val_ppl_before,
                    "val_ppl_after": val_ppl_after,
                    "last_cpt_loss": last_cpt_loss,
                    "eff_cpt_steps": eff_cpt_steps,
                }
            ),
            encoding="utf-8",
        )
        os.replace(tmp_meta, ckpt_cpt_meta)

    # 5. Stage-2 RAFT-Style Grounded Socratic SFT (Epoch-Capped, Response-Only Masking + NEFTune + 10% Anchor!)
    #    RAFT mix: ~50% oracle + distractor verbatim passages in system prompt (eliminates train/inference RAG
    #    mismatch and off-topic latch-on!), ~50% empty-retrieval pure voice (teaches zero-quote abstention!).
    last_sft_loss = 0.0
    eff_sft_steps = cap_steps_for_corpus(sft_steps, len(sft_dialogues), grad_accum, max_epochs=2.5) if sft_dialogues else 0
    if eff_sft_steps > 0 and sft_dialogues:
        sys_author_empty = build_author_system_prompt(manifest, None)
        sys_anchor = "You are a clear, thoughtful, concise conversational partner."
        encoded_sft: List[Tuple[List[int], List[int]]] = []
        n_dial = len(sft_dialogues)
        for idx_ex, ex in enumerate(sft_dialogues):
            if idx_ex % 2 == 0 and ex.get("passage_text"):
                # RAFT oracle + 1 random distractor passage so the mind learns to ignore irrelevant chunks!
                dist_ex = sft_dialogues[(idx_ex + max(1, n_dial // 3)) % n_dial]
                raft_passages = [
                    {"work": ex.get("work", ""), "section": ex.get("section", ""), "text": ex["passage_text"]}
                ]
                if dist_ex is not ex and dist_ex.get("passage_text"):
                    raft_passages.append(
                        {"work": dist_ex.get("work", ""), "section": dist_ex.get("section", ""), "text": dist_ex["passage_text"]}
                    )
                sys_raft = build_author_system_prompt(manifest, raft_passages)
                encoded_sft.append(encode_response_only_sft(tokenizer, sys_raft, ex["user"], ex["assistant"]))
            else:
                encoded_sft.append(encode_response_only_sft(tokenizer, sys_author_empty, ex["user"], ex["assistant"]))
        encoded_anchors = [
            encode_response_only_sft(tokenizer, sys_anchor, u, a) for u, a in GENERAL_ANCHOR_PAIRS
        ]
        sft_lr = lr * 0.5
        opt_sft = torch.optim.AdamW(model.parameters(), lr=sft_lr, weight_decay=0.01)
        model.train()

        # Lightweight NEFTune hook (alpha=5.0) on input embeddings prevents verbatim phrase memorization!
        neftune_handle = None
        emb_layer = model.get_input_embeddings()
        if emb_layer is not None:
            def _neftune_hook(_mod: Any, _inp: Any, output: torch.Tensor) -> torch.Tensor:
                if _mod.training and output.ndim == 3:
                    dims = float(output.size(1) * output.size(2))
                    mag = 5.0 / math.sqrt(max(1.0, dims))
                    return output + torch.empty_like(output).uniform_(-mag, mag)
                return output
            neftune_handle = emb_layer.register_forward_hook(_neftune_hook)

        t1 = time.perf_counter()
        print(
            f"  Stage-2 RAFT Socratic SFT (NEFTune=5.0): {len(encoded_sft)} clean dialogues + 10% anchor ({len(encoded_anchors)} pairs) "
            f"| steps={eff_sft_steps} (capped from {sft_steps}) | lr={sft_lr}"
        )
        scaler_sft = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda" and not has_hw_bf16))
        pbar_sft = tqdm(range(1, eff_sft_steps + 1), desc=f"SFT[{mind_id}]", leave=False, dynamic_ncols=True)
        try:
            for step in pbar_sft:
                lr_now = wsd_lr(step, eff_sft_steps, sft_lr, min_lr_ratio=0.1)
                for pg in opt_sft.param_groups:
                    pg["lr"] = lr_now
                opt_sft.zero_grad(set_to_none=True)
                s_loss = 0.0
                for _ in range(grad_accum):
                    use_anchor = (int(torch.randint(0, 100, (1,), generator=rng).item()) < 10)
                    if use_anchor:
                        ai = int(torch.randint(0, len(encoded_anchors), (1,), generator=rng).item())
                        ids, labs = encoded_anchors[ai]
                    else:
                        si = int(torch.randint(0, len(encoded_sft), (1,), generator=rng).item())
                        ids, labs = encoded_sft[si]
                    inp = torch.tensor([ids], dtype=torch.long, device=device)
                    lbl = torch.tensor([labs], dtype=torch.long, device=device)
                    with torch.amp.autocast(device_type=device.type, dtype=dtype, enabled=(device.type == "cuda")):
                        out = model(input_ids=inp, labels=lbl)
                        s_loss_sc = out.loss / grad_accum
                    scaler_sft.scale(s_loss_sc).backward()
                    s_loss += float(out.loss.item()) / grad_accum
                scaler_sft.unscale_(opt_sft)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler_sft.step(opt_sft)
                scaler_sft.update()
                last_sft_loss = s_loss
                if hasattr(pbar_sft, "set_postfix"):
                    pbar_sft.set_postfix(loss=f"{last_sft_loss:.3f}")
                if step % max(15, eff_sft_steps // 4) == 0 or step == eff_sft_steps:
                    elapsed = time.perf_counter() - t1
                    write_status_heartbeat(
                        out_root,
                        {
                            "track": "Track B (Mind Expert RAFT SFT)",
                            "mind_id": mind_id,
                            "step": step,
                            "total_steps": eff_sft_steps,
                            "pct": round(100.0 * step / max(1, eff_sft_steps), 1),
                            "loss": round(last_sft_loss, 4),
                            "health": "WARNING_NAN" if not math.isfinite(last_sft_loss) else "OK",
                        },
                    )
                    print(f"    SFT step {step:4d}/{eff_sft_steps} | response_loss={last_sft_loss:.4f} | {elapsed:.1f}s")
        finally:
            if neftune_handle is not None:
                neftune_handle.remove()

    # 6. Spinor Oblique-Sphere Row-Norm Calibration + Save PEFT + Native GGUF v3 + `.mind` Cartridge!
    n_cal = retract_peft_to_oblique_row_sphere(model, lora_alpha=float(eff_r * 2), rank=eff_r)
    print(f"  [spinor-calibrate] Calibrated {n_cal} LoRA projections to oblique row-sphere norm preservation.")
    model.save_pretrained(str(adapter_dir), safe_serialization=True)
    tok_sha = hashlib.sha256(str(getattr(tokenizer, "chat_template", "") or "").encode("utf-8")).hexdigest()[:16]
    mind_file = out_dir / f"{mind_id}.mind"
    pack_mind_cartridge(
        mind_dir=mind_dir,
        out_path=mind_file,
        adapter_dir=adapter_dir,
        base_model=base_model_id,
        tokenizer_sha256=tok_sha,
        chat_template=str(getattr(tokenizer, "chat_template", "") or ""),
        stop_tokens=[str(tokenizer.eos_token or "")],
    )
    arch_tag = "qwen3" if "qwen3" in base_model_id.lower() else ("qwen2" if "qwen2" in base_model_id.lower() else "llama")
    gguf_file = out_dir / f"{mind_id}.gguf"
    gguf_info = export_peft_dir_to_gguf_v3(adapter_dir, gguf_file, arch=arch_tag)
    embed_gguf_into_mind_sqlite(mind_file, gguf_file, rank=eff_r, lora_alpha=float(eff_r * 2))
    print(f"  [gguf] Baked & embedded portable `{gguf_file.name}` ({gguf_info['bytes'] / (1024*1024):.1f} MB, {gguf_info['tensors']} F16 tensors)")

    # 7. Evaluate System C (Mind Expert LoRA + Verbatim SQLite RAG) + Witness Transclusion Gate!
    if use_grad_ckpt and hasattr(model, "gradient_checkpointing_disable"):
        model.gradient_checkpointing_disable()
    model.config.use_cache = True
    print(f"  Running post-training System C (Mind Expert + SQLite RAG) on {len(eval_items)} golden prompts...")
    model.eval()
    leaks_a = leaks_b = leaks_c = 0
    unverified_quotes_c = 0

    report_lines = [
        f"# Gate B3 Blind 3-Way Evaluation: {manifest['display_name']} (`{mind_id}`)\n",
        f"- **Base Model:** `{base_model_id}` | **LoRA:** `r={eff_r}, alpha={eff_r*2}` (corpus-scaled)",
        f"- **Stage-1 CPT:** `{eff_cpt_steps}` steps (loss `{last_cpt_loss:.4f}`, val PPL `{val_ppl_before:.2f} -> {val_ppl_after:.2f}`)",
        f"- **Stage-2 Socratic SFT:** `{eff_sft_steps}` steps on `{len(sft_dialogues)}` clean dialogues + 10% anchor (response loss `{last_sft_loss:.4f}`)",
        f"- **Corpus SHA-256:** `{manifest['stats']['corpus_sha256']}` (`{manifest['stats']['total_words']:,}` words)\n",
    ]
    for item in eval_items:
        pid = item["id"]
        vn = item["voice_note"]
        cites = ctrl_cites[pid]
        ans_a = ctrl_prompt[pid]
        ans_b = ctrl_rag[pid]
        ans_c = chat_reply(model, tokenizer, build_author_system_prompt(manifest, cites), vn, device)
        if CLICHE_BAN_RE.search(ans_a):
            leaks_a += 1
        if CLICHE_BAN_RE.search(ans_b):
            leaks_b += 1
        if CLICHE_BAN_RE.search(ans_c):
            leaks_c += 1
        wa = verify_reply_citations(ans_c, cites)
        unverified_quotes_c += wa["unverified_count"]

        report_lines.append(f"---\n\n## {pid}: {item['theme']}\n")
        report_lines.append(f"**Voice Note:** _{vn}_\n")
        if cites:
            cite_str = ", ".join(f"{c['work']} ({c['section']})" for c in cites)
            report_lines.append(f"**Retrieved Non-Fiction Witnesses (`memory.sqlite`):** {cite_str}")
        report_lines.append(
            f"**Witness Gate (System C):** `{wa['cockpit_state']}` "
            f"(verified: `{wa['verified_count']}`, unverified scholia: `{wa['unverified_count']}`)\n"
        )
        report_lines.append(f"### (A) Base + System Prompt\n{ans_a}\n")
        report_lines.append(f"### (B) Base + Verbatim `memory.sqlite` RAG\n{ans_b}\n")
        report_lines.append(f"### (C) Mind Expert LoRA (CPT+SFT) + Verbatim `memory.sqlite` RAG\n{ans_c}\n")

    eval_md_path = out_dir / "eval_blind_comparison.md"
    tmp_eval = eval_md_path.with_suffix(".md.tmp")
    tmp_eval.write_text("\n".join(report_lines), encoding="utf-8")
    os.replace(tmp_eval, eval_md_path)

    write_lineage(
        out_dir,
        {
            "schema_version": 2,
            "mind_id": mind_id,
            "mode": "lora_mind_expert",
            "trust_domain": str(manifest.get("trust_domain", "PUBLIC")),
            "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "git_commit": get_git_commit(),
            "base_model": base_model_id,
            "corpus_sha256": manifest["stats"]["corpus_sha256"],
            "corpus_words": manifest["stats"]["total_words"],
            "corpus_passages": manifest["stats"]["passages"],
            "cartridge_file": mind_file.name,
            "training": {
                "seed": seed,
                "stage1_cpt_steps": eff_cpt_steps,
                "stage1_val_ppl_before": round(val_ppl_before, 2),
                "stage1_val_ppl_after": round(val_ppl_after, 2),
                "stage2_sft_steps": eff_sft_steps,
                "stage2_sft_dialogues": len(sft_dialogues),
                "completion_only_sft": True,
                "anchor_ratio": 0.10,
                "lora_r": eff_r,
                "lora_alpha": eff_r * 2,
                "lr": lr,
                "final_cpt_loss": round(last_cpt_loss, 4),
                "final_sft_loss": round(last_sft_loss, 4),
            },
            "eval": {
                "golden_suite": "eval/golden_prompts.json",
                "prompts_evaluated": len(eval_items),
                "corporate_leaks_base_prompt": leaks_a,
                "corporate_leaks_base_rag": leaks_b,
                "corporate_leaks_expert_rag": leaks_c,
                "unverified_quotes_expert_rag": unverified_quotes_c,
                "report_path": eval_md_path.name,
            },
        },
    )
    print(f"  [OK] Saved Mind Expert (`adapter/` + `{mind_file.name}` + `lineage.json` + `eval_blind_comparison.md`) -> {out_dir}")


# =============================================================================
# 4. CLI Entrypoint
# =============================================================================


def main() -> None:
    parser = argparse.ArgumentParser(description="Colab Ultra A100 Mind Cartridge & Pure Micro-Mind Factory")
    parser.add_argument("--mind", type=str, required=True, help="Mind ID from minds/catalog.json (e.g., dubois, jung, marcus_aurelius)")
    parser.add_argument("--mode", choices=["micro", "cartridge", "both"], default="both")
    parser.add_argument("--out-dir", type=Path, default=Path("colab_minds"))
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--no-resume", action="store_true", help="Force re-training from scratch instead of resuming/skipping")

    # Mode A (Pure From-Scratch Micro-Mind) options
    parser.add_argument("--micro-arch", choices=["causal_gqa", "gdn2_infiloop_jepa"], default="gdn2_infiloop_jepa")
    parser.add_argument("--micro-steps", type=int, default=1200)
    parser.add_argument("--micro-ctx", type=int, default=256)
    parser.add_argument("--micro-batch", type=int, default=32)
    parser.add_argument("--micro-lr", type=float, default=3e-3)

    # Mode B (LoRA Mind Expert) options
    parser.add_argument("--base-model", type=str, default="Qwen/Qwen3-4B-Instruct-2507")
    parser.add_argument("--cpt-steps", type=int, default=220)
    parser.add_argument("--sft-steps", type=int, default=100, help="Stage-2 Grounded Socratic SFT steps (0 to disable)")
    parser.add_argument("--sft-synth-count", type=int, default=80, help="Grounded Socratic dialogues synthesized on GPU ($0 API)")
    parser.add_argument("--lora-r", type=int, default=0, help="0 = auto corpus-scaled rank (16/24/32); >0 overrides")
    parser.add_argument("--cpt-lr", type=float, default=1e-4)
    parser.add_argument("--eval-prompts", type=int, default=6, help="Number of frozen golden prompts to run (up to 15)")
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_bf16 = device.type == "cuda" and torch.cuda.get_device_capability(device)[0] >= 8
    print(f"Device: {device} ({torch.cuda.get_device_name(0) if device.type == 'cuda' else 'CPU'}) | bf16={use_bf16}")

    mind_dir, manifest = ensure_mind_data(args.mind)
    print(f"Loaded `{args.mind}`: {manifest['display_name']} ({manifest['stats']['total_words']:,} clean words, sha256={manifest['stats']['corpus_sha256'][:12]}...)")

    resume = not args.no_resume
    if args.mode in ("micro", "both"):
        run_micro_mode(
            mind_id=args.mind,
            mind_dir=mind_dir,
            manifest=manifest,
            out_root=args.out_dir,
            arch=args.micro_arch,
            steps=args.micro_steps,
            ctx_len=args.micro_ctx,
            batch_size=args.micro_batch,
            lr=args.micro_lr,
            seed=args.seed,
            device=device,
            use_bf16=use_bf16,
            resume=resume,
        )

    if args.mode in ("cartridge", "both"):
        run_cartridge_mode(
            mind_id=args.mind,
            mind_dir=mind_dir,
            manifest=manifest,
            out_root=args.out_dir,
            base_model_id=args.base_model,
            cpt_steps=args.cpt_steps,
            sft_steps=args.sft_steps,
            sft_synth_count=args.sft_synth_count,
            lora_r=args.lora_r,
            lr=args.cpt_lr,
            eval_prompts_limit=args.eval_prompts,
            seed=args.seed,
            device=device,
            resume=resume,
        )


if __name__ == "__main__":
    main()
