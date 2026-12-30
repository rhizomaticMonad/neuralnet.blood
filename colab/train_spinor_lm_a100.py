#!/usr/bin/env python3
"""
A100 Job B: Sovereign ~125M English-Speaking Looped Spinor Language Model (`colab/train_spinor_lm_a100.py`)
===========================================================================================================

Trains our new variable-loop `Spin^+(D, 1)` Huginn + `ChargedBit-Shtuka` + `SurpriseGDN2` + `LLM-JEPA`
foundation architecture (`FrontierModel` from `colab/scale_a100.py`, mirroring `pkg/neuralnet/spinor.blood`)
on **real English human philosophy, wisdom literature, and Socratic reasoning dialogues**!

Key Design Properties:
  1. Compact 16,384-Token English Byte-Level BPE (`spinor_bpe_16k.json`):
     Spends ~25M parameters on embeddings/head and ~100M parameters on the recurrent Spinor core
     (`model_dim=768, ff_dim=2048, n_heads=12, n_kv_heads=4, n_layers=6` looped `R = 1..6` times =
     36 effective layers of test-time depth inside a ~125M-param footprint!).
  2. Optional `Qwen/Qwen3-4B-Instruct-2507` Teacher Socratic Dialogue Augmentation (`--teacher-dialogues N`):
     Synthesizes & caches grounded philosophical Q&A dialogues on GPU before unloading the teacher,
     transferring clean conversational English structure while training on 100% public primary texts.
  3. Strict Privacy Data Diode (`assert_public_export_allowed`):
     Consumes ONLY verified PUBLIC thinkers from `minds/catalog.json` — zero private data ever touches Colab.
  4. Preemption-Proof Atomic `.safetensors` Checkpointing + Live GitHub-Syncable Artifacts:
     Emits `status.json`, `lineage.json`, `summary.md`, and `samples.md` (comparing `R=1` System-1
     vs. `R=2` vs. `R=4` System-2 loop depth!) so `colab/sync_results.py` pushes live results to GitHub.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import random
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
except ImportError as exc:
    raise RuntimeError("Requires safetensors (`pip install safetensors tokenizers`)") from exc

REPO_ROOT = Path(__file__).resolve().parent.parent
MINDS_SCRIPT = REPO_ROOT / "minds" / "build_mind_corpus.py"
MINDS_DATA_DIR = REPO_ROOT / "minds" / "data"

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO_ROOT / "minds"))
from cartridge import assert_public_export_allowed  # noqa: E402
from scale_a100 import FrontierModel, ModelConfig, tqdm, write_status_heartbeat, wsd_lr  # noqa: E402


DEFAULT_CURATED_MINDS: List[str] = [
    "nietzsche", "marcus_aurelius", "kant", "hegel", "leibniz", "wittgenstein",
    "taoism", "zohar", "jung", "dubois", "harper", "keats", "wilde", "dhammapada",
    "plato", "spinoza", "schopenhauer", "seneca", "epictetus", "montaigne",
    "emerson", "thoreau", "william_james", "poincare", "blake",
]

SPINOR_LM_PRESETS: Dict[str, Dict[str, int]] = {
    # ~28M params: fast 20-minute A100 smoke & scaling check
    "compact_30m": {"vocab": 8192, "dim": 512, "heads": 8, "kv_heads": 4, "ff": 1360, "layers": 4, "loops": 4},
    # ~125M params: 6 physical Spinor blocks x 6 Huginn loops = 36 effective layers of test-time depth!
    "sovereign_125m": {"vocab": 16384, "dim": 768, "heads": 12, "kv_heads": 4, "ff": 2304, "layers": 6, "loops": 4},
    # ~310M params: deeper multi-hour A100 Ultra run
    "sovereign_310m": {"vocab": 16384, "dim": 1024, "heads": 16, "kv_heads": 4, "ff": 3072, "layers": 10, "loops": 4},
}


def ensure_public_corpora(mind_ids: List[str]) -> Tuple[List[str], List[str], Dict[str, int]]:
    """Build (if missing) and load verified PUBLIC primary corpora across `mind_ids`."""
    train_texts: List[str] = []
    val_texts: List[str] = []
    word_counts: Dict[str, int] = {}

    for mid in mind_ids:
        mdir = MINDS_DATA_DIR / mid
        man_p = mdir / "manifest.json"
        if not man_p.exists():
            print(f"[corpus] Building public corpus `{mid}` via build_mind_corpus.py...")
            res = subprocess.run([sys.executable, str(MINDS_SCRIPT), "--mind", mid], check=False)
            if res.returncode != 0 or not man_p.exists():
                print(f"  [warn] Skipping `{mid}` (corpus build unavailable)")
                continue
        manifest = json.loads(man_p.read_text(encoding="utf-8"))
        assert_public_export_allowed(manifest, context=f"Spinor-LM A100 corpus ({mid})")

        tr_p = mdir / "train.txt"
        va_p = mdir / "val.txt"
        corpus_p = mdir / "corpus.txt"
        src_tr = tr_p if tr_p.exists() else corpus_p
        if not src_tr.exists():
            continue
        txt = src_tr.read_text(encoding="utf-8", errors="ignore").strip()
        if not txt:
            continue
        header = f"<|mind:{mid}|> ({manifest.get('display_name', mid)})\n"
        train_texts.append(header + txt)
        if va_p.exists():
            v_txt = va_p.read_text(encoding="utf-8", errors="ignore").strip()
            if v_txt:
                val_texts.append(header + v_txt)
        word_counts[mid] = len(txt.split())

    if not train_texts:
        raise RuntimeError("No public mind corpora found to train Spinor-LM!")
    if not val_texts:
        # Hold out last 5% of each author cleanly
        for i, t in enumerate(train_texts):
            cut = max(256, int(len(t) * 0.95))
            val_texts.append(t[cut:])
            train_texts[i] = t[:cut]
    return train_texts, val_texts, word_counts


def synthesize_teacher_dialogues(
    teacher_model_id: str,
    train_texts: List[str],
    cache_path: Path,
    count: int,
    seed: int,
    device: torch.device,
) -> List[str]:
    """
    Distill clean English conversational question-answering structure from `Qwen/Qwen3-4B-Instruct-2507`
    grounded strictly in primary philosophical excerpts, then free all teacher VRAM before student training!
    """
    if count <= 0:
        return []
    if cache_path.exists():
        rows = [json.loads(ln)["dialogue"] for ln in cache_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(rows) >= max(8, count // 2):
            print(f"[teacher-distill] Reusing {len(rows)} cached teacher-grounded dialogues from {cache_path.name}")
            return rows

    from transformers import AutoModelForCausalLM, AutoTokenizer

    print(f"[teacher-distill] Loading `{teacher_model_id}` on {device} to synthesize {count} grounded Socratic dialogues...")
    tok = AutoTokenizer.from_pretrained(teacher_model_id)
    has_hw_bf16 = device.type == "cuda" and torch.cuda.get_device_capability(device)[0] >= 8
    dtype = torch.bfloat16 if has_hw_bf16 else torch.float16
    teacher = AutoModelForCausalLM.from_pretrained(teacher_model_id, dtype=dtype, device_map="auto")
    teacher.eval()

    rng = random.Random(seed + 99)
    excerpts: List[str] = []
    for doc in train_texts:
        paras = [p.strip() for p in doc.split("\n\n") if 45 <= len(p.split()) <= 200]
        excerpts.extend(rng.sample(paras, min(len(paras), max(6, count // max(1, len(train_texts)) + 4))))
    rng.shuffle(excerpts)
    picks = excerpts[:count]

    dialogues: List[str] = []
    sys_msg = (
        "Given a primary philosophical passage, write a sharp 2-turn Socratic dialogue (`Question:` followed by `Reflection:`) "
        "in crisp, timeless literary English with zero modern AI filler and zero em-dashes."
    )
    orig_pad_side = getattr(tok, "padding_side", "right")
    if tok.pad_token_id is None:
        tok.pad_token_id = tok.eos_token_id
    tok.padding_side = "left"
    synth_batch = 8
    try:
        for b0 in range(0, len(picks), synth_batch):
            chunk = picks[b0 : b0 + synth_batch]
            prompts: List[str] = []
            for ex in chunk:
                msgs = [
                    {"role": "system", "content": sys_msg},
                    {"role": "user", "content": f'Primary passage:\n"{ex}"\n\nWrite `Question:` and `Reflection:` now:'},
                ]
                try:
                    p_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
                except TypeError:
                    p_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                prompts.append(p_str)
            inp = tok(prompts, return_tensors="pt", padding=True).to(device)
            with torch.no_grad():
                gen = teacher.generate(
                    **inp,
                    max_new_tokens=220,
                    do_sample=True,
                    temperature=0.65,
                    top_p=0.9,
                    use_cache=True,
                    pad_token_id=tok.pad_token_id,
                )
            prompt_len = inp["input_ids"].shape[1]
            for ex, row_ids in zip(chunk, gen):
                out = tok.decode(row_ids[prompt_len:], skip_special_tokens=True).strip()
                if len(out.split()) >= 25:
                    dialogues.append(f"{out}\n\nPrimary Witness:\n{ex}")
            done_idx = min(len(picks), b0 + len(chunk))
            if done_idx % 24 < synth_batch or done_idx == len(picks):
                print(f"  [teacher-distill] {done_idx}/{len(picks)} -> {len(dialogues)} dialogues synthesized")
    finally:
        tok.padding_side = orig_pad_side

    del teacher
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for d in dialogues:
            fh.write(json.dumps({"dialogue": d}, ensure_ascii=False) + "\n")
    os.replace(tmp, cache_path)
    return dialogues


def train_or_load_bpe(texts: List[str], vocab_size: int, out_path: Path) -> Any:
    from tokenizers import Tokenizer
    from tokenizers.decoders import ByteLevel as ByteLevelDecoder
    from tokenizers.models import BPE
    from tokenizers.pre_tokenizers import ByteLevel
    from tokenizers.trainers import BpeTrainer

    if out_path.exists():
        tok = Tokenizer.from_file(str(out_path))
        print(f"[bpe] Loaded cached English BPE tokenizer ({tok.get_vocab_size()} tokens) from {out_path}")
        return tok

    print(f"[bpe] Training {vocab_size}-token Byte-Level English BPE across {len(texts)} corpora...")
    tok = Tokenizer(BPE())
    tok.pre_tokenizer = ByteLevel(add_prefix_space=False)
    tok.decoder = ByteLevelDecoder()
    trainer = BpeTrainer(
        vocab_size=vocab_size,
        min_frequency=2,
        special_tokens=["<|endoftext|>", "<|question|>", "<|reflection|>"],
        initial_alphabet=ByteLevel.alphabet(),
    )
    tok.train_from_iterator(texts, trainer=trainer)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tok.save(str(out_path))
    return tok


@torch.no_grad()
def eval_perplexity_by_loops(
    model: FrontierModel,
    val_tensor: torch.Tensor,
    ctx_len: int,
    batch_size: int,
    loop_counts: List[int],
    device: torch.device,
    amp_dtype: torch.dtype,
) -> Dict[int, Tuple[float, float]]:
    """Evaluate validation NLL & Perplexity across test-time loop depths `R in {1, 2, 4, 6}`!"""
    model.eval()
    n_tok = val_tensor.numel()
    max_batches = 20
    starts = list(range(0, max(1, n_tok - ctx_len - 2), ctx_len))[: max_batches * batch_size]
    results: Dict[int, Tuple[float, float]] = {}

    for r_loops in loop_counts:
        losses: List[float] = []
        for b0 in range(0, len(starts), batch_size):
            b_starts = starts[b0 : b0 + batch_size]
            if not b_starts:
                break
            seqs = torch.stack([val_tensor[s : s + ctx_len + 1] for s in b_starts]).to(device)
            inp, tgt = seqs[:, :-1], seqs[:, 1:]
            with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=(device.type == "cuda")):
                logits, _ = model.forward_hidden(inp, loop_override=r_loops)
                loss = F.cross_entropy(logits.float().reshape(-1, logits.size(-1)), tgt.reshape(-1))
            losses.append(float(loss.item()))
        mean_nll = sum(losses) / max(1, len(losses))
        results[r_loops] = (round(mean_nll, 4), round(math.exp(min(15.0, mean_nll)), 2))
    return results


@torch.no_grad()
def generate_spinor_prose(
    model: FrontierModel,
    tok: Any,
    prompt: str,
    loops: int,
    max_new_tokens: int,
    ctx_len: int,
    device: torch.device,
    amp_dtype: torch.dtype,
    temperature: float = 0.72,
    top_k: int = 40,
) -> str:
    model.eval()
    ids = tok.encode(prompt).ids
    x = torch.tensor([ids[-ctx_len:]], dtype=torch.long, device=device)
    for _ in range(max_new_tokens):
        xc = x[:, -ctx_len:]
        with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=(device.type == "cuda")):
            logits, _ = model.forward_hidden(xc, loop_override=loops)
        nxt = logits[:, -1, :].float() / max(0.05, temperature)
        # Mild repetition penalty (1.12) across recent 96 tokens
        for prev_id in set(x[0, -96:].tolist()):
            if nxt[0, prev_id] > 0:
                nxt[0, prev_id] /= 1.12
            else:
                nxt[0, prev_id] *= 1.12
        if top_k > 0:
            v, _ = torch.topk(nxt, min(top_k, nxt.size(-1)))
            nxt[nxt < v[:, [-1]]] = -float("inf")
        probs = F.softmax(nxt, dim=-1)
        next_id = torch.multinomial(probs, num_samples=1)
        x = torch.cat([x, next_id], dim=1)
    return tok.decode(x[0].tolist())


def main() -> None:
    parser = argparse.ArgumentParser(description="A100 Job B: Sovereign English Looped Spinor + ChargedBit-Shtuka LM Trainer")
    parser.add_argument("--preset", choices=list(SPINOR_LM_PRESETS.keys()), default="sovereign_125m")
    parser.add_argument("--minds", nargs="+", default=DEFAULT_CURATED_MINDS)
    parser.add_argument("--teacher-model", type=str, default="Qwen/Qwen3-4B-Instruct-2507")
    parser.add_argument("--teacher-dialogues", type=int, default=240, help="0 to train strictly on raw primary texts")
    parser.add_argument("--steps", type=int, default=3200)
    parser.add_argument("--ctx-len", type=int, default=512)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--grad-accum", type=int, default=2)
    parser.add_argument("--lr", type=float, default=6e-4)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--out-dir", type=Path, default=Path("spinor_lm_run"))
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    has_hw_bf16 = device.type == "cuda" and torch.cuda.get_device_capability(device)[0] >= 8
    amp_dtype = torch.bfloat16 if has_hw_bf16 else torch.float16
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    out_dir = args.out_dir / args.preset
    out_dir.mkdir(parents=True, exist_ok=True)
    p_spec = SPINOR_LM_PRESETS[args.preset]

    train_texts, val_texts, word_counts = ensure_public_corpora(args.minds)
    total_primary_words = sum(word_counts.values())
    print(f"[corpus] Loaded {len(word_counts)} public thinkers ({total_primary_words:,} primary human words)")

    teacher_rows = synthesize_teacher_dialogues(
        teacher_model_id=args.teacher_model,
        train_texts=train_texts,
        cache_path=out_dir / "teacher_socratic_dialogues.jsonl",
        count=args.teacher_dialogues,
        seed=args.seed,
        device=device,
    )
    all_train_docs = train_texts + teacher_rows
    tok = train_or_load_bpe(all_train_docs, vocab_size=p_spec["vocab"], out_path=out_dir / "spinor_bpe_tokenizer.json")
    eff_vocab = tok.get_vocab_size()

    eot_id = tok.token_to_id("<|endoftext|>") or 0
    print("[bpe] Encoding primary + Socratic training stream...")
    tr_ids: List[int] = []
    for doc in all_train_docs:
        tr_ids.extend(tok.encode(doc).ids)
        tr_ids.append(eot_id)
    va_ids: List[int] = []
    for doc in val_texts:
        va_ids.extend(tok.encode(doc).ids)
        va_ids.append(eot_id)

    train_tensor = torch.tensor(tr_ids, dtype=torch.long)
    val_tensor = torch.tensor(va_ids, dtype=torch.long)
    print(f"[stream] Train tokens: {train_tensor.numel():,} | Val tokens: {val_tensor.numel():,}")

    cfg = ModelConfig(
        vocab_size=eff_vocab,
        model_dim=p_spec["dim"],
        n_heads=p_spec["heads"],
        n_kv_heads=p_spec["kv_heads"],
        ff_dim=p_spec["ff"],
        n_layers=p_spec["layers"],
        n_loops=p_spec["loops"],
        mixer="spinor_ewald_surprise_gdn2",
        use_huginn_spinor=True,
        use_charged_shtuka=True,
        use_jepa=True,
    )
    model = FrontierModel(cfg).to(device)
    n_params = sum(p.numel() for p in model.parameters())
    print(
        f"=== Sovereign Spinor-LM `{args.preset}` ({n_params/1e6:.2f}M params | {cfg.n_layers} physical blocks x R={cfg.n_loops} Huginn loops "
        f"+ ChargedBit-Shtuka + SurpriseGDN2 + JEPA) on {device} ==="
    )

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, betas=(0.9, 0.95), weight_decay=0.05)
    ckpt_weights = out_dir / "spinor_lm.safetensors"
    ckpt_state = out_dir / "resume_state.json"
    start_step = 1
    if args.resume and ckpt_weights.exists() and ckpt_state.exists():
        model.load_state_dict(load_safetensors(str(ckpt_weights)), strict=False)
        st_meta = json.loads(ckpt_state.read_text(encoding="utf-8"))
        start_step = int(st_meta.get("step", 0)) + 1
        print(f"[resume] Resumed `{args.preset}` from step {start_step - 1}/{args.steps}")

    max_start = max(1, train_tensor.numel() - args.ctx_len - 2)
    rng = torch.Generator().manual_seed(args.seed)
    t0 = time.perf_counter()
    save_every = max(50, args.steps // 16)
    last_loss = 0.0

    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda" and not has_hw_bf16))
    pbar = tqdm(range(start_step, args.steps + 1), desc=f"SpinorLM[{args.preset}]", dynamic_ncols=True)
    for step in pbar:
        model.train()
        lr_now = wsd_lr(step, args.steps, args.lr, min_lr_ratio=0.10)
        for pg in opt.param_groups:
            pg["lr"] = lr_now
        opt.zero_grad(set_to_none=True)
        step_ce = 0.0
        for _ in range(args.grad_accum):
            starts = torch.randint(0, max_start, (args.batch_size,), generator=rng)
            batch = torch.stack([train_tensor[int(s) : int(s) + args.ctx_len + 1] for s in starts]).to(device)
            inp, tgt = batch[:, :-1], batch[:, 1:]
            with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=(device.type == "cuda")):
                logits, h_fin = model.forward_hidden(inp)
                ce = F.cross_entropy(logits.float().reshape(-1, eff_vocab), tgt.reshape(-1))
                j_loss = model.jepa_loss(h_fin)
                tot = ce + (0.08 * j_loss if j_loss is not None else 0.0)
            scaler.scale(tot / args.grad_accum).backward()
            step_ce += float(ce.item()) / args.grad_accum
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(opt)
        scaler.update()
        if not math.isfinite(step_ce):
            raise RuntimeError(f"Non-finite training CE at step {step}/{args.steps}: {step_ce}")
        last_loss = step_ce
        if hasattr(pbar, "set_postfix"):
            pbar.set_postfix(ce=f"{last_loss:.3f}", lr=f"{lr_now:.2e}")

        if step % save_every == 0 or step == args.steps:
            elapsed = time.perf_counter() - t0
            tensors_cpu = {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()}
            tmp_w = ckpt_weights.with_suffix(".safetensors.tmp")
            save_safetensors(tensors_cpu, str(tmp_w))
            os.replace(tmp_w, ckpt_weights)

            loop_eval = eval_perplexity_by_loops(
                model, val_tensor, min(args.ctx_len, 256), max(2, args.batch_size // 2), [1, 2, 4], device, amp_dtype
            )
            st_obj = {
                "track": f"Job B: Sovereign Spinor-LM ({args.preset})",
                "params_m": round(n_params / 1e6, 2),
                "step": step,
                "total_steps": args.steps,
                "pct": round(100.0 * step / max(1, args.steps), 1),
                "train_ce": round(last_loss, 4),
                "val_by_loops": {f"R={k}": {"nll": v[0], "ppl": v[1]} for k, v in loop_eval.items()},
                "elapsed_sec": round(elapsed, 1),
                "health": "OK" if math.isfinite(last_loss) else "WARNING_NAN",
            }
            ckpt_state.write_text(json.dumps(st_obj, indent=2) + "\n", encoding="utf-8")
            write_status_heartbeat(out_dir, st_obj)
            print(
                f"  [step {step}/{args.steps}] train_ce={last_loss:.4f} | "
                f"val PPL: R=1 -> {loop_eval[1][1]} | R=2 -> {loop_eval[2][1]} | R=4 -> {loop_eval[4][1]} ({elapsed:.0f}s)"
            )

    # Final multi-depth evaluation (`R = 1, 2, 4, 6`) + English Philosophical Generation Samples!
    final_eval = eval_perplexity_by_loops(
        model, val_tensor, min(args.ctx_len, 256), max(2, args.batch_size // 2), [1, 2, 4, 6], device, amp_dtype
    )
    probes = [
        "Question: Why does human greatness require resistance rather than comfort?\nReflection:",
        "Question: How can the mind remain tranquil amid external chaos?\nReflection:",
        "Question: What is the boundary between what can be said clearly and what must be shown?\nReflection:",
    ]
    sample_lines = [
        f"# Sovereign Looped Spinor-LM (`{args.preset}`, `{n_params/1e6:.2f}M` params) — System-1 (`R=1`) vs. System-2 (`R=4`) Samples\n",
        f"- **Architecture:** LayerNorm-Free `Spin^+(D, 1)` Huginn + `ChargedBit-Shtuka` Dual-Rail + `SurpriseGDN2` Ewald Memory + `LLM-JEPA`",
        f"- **Public Thinkers Trained:** `{len(word_counts)}` (`{total_primary_words:,}` primary words + `{len(teacher_rows)}` Socratic dialogues)",
        f"- **Held-Out Perplexity by Test-Time Loop Depth:** `R=1: {final_eval[1][1]}` | `R=2: {final_eval[2][1]}` | `R=4: {final_eval[4][1]}` | `R=6: {final_eval[6][1]}`\n",
    ]
    for pr in probes:
        s_r1 = generate_spinor_prose(model, tok, pr, loops=1, max_new_tokens=110, ctx_len=args.ctx_len, device=device, amp_dtype=amp_dtype)
        s_r4 = generate_spinor_prose(model, tok, pr, loops=4, max_new_tokens=110, ctx_len=args.ctx_len, device=device, amp_dtype=amp_dtype)
        sample_lines.append(f"---\n\n### Prompt\n`{pr}`\n\n#### `R = 1` Loop (Fast System-1 Pass)\n{s_r1}\n\n#### `R = 4` Loops (Deep Recurrent Spinor Fixed-Point)\n{s_r4}\n")

    (out_dir / "samples.md").write_text("\n".join(sample_lines), encoding="utf-8")
    summary_md = (
        f"# Sovereign Spinor-LM `{args.preset}` Training Summary\n\n"
        f"- **Parameters:** `{n_params:,}` (`{n_params/1e6:.2f}M`)\n"
        f"- **Steps:** `{args.steps}` (`ctx_len={args.ctx_len}`, `batch={args.batch_size}x{args.grad_accum}`)\n"
        f"- **Val Perplexity vs. Test-Time Loops:**\n"
        f"  - `R=1`: NLL `{final_eval[1][0]}` (PPL `{final_eval[1][1]}`)\n"
        f"  - `R=2`: NLL `{final_eval[2][0]}` (PPL `{final_eval[2][1]}`)\n"
        f"  - `R=4`: NLL `{final_eval[4][0]}` (PPL `{final_eval[4][1]}`)\n"
        f"  - `R=6`: NLL `{final_eval[6][0]}` (PPL `{final_eval[6][1]}`)\n"
    )
    (out_dir / "summary.md").write_text(summary_md, encoding="utf-8")
    (out_dir / "lineage.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "kind": "sovereign_spinor_lm_a100",
                "preset": args.preset,
                "params": n_params,
                "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                "public_minds": list(word_counts.keys()),
                "primary_words": total_primary_words,
                "teacher_dialogues": len(teacher_rows),
                "steps": args.steps,
                "val_by_loops": {f"R={k}": {"nll": v[0], "ppl": v[1]} for k, v in final_eval.items()},
                "checkpoint": ckpt_weights.name,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"[OK] Saved Sovereign Spinor-LM (`{ckpt_weights.name}` + `samples.md` + `summary.md` + `lineage.json`) -> {out_dir}")


if __name__ == "__main__":
    main()
