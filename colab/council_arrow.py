#!/usr/bin/env python3
"""
Arrow Mixture-of-Minds Council (`colab/council_arrow.py`)
=========================================================

Composes a library of independently trained ~30-80 MB LoRA Mind Experts
(`dubois`, `jung`, `marcus_aurelius`, `harper`, ...) into a live **Mixture-of-Minds
Council** on top of ONE shared open-weights reasoning core — zero router retraining!

Compares two zero-shot routing regimes side-by-side on `eval/golden_prompts.json`:
  1. Prefill-Level Spectral Arrow Composition (`add_weighted_adapter`):
     Computes each expert's SVD spectral prototype (with GenKnowSub mean subtraction!)
     against the incoming voice note's hidden state -> transparent `%` Mind Mixing Board
     readout -> smoothly composes top-k LoRA deltas + verbatim `memory.sqlite` citations
     (prevents token-level historical style clash!).
  2. Native Hugging Face PEFT Token-Level Arrow (`create_arrow_model`, `use_gks=True`):
     Dynamically routes every token at every layer via Ostapenko et al.'s spectral router.

Usage on Google Colab A100:
  python3 colab/council_arrow.py \
      --minds dubois jung marcus_aurelius harper \
      --cartridges-dir /content/drive/MyDrive/neuralnet_blood_runs/track_b/cartridges \
      --out-dir /content/drive/MyDrive/neuralnet_blood_runs/track_b/council
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn.functional as F
from safetensors.torch import load_file as load_safetensors

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_mind import (  # noqa: E402
    GOLDEN_EVAL_PATH,
    MINDS_DATA_DIR,
    chat_reply,
    ensure_mind_data,
    get_git_commit,
    retrieve_verbatim_passages,
    write_lineage,
)


# =============================================================================
# 1. Zero-Shot Spectral SVD Prototype Extraction (Arrow + GenKnowSub)
# =============================================================================


def compute_adapter_prototypes(
    adapter_dirs: Dict[str, Path],
    use_gks: bool = True,
) -> Dict[str, torch.Tensor]:
    """
    Extract a normalized input-space prototype vector for each LoRA Mind Expert
    directly from its `adapter_model.safetensors` weights (`lora_A` matrices on
    the final transformer layer's `q_proj` / `gate_proj`), matching Arrow's spectral
    SVD idea with optional GenKnowSub (subtracting the library mean to isolate each
    thinker's unique conceptual signature!).
    """
    raw_vecs: Dict[str, torch.Tensor] = {}
    for mind_id, adir in adapter_dirs.items():
        st_path = adir / "adapter_model.safetensors"
        if not st_path.exists():
            raise FileNotFoundError(f"Missing {st_path} for mind `{mind_id}`")
        tensors = load_safetensors(str(st_path), device="cpu")
        # Collect `lora_A` matrices (shape [r, d_model]) across upper layers -> top right singular vector
        a_keys = sorted(k for k in tensors.keys() if "lora_A" in k and ("q_proj" in k or "gate_proj" in k))
        if not a_keys:
            a_keys = sorted(k for k in tensors.keys() if "lora_A" in k)
        # Focus on the top third of layers (most semantic!)
        top_keys = a_keys[max(0, len(a_keys) - 12) :]
        proto_parts: List[torch.Tensor] = []
        target_dim: Optional[int] = None
        for k in top_keys:
            mat = tensors[k].float()  # [r, in_dim]
            if target_dim is None:
                target_dim = mat.shape[1]
            if mat.shape[1] != target_dim:
                continue
            # Top right singular vector of lora_A lies in residual stream space R^{d_model}
            _, _, vh = torch.linalg.svd(mat, full_matrices=False)
            proto_parts.append(vh[0])
        if not proto_parts:
            raise RuntimeError(f"Could not extract lora_A prototypes from {st_path}")
        proto = torch.stack(proto_parts, dim=0).mean(dim=0)
        raw_vecs[mind_id] = F.normalize(proto, p=2, dim=0)

    if use_gks and len(raw_vecs) >= 2:
        # GenKnowSub: subtract shared general-language mean vector across the library
        mean_vec = torch.stack(list(raw_vecs.values()), dim=0).mean(dim=0)
        refined: Dict[str, torch.Tensor] = {}
        for mid, vec in raw_vecs.items():
            diff = vec - 0.85 * mean_vec
            refined[mid] = F.normalize(diff, p=2, dim=0)
        return refined
    return raw_vecs


@torch.no_grad()
def score_voice_note_affinity(
    base_model: Any,
    tokenizer: Any,
    voice_note: str,
    prototypes: Dict[str, torch.Tensor],
    device: torch.device,
    temperature: float = 0.25,
) -> List[Tuple[str, float]]:
    """
    Compute transparent `%` affinity weights across all Mind Experts for an incoming
    voice note using the base model's upper-layer hidden representation vs. each
    expert's spectral SVD prototype!
    """
    inputs = tokenizer(voice_note, return_tensors="pt").to(device)
    out = base_model(**inputs, output_hidden_states=True, use_cache=False)
    # Mean-pool final hidden layer across prompt tokens -> [d_model]
    h = out.hidden_states[-1][0].float().mean(dim=0).cpu()
    h = F.normalize(h, p=2, dim=0)

    names = list(prototypes.keys())
    sims = []
    for n in names:
        p = prototypes[n]
        # Absolute cosine projection (Arrow uses |<h, v_1>| since singular vector sign is arbitrary!)
        sims.append(abs(float(torch.dot(h, p).item())))

    logits = torch.tensor(sims, dtype=torch.float32) / max(0.05, temperature)
    probs = F.softmax(logits, dim=0).tolist()
    ranked = sorted(zip(names, probs), key=lambda kv: kv[1], reverse=True)
    return ranked


def build_council_system_prompt(
    ranked_weights: List[Tuple[str, float]],
    manifests: Dict[str, Dict[str, Any]],
    cites_by_mind: Dict[str, List[Dict[str, str]]],
    top_k: int,
) -> str:
    active = ranked_weights[:top_k]
    roster = ", ".join(
        f"{manifests[m]['display_name']} ({int(round(w * 100))}%)" for m, w in active
    )
    lines = [
        f"You are a unified Council of Minds currently weighted toward: {roster}.",
        "Respond to the listener's voice note by weaving these thinkers' distinct lenses, "
        "cadences, and philosophical tensions into ONE coherent, deeply human reflection.",
        "Do NOT write robotic headers or corporate clichés ('As an AI', 'It is important to remember', bullet lists).",
    ]
    cite_blocks: List[str] = []
    for m, _ in active:
        for c in cites_by_mind.get(m, [])[:2]:
            cite_blocks.append(
                f"- {manifests[m]['display_name']} ({c['work']} — {c['section']}): \"{c['text'][:380]}\""
            )
    if cite_blocks:
        lines.append("\nGrounded verbatim passages retrieved from the active minds' writings:\n" + "\n".join(cite_blocks))
    return "\n".join(lines)


# =============================================================================
# 2. Main Council Runner (Prefill Spectral Arrow + Native PEFT Token Arrow)
# =============================================================================


def main() -> None:
    parser = argparse.ArgumentParser(description="Arrow Mixture-of-Minds Council Router & Evaluator")
    parser.add_argument("--minds", nargs="+", required=True, help="List of trained mind IDs (e.g. dubois jung marcus_aurelius harper)")
    parser.add_argument("--cartridges-dir", type=Path, required=True, help="Directory containing <mind_id>/adapter/")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--base-model", type=str, default="Qwen/Qwen2.5-7B-Instruct")
    parser.add_argument("--top-k", type=int, default=2, help="Number of active Mind Experts composed per voice note")
    parser.add_argument("--eval-prompts", type=int, default=6)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    dtype = torch.bfloat16 if (device.type == "cuda" and torch.cuda.is_bf16_supported()) else torch.float16
    args.out_dir.mkdir(parents=True, exist_ok=True)

    # Verify all mind corpora & trained adapters exist
    manifests: Dict[str, Dict[str, Any]] = {}
    mind_dirs: Dict[str, Path] = {}
    adapter_dirs: Dict[str, Path] = {}
    for mid in args.minds:
        mdir, man = ensure_mind_data(mid)
        adir = args.cartridges_dir / mid / "adapter"
        if not adir.exists():
            raise FileNotFoundError(f"Missing trained adapter at {adir}. Run `colab/train_mind.py --mind {mid}` first!")
        mind_dirs[mid] = mdir
        manifests[mid] = man
        adapter_dirs[mid] = adir

    print(f"=== Arrow Mixture-of-Minds Council ({len(args.minds)} Experts: {', '.join(args.minds)}) ===")
    print("  [1/4] Extracting GenKnowSub-refined SVD spectral prototypes from adapter weights...")
    prototypes = compute_adapter_prototypes(adapter_dirs, use_gks=True)

    print(f"  [2/4] Loading shared base model `{args.base_model}`...")
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    base_model = AutoModelForCausalLM.from_pretrained(args.base_model, torch_dtype=dtype, device_map="auto")
    base_model.eval()

    # Load golden prompts & compute transparent `%` routing weights using base hidden states
    golden = json.loads(GOLDEN_EVAL_PATH.read_text(encoding="utf-8"))
    eval_items = golden["prompts"][: args.eval_prompts]

    routing_table: Dict[str, List[Tuple[str, float]]] = {}
    cites_table: Dict[str, Dict[str, List[Dict[str, str]]]] = {}
    for item in eval_items:
        pid = item["id"]
        vn = item["voice_note"]
        ranked = score_voice_note_affinity(base_model, tokenizer, vn, prototypes, device)
        routing_table[pid] = ranked
        cites_table[pid] = {
            mid: retrieve_verbatim_passages(mind_dirs[mid] / "memory.sqlite", vn, limit=2)
            for mid, _ in ranked[: args.top_k]
        }
        bar = " | ".join(f"{m}: {w*100:.0f}%" for m, w in ranked)
        print(f"    {pid} ({item['theme'][:28]:28s}) -> {bar}")

    # Load all Mind Expert adapters onto ONE PeftModel
    print("  [3/4] Loading all Mind Expert LoRAs onto shared base model...")
    first = args.minds[0]
    peft_model = PeftModel.from_pretrained(base_model, str(adapter_dirs[first]), adapter_name=first)
    for mid in args.minds[1:]:
        peft_model.load_adapter(str(adapter_dirs[mid]), adapter_name=mid)
    peft_model.eval()

    # Regime 1: Prefill-Level Spectral Arrow Composition (smooth linear combination of top-k experts per voice note)
    prefill_answers: Dict[str, str] = {}
    print(f"  Running Regime 1: Prefill-Level Spectral Arrow Composition (top_k={args.top_k})...")
    for item in eval_items:
        pid = item["id"]
        vn = item["voice_note"]
        ranked = routing_table[pid]
        top_names = [m for m, _ in ranked[: args.top_k]]
        raw_w = [w for _, w in ranked[: args.top_k]]
        w_sum = sum(raw_w) or 1.0
        norm_w = [w / w_sum for w in raw_w]

        combo_name = f"council_{pid}"
        peft_model.add_weighted_adapter(
            adapters=top_names,
            weights=norm_w,
            adapter_name=combo_name,
            combination_type="linear",
        )
        peft_model.set_adapter(combo_name)
        sys_p = build_council_system_prompt(ranked, manifests, cites_table[pid], args.top_k)
        prefill_answers[pid] = chat_reply(peft_model, tokenizer, sys_p, vn, device, max_new_tokens=280)
        peft_model.delete_adapter(combo_name)

    # Regime 2: Native Hugging Face PEFT Token-Level Arrow (`create_arrow_model`, `use_gks=True`)
    token_arrow_answers: Dict[str, str] = {}
    native_arrow_available = False
    try:
        from peft import ArrowConfig, create_arrow_model

        print(f"  [4/4] Running Regime 2: Native HF PEFT Token-Level Arrow (top_k={args.top_k}, use_gks=True)...")
        arrow_cfg = ArrowConfig(
            top_k=min(args.top_k, len(args.minds)),
            router_temperature=1.0,
            use_gks=True,
            rng_seed=args.seed,
        )
        arrow_model = create_arrow_model(
            model=peft_model,
            config=arrow_cfg,
            task_adapter_names=list(args.minds),
        )
        arrow_model.eval()
        native_arrow_available = True
        for item in eval_items:
            pid = item["id"]
            vn = item["voice_note"]
            sys_p = build_council_system_prompt(routing_table[pid], manifests, cites_table[pid], args.top_k)
            token_arrow_answers[pid] = chat_reply(arrow_model, tokenizer, sys_p, vn, device, max_new_tokens=280)
    except Exception as exc:
        print(f"  [note] Native PEFT `create_arrow_model` unavailable or skipped ({exc}); Prefill Spectral Council completed cleanly!")

    # Write rich side-by-side Markdown report + lineage.json
    lines = [
        f"# Arrow Mixture-of-Minds Council Evaluation ({len(args.minds)} Experts)\n",
        f"- **Experts Loaded:** `{', '.join(args.minds)}`",
        f"- **Base Model:** `{args.base_model}` | **top-k:** `{args.top_k}` | **Native PEFT Token Arrow:** `{native_arrow_available}`\n",
    ]
    for item in eval_items:
        pid = item["id"]
        ranked = routing_table[pid]
        bar = " · ".join(f"**{manifests[m]['display_name']}** `{w*100:.0f}%`" for m, w in ranked)
        lines.append(f"---\n\n## {pid}: {item['theme']}\n")
        lines.append(f"**Voice Note:** _{item['voice_note']}_\n")
        lines.append(f"**Live Mind Mixing Board (SVD + GenKnowSub):** {bar}\n")
        lines.append(f"### Regime 1: Prefill-Level Spectral Arrow Council (top-{args.top_k})\n{prefill_answers[pid]}\n")
        if pid in token_arrow_answers:
            lines.append(f"### Regime 2: Native PEFT Token-Level Arrow (`use_gks=True`)\n{token_arrow_answers[pid]}\n")

    report_path = args.out_dir / "council_eval_report.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")

    write_lineage(
        args.out_dir,
        {
            "schema_version": 1,
            "mode": "arrow_mixture_of_minds_council",
            "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "git_commit": get_git_commit(),
            "base_model": args.base_model,
            "experts": list(args.minds),
            "top_k": args.top_k,
            "native_peft_arrow_ran": native_arrow_available,
            "routing_weights": {
                pid: {m: round(w, 4) for m, w in ranked} for pid, ranked in routing_table.items()
            },
            "report_path": str(report_path),
        },
    )
    print(f"\n[OK] Saved Council evaluation report + lineage.json -> {args.out_dir}")


if __name__ == "__main__":
    main()
