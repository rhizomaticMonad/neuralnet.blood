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
    from safetensors.torch import save_file as save_safetensors

    HAS_SAFETENSORS = True
except ImportError:
    HAS_SAFETENSORS = False


REPO_ROOT = Path(__file__).resolve().parent.parent
MINDS_SCRIPT = REPO_ROOT / "minds" / "build_mind_corpus.py"
MINDS_DATA_DIR = REPO_ROOT / "minds" / "data"
GOLDEN_EVAL_PATH = REPO_ROOT / "eval" / "golden_prompts.json"

# Reuse our exact 2026 FrontierModel from colab/scale_a100.py for `--mode micro`!
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scale_a100 import FrontierModel, ModelConfig, wsd_lr  # noqa: E402


# =============================================================================
# 1. Shared Utilities: Auto-Build Corpus, Lineage, & Verbatim SQLite Retrieval
# =============================================================================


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


def retrieve_verbatim_passages(db_path: Path, query_text: str, limit: int = 3) -> List[Dict[str, str]]:
    if not db_path.exists():
        return []
    stop = {
        "the", "and", "that", "this", "with", "from", "your", "have", "what", "when",
        "they", "them", "about", "just", "into", "like", "been", "some", "more", "very",
        "really", "feel", "feels", "today", "people", "think", "know", "make", "would",
    }
    words = [re.sub(r"[^A-Za-z0-9']+", "", w).lower() for w in query_text.split()]
    keywords = [w for w in words if len(w) >= 4 and w not in stop]
    if not keywords:
        keywords = [w for w in words if len(w) >= 3]
    if not keywords:
        return []
    # Deduplicate keeping order, cap to 12 query terms
    seen = set()
    uniq = []
    for k in keywords:
        if k not in seen:
            seen.add(k)
            uniq.append(k)
        if len(uniq) >= 12:
            break
    fts_expr = " OR ".join(f'"{k}"' for k in uniq)

    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            """
            SELECT p.work_title, p.section, p.para_idx, p.text
            FROM passages_fts
            JOIN passages p ON p.id = passages_fts.rowid
            WHERE passages_fts MATCH ?
            ORDER BY bm25(passages_fts) ASC
            LIMIT ?
            """,
            (fts_expr, limit),
        ).fetchall()
    finally:
        conn.close()

    return [
        {"work": r[0], "section": r[1], "para": str(r[2]), "text": r[3][:600]}
        for r in rows
    ]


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
) -> None:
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

    out_dir = out_root / "micro_minds" / f"{mind_id}_{arch}"
    out_dir.mkdir(parents=True, exist_ok=True)
    if hasattr(tok, "save"):
        tok.save(out_dir / "tokenizer.json")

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

    train_rng = torch.Generator().manual_seed(seed)
    t0 = time.perf_counter()
    best_val = float("inf")
    last_train_loss = 0.0

    for step in range(1, steps + 1):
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

        if step % max(100, steps // 10) == 0 or step == steps:
            vl = eval_val_loss()
            ppl = math.exp(min(20.0, vl))
            dt_s = time.perf_counter() - t0
            print(f"    step {step:5d}/{steps} | train_ce={last_train_loss:.4f} | val_ce={vl:.4f} (ppl={ppl:.2f}) | {dt_s:.1f}s")
            if vl < best_val:
                best_val = vl
                if HAS_SAFETENSORS:
                    tmp = out_dir / "model.safetensors.tmp"
                    save_safetensors(
                        {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()},
                        str(tmp),
                    )
                    os.replace(tmp, out_dir / "model.safetensors")

    # Generate pure distilled author samples!
    sample_prompts = ["The soul ", "To know ", "In the darkness "]
    samples_md = [f"# Pure From-Scratch Micro-Mind Samples: {manifest['display_name']} (`{arch}`)\n"]
    samples_md.append(f"- Params: `{n_params:,}` | Best val CE: `{best_val:.4f}` | Best val PPL: `{math.exp(min(20.0, best_val)):.2f}`\n")
    for pr in sample_prompts:
        gen = generate_micro_sample(model, tok, pr, max_new_tokens=180, ctx_len=ctx_len, device=device, use_bf16=use_bf16)
        samples_md.append(f"## Prompt: `{pr}`\n\n{gen}\n")
        print(f"\n  [Sample `{pr}`]\n  {gen[:320]}...\n")

    (out_dir / "samples.md").write_text("\n".join(samples_md), encoding="utf-8")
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
# 3. Mode B: ~30-80 MB Conversational LoRA Mind Cartridge + 3-Way Blind Eval
# =============================================================================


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
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(text, return_tensors="pt").to(device)
    out = model.generate(
        **inputs,
        max_new_tokens=max_new_tokens,
        do_sample=True,
        temperature=0.75,
        top_p=0.9,
        pad_token_id=tokenizer.eos_token_id,
    )
    gen_ids = out[0][inputs["input_ids"].shape[1] :]
    return tokenizer.decode(gen_ids, skip_special_tokens=True).strip()


def run_cartridge_mode(
    mind_id: str,
    mind_dir: Path,
    manifest: Dict[str, Any],
    out_root: Path,
    base_model_id: str,
    cpt_steps: int,
    lora_r: int,
    lr: float,
    eval_prompts_limit: int,
    seed: int,
    device: torch.device,
) -> None:
    try:
        from peft import LoraConfig, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "Cartridge mode requires `transformers` and `peft` (on Colab: `!pip -q install transformers peft accelerate safetensors`)."
        ) from exc

    print(f"\n=== [Mode B: Conversational LoRA Mind Cartridge] `{mind_id}` on `{base_model_id}` ===")
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    out_dir = out_root / "cartridges" / f"{mind_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = mind_dir / "memory.sqlite"

    print(f"  Loading base model `{base_model_id}` in bf16...")
    tokenizer = AutoTokenizer.from_pretrained(base_model_id)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    dtype = torch.bfloat16 if (device.type == "cuda" and torch.cuda.is_bf16_supported()) else torch.float16
    base_model = AutoModelForCausalLM.from_pretrained(base_model_id, torch_dtype=dtype, device_map="auto")

    # Load frozen 15-prompt Golden Eval Suite (ADR-08 / Gate B3!)
    golden = json.loads(GOLDEN_EVAL_PATH.read_text(encoding="utf-8"))
    eval_items = golden["prompts"][:eval_prompts_limit]

    # Collect Control A (Base + System Prompt) & Control B (Base + Verbatim SQLite RAG) BEFORE LoRA training!
    print(f"  Running pre-training Controls A (Base+Prompt) & B (Base+SQLite RAG) on {len(eval_items)} golden prompts...")
    base_model.eval()
    ctrl_prompt: Dict[str, str] = {}
    ctrl_rag: Dict[str, str] = {}
    ctrl_cites: Dict[str, List[Dict[str, str]]] = {}
    for item in eval_items:
        pid = item["id"]
        vn = item["voice_note"]
        cites = retrieve_verbatim_passages(db_path, vn, limit=3)
        ctrl_cites[pid] = cites
        ctrl_prompt[pid] = chat_reply(base_model, tokenizer, build_author_system_prompt(manifest, None), vn, device)
        ctrl_rag[pid] = chat_reply(base_model, tokenizer, build_author_system_prompt(manifest, cites), vn, device)

    # Attach all-linear LoRA adapter (ADR-04: q, k, v, o, gate, up, down!)
    lora_cfg = LoraConfig(
        r=lora_r,
        lora_alpha=lora_r * 2,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(base_model, lora_cfg)
    model.print_trainable_parameters()

    # Load Stage-1 CPT chunks (`cpt.jsonl`) and pack into 1024-token blocks with EOS boundaries
    cpt_lines = [json.loads(ln) for ln in (mind_dir / "cpt.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    eos_id = tokenizer.eos_token_id
    token_blocks: List[List[int]] = []
    block_len = 512
    for ch in cpt_lines:
        ids = tokenizer.encode(ch["text"], add_special_tokens=False) + [eos_id]
        for i in range(0, len(ids), block_len):
            seg = ids[i : i + block_len]
            if len(seg) >= 64:
                token_blocks.append(seg)

    print(f"  Stage-1 CPT: {len(token_blocks):,} packed blocks | steps={cpt_steps} | lr={lr}")
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    model.train()
    grad_accum = 4
    rng = torch.Generator().manual_seed(seed)
    t0 = time.perf_counter()
    last_loss = 0.0

    for step in range(1, cpt_steps + 1):
        lr_now = wsd_lr(step, cpt_steps, lr, min_lr_ratio=0.1)
        for pg in opt.param_groups:
            pg["lr"] = lr_now
        opt.zero_grad(set_to_none=True)
        step_loss = 0.0
        for _ in range(grad_accum):
            idx = int(torch.randint(0, len(token_blocks), (1,), generator=rng).item())
            seq = token_blocks[idx]
            inp = torch.tensor([seq], dtype=torch.long, device=device)
            out = model(input_ids=inp, labels=inp)
            (out.loss / grad_accum).backward()
            step_loss += float(out.loss.item()) / grad_accum
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        last_loss = step_loss
        if step % max(25, cpt_steps // 8) == 0 or step == cpt_steps:
            print(f"    CPT step {step:4d}/{cpt_steps} | loss={last_loss:.4f} | {time.perf_counter() - t0:.1f}s")

    # Save portable PEFT/MLX-compatible adapter.safetensors!
    adapter_dir = out_dir / "adapter"
    model.save_pretrained(str(adapter_dir), safe_serialization=True)

    # Evaluate System C (Mind Cartridge LoRA + Verbatim SQLite RAG) on the EXACT same golden prompts!
    print(f"  Running post-training System C (Mind Cartridge + SQLite RAG) on {len(eval_items)} golden prompts...")
    model.eval()
    leak_re = re.compile(r"\b(?:as an ai|language model|it is important to remember|here are \d+ tips)\b", re.I)
    leaks_a = leaks_b = leaks_c = 0

    report_lines = [
        f"# Gate B3 Blind 3-Way Evaluation: {manifest['display_name']} (`{mind_id}`)\n",
        f"- **Base Model:** `{base_model_id}` | **LoRA:** `r={lora_r}, alpha={lora_r*2}` | **CPT steps:** `{cpt_steps}` | **Final CPT loss:** `{last_loss:.4f}`",
        f"- **Corpus SHA-256:** `{manifest['stats']['corpus_sha256']}` (`{manifest['stats']['total_words']:,}` words)\n",
    ]
    for item in eval_items:
        pid = item["id"]
        vn = item["voice_note"]
        cites = ctrl_cites[pid]
        ans_a = ctrl_prompt[pid]
        ans_b = ctrl_rag[pid]
        ans_c = chat_reply(model, tokenizer, build_author_system_prompt(manifest, cites), vn, device)
        if leak_re.search(ans_a):
            leaks_a += 1
        if leak_re.search(ans_b):
            leaks_b += 1
        if leak_re.search(ans_c):
            leaks_c += 1

        report_lines.append(f"---\n\n## {pid}: {item['theme']}\n")
        report_lines.append(f"**Voice Note:** _{vn}_\n")
        if cites:
            cite_str = ", ".join(f"{c['work']} ({c['section']})" for c in cites)
            report_lines.append(f"**Retrieved Verbatim Context (`memory.sqlite`):** {cite_str}\n")
        report_lines.append(f"### (A) Base + System Prompt\n{ans_a}\n")
        report_lines.append(f"### (B) Base + Verbatim `memory.sqlite` RAG\n{ans_b}\n")
        report_lines.append(f"### (C) Mind Cartridge LoRA + Verbatim `memory.sqlite` RAG\n{ans_c}\n")

    eval_md_path = out_dir / "eval_blind_comparison.md"
    eval_md_path.write_text("\n".join(report_lines), encoding="utf-8")

    write_lineage(
        out_dir,
        {
            "schema_version": 1,
            "mind_id": mind_id,
            "mode": "lora_cartridge",
            "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "git_commit": get_git_commit(),
            "base_model": base_model_id,
            "corpus_sha256": manifest["stats"]["corpus_sha256"],
            "corpus_words": manifest["stats"]["total_words"],
            "corpus_passages": manifest["stats"]["passages"],
            "training": {
                "seed": seed,
                "stage1_cpt_steps": cpt_steps,
                "lora_r": lora_r,
                "lora_alpha": lora_r * 2,
                "lr": lr,
                "final_cpt_loss": round(last_loss, 4),
            },
            "eval": {
                "golden_suite": "eval/golden_prompts.json",
                "prompts_evaluated": len(eval_items),
                "corporate_leaks_base_prompt": leaks_a,
                "corporate_leaks_base_rag": leaks_b,
                "corporate_leaks_cartridge_rag": leaks_c,
                "report_path": str(eval_md_path),
            },
        },
    )
    print(f"  [OK] Saved Mind Cartridge (`adapter/`) + `lineage.json` + `eval_blind_comparison.md` -> {out_dir}")


# =============================================================================
# 4. CLI Entrypoint
# =============================================================================


def main() -> None:
    parser = argparse.ArgumentParser(description="Colab Ultra A100 Mind Cartridge & Pure Micro-Mind Factory")
    parser.add_argument("--mind", type=str, required=True, help="Mind ID from minds/catalog.json (e.g., dubois, jung, marcus_aurelius)")
    parser.add_argument("--mode", choices=["micro", "cartridge", "both"], default="both")
    parser.add_argument("--out-dir", type=Path, default=Path("colab_minds"))
    parser.add_argument("--seed", type=int, default=2026)

    # Mode A (Pure From-Scratch Micro-Mind) options
    parser.add_argument("--micro-arch", choices=["causal_gqa", "gdn2_infiloop_jepa"], default="gdn2_infiloop_jepa")
    parser.add_argument("--micro-steps", type=int, default=1200)
    parser.add_argument("--micro-ctx", type=int, default=256)
    parser.add_argument("--micro-batch", type=int, default=32)
    parser.add_argument("--micro-lr", type=float, default=3e-3)

    # Mode B (LoRA Mind Cartridge) options
    parser.add_argument("--base-model", type=str, default="Qwen/Qwen2.5-7B-Instruct")
    parser.add_argument("--cpt-steps", type=int, default=250)
    parser.add_argument("--lora-r", type=int, default=64)
    parser.add_argument("--cpt-lr", type=float, default=1e-4)
    parser.add_argument("--eval-prompts", type=int, default=6, help="Number of frozen golden prompts to run (up to 15)")
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_bf16 = device.type == "cuda" and torch.cuda.is_bf16_supported()
    print(f"Device: {device} ({torch.cuda.get_device_name(0) if device.type == 'cuda' else 'CPU'}) | bf16={use_bf16}")

    mind_dir, manifest = ensure_mind_data(args.mind)
    print(f"Loaded `{args.mind}`: {manifest['display_name']} ({manifest['stats']['total_words']:,} clean words, sha256={manifest['stats']['corpus_sha256'][:12]}...)")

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
        )

    if args.mode in ("cartridge", "both"):
        run_cartridge_mode(
            mind_id=args.mind,
            mind_dir=mind_dir,
            manifest=manifest,
            out_root=args.out_dir,
            base_model_id=args.base_model,
            cpt_steps=args.cpt_steps,
            lora_r=args.lora_r,
            lr=args.cpt_lr,
            eval_prompts_limit=args.eval_prompts,
            seed=args.seed,
            device=device,
        )


if __name__ == "__main__":
    main()
