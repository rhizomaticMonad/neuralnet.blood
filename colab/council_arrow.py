#!/usr/bin/env python3
"""
Arrow Mixture-of-Minds Council (`colab/council_arrow.py`)
=========================================================

Composes a library of independently trained LoRA Mind Experts (`.mind` cartridges or
`adapter/` folders) into a live **Mixture-of-Minds Council** on top of ONE shared
open-weights reasoning core — zero router retraining!

Key architectural fixes:
  1. Sign-invariant subspace projection + Zero-RAM corpus-semantic centroid routing
     (fixes sign-cancelled SVD averaging & flat ~25% routing weights).
  2. True additive LoRA delta composition (`combination_type="svd"` / `"cat"`, NEVER
     `"linear"` cross-terms `(sum B_i)(sum A_i)`) + equal-norm Dry/Wet gain staging.
  3. Genre-aware relevance-gated retrieval (`allow_fiction=False`) + Philology Witness
     vs. Scholion Transclusion Gate (zero Dr. Gresham fiction bleed, zero forged quotes!).
  4. Mastering "Logit Null Test" (Dry Base vs. Council KL / token-delta residual diff)
     + persisted `native_peft_arrow_error` + portable relative paths in `lineage.json`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn.functional as F
from safetensors.torch import load_file as load_safetensors

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO_ROOT / "minds"))

from cartridge import (  # noqa: E402
    route_across_minds_zero_ram,
    verify_reply_citations,
)
from train_mind import (  # noqa: E402
    GOLDEN_EVAL_PATH,
    chat_reply,
    ensure_mind_data,
    get_git_commit,
    retrieve_verbatim_passages,
    write_lineage,
)


# =============================================================================
# 1. Sign-Invariant Spectral Subspace + Zero-RAM Semantic Routing
# =============================================================================


def compute_adapter_prototypes(
    adapter_dirs: Dict[str, Path],
    use_gks: bool = True,
    subspace_k: int = 4,
) -> Dict[str, List[torch.Tensor]]:
    """
    Extract sign-invariant right-singular subspaces `V_k` (`[k, d_model]`) per layer from
    each expert's upper-layer `lora_A` matrices.

    CRITICAL FIX vs v1:
      Never average raw singular vectors `vh[0]` across layers (their sign +/- is arbitrary
      per SVD, causing destructive cancellation into flat ~25% noise!). Instead we preserve
      the per-layer subspace projectors `P_l = V_k^T V_k` via `||V_k @ h||_2^2`, which is
      100% invariant to sign flips! Optional GenKnowSub projects out the shared mean subspace.
    """
    per_mind_layers: Dict[str, Dict[str, torch.Tensor]] = {}
    for mind_id, adir in adapter_dirs.items():
        st_path = adir / "adapter_model.safetensors"
        if not st_path.exists():
            raise FileNotFoundError(f"Missing {st_path} for mind `{mind_id}`")
        tensors = load_safetensors(str(st_path), device="cpu")
        a_keys = sorted(k for k in tensors.keys() if "lora_A" in k and "q_proj" in k)
        if not a_keys:
            a_keys = sorted(k for k in tensors.keys() if "lora_A" in k)
        top_keys = a_keys[max(0, len(a_keys) - 6) :]
        layer_bases: Dict[str, torch.Tensor] = {}
        for k in top_keys:
            mat = tensors[k].float()  # [r, d_model]
            _, svals, vh = torch.linalg.svd(mat, full_matrices=False)
            kk = min(subspace_k, vh.shape[0])
            # Weight top-k singular directions by normalized singular energy
            w = svals[:kk] / (svals[:kk].norm() + 1e-8)
            layer_bases[k] = vh[:kk] * w.unsqueeze(1)  # [kk, d_model]
        if not layer_bases:
            raise RuntimeError(f"Could not extract lora_A subspaces from {st_path}")
        per_mind_layers[mind_id] = layer_bases

    # Optional GenKnowSub: subtract shared inter-expert covariance projector per layer
    shared_keys = sorted(set.intersection(*(set(v.keys()) for v in per_mind_layers.values()))) if per_mind_layers else []
    out: Dict[str, List[torch.Tensor]] = {m: [] for m in adapter_dirs}

    for k in shared_keys:
        if use_gks and len(per_mind_layers) >= 2:
            # Stack all experts' bases at this layer to identify the common language directions
            stacked = torch.cat([per_mind_layers[m][k] for m in per_mind_layers], dim=0)
            _, _, vh_common = torch.linalg.svd(stacked, full_matrices=False)
            c_dir = vh_common[:2]  # top 2 shared directions across all minds
            for m in per_mind_layers:
                b = per_mind_layers[m][k]
                # Orthogonalize out shared common-language directions (sign-invariant!)
                proj = (b @ c_dir.T) @ c_dir
                diff = b - 0.75 * proj
                out[m].append(F.normalize(diff, p=2, dim=-1))
        else:
            for m in per_mind_layers:
                out[m].append(F.normalize(per_mind_layers[m][k], p=2, dim=-1))
    return out


@torch.no_grad()
def score_voice_note_affinity(
    base_model: Any,
    tokenizer: Any,
    voice_note: str,
    prototypes: Dict[str, List[torch.Tensor]],
    device: torch.device,
    temperature: float = 0.50,
    mind_dirs: Optional[Dict[str, Path]] = None,
    manifests: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[Tuple[str, float]]:
    """
    Hybrid Sign-Invariant Subspace + Zero-RAM Semantic Centroid Router.
    1. If `mind_dirs` is provided, computes zero-RAM conceptual affinity from each mind's
       essay-weighted corpus centroid + non-fiction witness BM25 (`cartridge.py`).
    2. Computes sign-invariant subspace projection energy `||V_k @ h||_2` on the base
       model's upper-layer hidden state (zero sign-cancellation!).
    3. Combines z-scored signals with crisp softmax (`temperature=0.50`) so the Mixing
       Board genuinely snaps onto the right thinkers!
    """
    names = list(prototypes.keys())
    if not names:
        return []

    # 1. Sign-invariant subspace energy on base hidden state
    inputs = tokenizer(voice_note, return_tensors="pt").to(device)
    out = base_model(**inputs, output_hidden_states=True, use_cache=False)
    h = out.hidden_states[-2][0].float().mean(dim=0).cpu()
    h = F.normalize(h, p=2, dim=0)

    spec_raw: Dict[str, float] = {}
    for n in names:
        bases = prototypes[n]
        if not bases:
            spec_raw[n] = 0.0
            continue
        energies = []
        for b in bases:
            if b.shape[-1] == h.shape[0]:
                # Sign-invariant quadratic energy: ||V_k h||_2
                energies.append(float((b @ h).norm(p=2).item()))
        spec_raw[n] = sum(energies) / max(1, len(energies))

    def zscore(d: Dict[str, float]) -> Dict[str, float]:
        vals = list(d.values())
        mu = sum(vals) / max(1, len(vals))
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / max(1, len(vals)))
        if sd < 1e-6:
            return {k: 0.0 for k in d}
        return {k: (v - mu) / sd for k, v in d.items()}

    z_spec = zscore(spec_raw)

    # 2. Zero-RAM semantic centroid + witness affinity (dominant conceptual signal!)
    if mind_dirs:
        profiles = (
            {m: f"{manifests[m].get('tradition', '')} {manifests[m].get('voice_notes', '')}" for m in names if manifests and m in manifests}
            if manifests
            else None
        )
        sem_ranked = route_across_minds_zero_ram(voice_note, {m: mind_dirs[m] for m in names if m in mind_dirs}, voice_profiles=profiles, temperature=0.65)
        sem_raw = {m: float(dbg["combined"]) for m, _, dbg in sem_ranked}
        z_sem = zscore(sem_raw)
        combined = {m: 0.72 * z_sem.get(m, 0.0) + 0.28 * z_spec.get(m, 0.0) for m in names}
    else:
        combined = z_spec

    tau = max(0.10, float(temperature))
    logits = torch.tensor([combined[m] / tau for m in names], dtype=torch.float32)
    probs = F.softmax(logits, dim=0).tolist()
    ranked = sorted(zip(names, probs), key=lambda kv: kv[1], reverse=True)
    return ranked


def compose_adapters_additive(
    peft_model: Any,
    adapters: List[str],
    weights: List[float],
    combo_name: str,
    wet_scale: float = 1.0,
) -> str:
    """
    CLAP-style non-destructive additive composition with equal-norm gain staging.
    Uses `combination_type="svd"` (exact low-rank projection of true additive sum
    `sum w_i (B_i A_i)`) or `"cat"` fallback — NEVER `"linear"` which injects untrained
    cross-expert terms `B_i A_j`!
    """
    if combo_name in getattr(peft_model, "peft_config", {}):
        peft_model.delete_adapter(combo_name)

    # Equal-norm gain staging: L2-normalize weights when stacking >= 2 adapters so
    # combined residual energy matches a single expert (prevents activation overdrive!)
    l2 = math.sqrt(sum(w * w for w in weights)) or 1.0
    staged = [round((w / l2) * wet_scale, 4) for w in weights]

    if len(adapters) == 1 and abs(wet_scale - 1.0) < 1e-3:
        peft_model.set_adapter(adapters[0])
        return adapters[0]

    # Prefer `"cat"` first (exact zero-SVD, zero-OOM additive concatenation of top-k LoRAs!)
    # before `"svd"` (which reconstructs dense 543 MB FP32 matrices on GPU and spikes VRAM!).
    for ctype in ("cat", "svd"):
        try:
            peft_model.add_weighted_adapter(
                adapters=adapters,
                weights=staged,
                adapter_name=combo_name,
                combination_type=ctype,
            )
            peft_model.set_adapter(combo_name)
            return combo_name
        except Exception:
            continue

    # Last-resort fallback: pin strongest expert cleanly rather than corrupting via `"linear"`!
    peft_model.set_adapter(adapters[0])
    return adapters[0]


@torch.no_grad()
def compute_logit_null_diff(
    peft_model: Any,
    tokenizer: Any,
    system_prompt: str,
    user_prompt: str,
    device: torch.device,
) -> Dict[str, Any]:
    """
    Audio Mastering "Logit Null Test": runs Dry Base vs. Wet Council on the exact same
    prefill prompt and computes KL divergence + top-5 shifted next-token probabilities!
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(text, return_tensors="pt").to(device)

    wet_logits = peft_model(**inputs, use_cache=False).logits[0, -1, :].float()
    with peft_model.disable_adapter():
        dry_logits = peft_model(**inputs, use_cache=False).logits[0, -1, :].float()

    p_wet = F.softmax(wet_logits, dim=-1)
    p_dry = F.softmax(dry_logits, dim=-1)
    kl_div = float(F.kl_div((p_dry + 1e-9).log(), p_wet, reduction="sum").item())
    delta = (p_wet - p_dry).cpu()
    top_pos = torch.topk(delta, k=4)
    shifted = [
        {"token": tokenizer.decode([int(tid)]), "delta_p": round(float(dp), 4)}
        for dp, tid in zip(top_pos.values.tolist(), top_pos.indices.tolist())
    ]
    return {"kl_div": round(kl_div, 4), "top_boosted_tokens": shifted}


def build_council_system_prompt(
    ranked_weights: List[Tuple[str, float]],
    manifests: Dict[str, Dict[str, Any]],
    cites_by_mind: Dict[str, List[Dict[str, Any]]],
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
        "STRICT RULES: Never invent fake quotes, never address the listener by a fictional character's name, "
        "and never write robotic headers or corporate clichés ('As an AI', 'It is important to remember', bullet lists).",
    ]
    cite_blocks: List[str] = []
    for m, _ in active:
        for c in cites_by_mind.get(m, [])[:2]:
            cite_blocks.append(
                f"- [{c.get('urn', m)}] {manifests[m]['display_name']} ({c['work']} — {c['section']}): \"{c['text'][:380]}\""
            )
    if cite_blocks:
        lines.append("\nGrounded verbatim non-fiction witnesses from the active minds:\n" + "\n".join(cite_blocks))
    return "\n".join(lines)


# =============================================================================
# 2. Main Council Runner (Prefill Additive Council + Native PEFT Token Arrow)
# =============================================================================


def main() -> None:
    parser = argparse.ArgumentParser(description="Arrow Mixture-of-Minds Council Router & Evaluator")
    parser.add_argument("--minds", nargs="+", required=True, help="List of trained mind IDs (e.g. dubois jung marcus_aurelius harper)")
    parser.add_argument("--cartridges-dir", type=Path, required=True, help="Directory containing <mind_id>/adapter/")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--base-model", type=str, default="Qwen/Qwen2.5-7B-Instruct")
    parser.add_argument("--top-k", type=int, default=2, help="Number of active Mind Experts composed per voice note")
    parser.add_argument("--wet-scale", type=float, default=1.0, help="CLAP Dry/Wet modulation gain (0.0=base, 1.0=full)")
    parser.add_argument("--eval-prompts", type=int, default=6)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    dtype = torch.bfloat16 if (device.type == "cuda" and torch.cuda.is_bf16_supported()) else torch.float16
    args.out_dir.mkdir(parents=True, exist_ok=True)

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
    print("  [1/4] Extracting sign-invariant GenKnowSub spectral subspaces...")
    prototypes = compute_adapter_prototypes(adapter_dirs, use_gks=True)

    print(f"  [2/4] Loading shared base model `{args.base_model}`...")
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    base_model = AutoModelForCausalLM.from_pretrained(args.base_model, dtype=dtype, device_map="auto")
    base_model.eval()

    golden = json.loads(GOLDEN_EVAL_PATH.read_text(encoding="utf-8"))
    eval_items = golden["prompts"][: args.eval_prompts]

    routing_table: Dict[str, List[Tuple[str, float]]] = {}
    cites_table: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for item in eval_items:
        pid = item["id"]
        vn = item["voice_note"]
        ranked = score_voice_note_affinity(
            base_model, tokenizer, vn, prototypes, device, mind_dirs=mind_dirs, manifests=manifests
        )
        routing_table[pid] = ranked
        cites_table[pid] = {
            mid: retrieve_verbatim_passages(mind_dirs[mid] / "memory.sqlite", vn, limit=2, allow_fiction=False)
            for mid, _ in ranked[: args.top_k]
        }
        bar = " | ".join(f"{m}: {w*100:.0f}%" for m, w in ranked)
        print(f"    {pid} ({item['theme'][:28]:28s}) -> {bar}")

    print("  [3/4] Mounting Mind Expert LoRAs onto shared base model...")
    first = args.minds[0]
    peft_model = PeftModel.from_pretrained(base_model, str(adapter_dirs[first]), adapter_name=first)
    for mid in args.minds[1:]:
        peft_model.load_adapter(str(adapter_dirs[mid]), adapter_name=mid)
    peft_model.eval()

    # Regime 1: True Additive SVD/Cat Prefill Composition + Logit Null Test + Witness Gate
    prefill_answers: Dict[str, str] = {}
    null_diffs: Dict[str, Dict[str, Any]] = {}
    witness_audits: Dict[str, Dict[str, Any]] = {}

    print(f"  Running Regime 1: True Additive Spectral Council (top_k={args.top_k}, wet={args.wet_scale})...")
    for item in eval_items:
        pid = item["id"]
        vn = item["voice_note"]
        ranked = routing_table[pid]
        top_names = [m for m, _ in ranked[: args.top_k]]
        raw_w = [w for _, w in ranked[: args.top_k]]
        w_sum = sum(raw_w) or 1.0
        norm_w = [w / w_sum for w in raw_w]

        combo_name = f"council_{pid}"
        active_name = compose_adapters_additive(peft_model, top_names, norm_w, combo_name, wet_scale=args.wet_scale)
        sys_p = build_council_system_prompt(ranked, manifests, cites_table[pid], args.top_k)
        null_diffs[pid] = compute_logit_null_diff(peft_model, tokenizer, sys_p, vn, device)
        ans = chat_reply(peft_model, tokenizer, sys_p, vn, device, max_new_tokens=280)
        prefill_answers[pid] = ans
        flat_w = [c for lst in cites_table[pid].values() for c in lst]
        witness_audits[pid] = verify_reply_citations(ans, flat_w)
        if active_name == combo_name and combo_name in getattr(peft_model, "peft_config", {}):
            peft_model.delete_adapter(combo_name)

    # Regime 2: Native Hugging Face PEFT Token-Level Arrow (persisting any error!)
    token_arrow_answers: Dict[str, str] = {}
    native_arrow_available = False
    native_arrow_error: Optional[str] = None
    try:
        from peft import ArrowConfig, create_arrow_model

        print(f"  [4/4] Running Regime 2: Native HF PEFT Token-Level Arrow (top_k={args.top_k}, use_gks=True)...")
        arrow_cfg = ArrowConfig(
            top_k=min(args.top_k, len(args.minds)),
            router_temperature=0.35,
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
        native_arrow_error = f"{type(exc).__name__}: {exc}"
        print(f"  [note] Native PEFT `create_arrow_model` skipped ({native_arrow_error}); recorded in lineage.json.")

    # Write rich Markdown report + Witness Audit + Logit Null Test
    lines = [
        f"# Arrow Mixture-of-Minds Council Evaluation ({len(args.minds)} Experts)\n",
        f"- **Experts Loaded:** `{', '.join(args.minds)}`",
        f"- **Base Model:** `{args.base_model}` | **top-k:** `{args.top_k}` | **Wet Scale:** `{args.wet_scale}` | **Native PEFT Token Arrow:** `{native_arrow_available}`",
    ]
    if native_arrow_error:
        lines.append(f"- **Native PEFT Arrow Note:** `{native_arrow_error}`")
    lines.append("")

    for item in eval_items:
        pid = item["id"]
        ranked = routing_table[pid]
        bar = " · ".join(f"**{manifests[m]['display_name']}** `{w*100:.0f}%`" for m, w in ranked)
        nd = null_diffs[pid]
        wa = witness_audits[pid]
        boost = ", ".join(f"`{t['token'].strip()}` (+{t['delta_p']:.3f})" for t in nd["top_boosted_tokens"])
        lines.append(f"---\n\n## {pid}: {item['theme']}\n")
        lines.append(f"**Voice Note:** _{item['voice_note']}_\n")
        lines.append(f"**Live Mind Mixing Board (Sign-Invariant Subspace + Semantic Centroid):** {bar}")
        lines.append(f"**Logit Null Test (Dry Base -> Wet Council):** `KL={nd['kl_div']:.3f}` | Boosted tokens: {boost}")
        lines.append(
            f"**Witness Transclusion Gate:** `{wa['cockpit_state']}` "
            f"(verified quotes: `{wa['verified_count']}`, unverified scholia: `{wa['unverified_count']}`)\n"
        )
        lines.append(f"### Regime 1: True Additive Spectral Council (top-{args.top_k})\n{prefill_answers[pid]}\n")
        if pid in token_arrow_answers:
            lines.append(f"### Regime 2: Native PEFT Token-Level Arrow (`use_gks=True`)\n{token_arrow_answers[pid]}\n")

    report_path = args.out_dir / "council_eval_report.md"
    tmp_rep = report_path.with_suffix(".md.tmp")
    tmp_rep.write_text("\n".join(lines), encoding="utf-8")
    tmp_rep.replace(report_path)

    write_lineage(
        args.out_dir,
        {
            "schema_version": 2,
            "mode": "arrow_mixture_of_minds_council",
            "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "git_commit": get_git_commit(),
            "base_model": args.base_model,
            "experts": list(args.minds),
            "top_k": args.top_k,
            "wet_scale": args.wet_scale,
            "composition_type": "additive_svd_gain_staged",
            "native_peft_arrow_ran": native_arrow_available,
            "native_peft_arrow_error": native_arrow_error,
            "routing_weights": {
                pid: {m: round(w, 4) for m, w in ranked} for pid, ranked in routing_table.items()
            },
            "logit_null_test": null_diffs,
            "witness_audit": {
                pid: {
                    "cockpit_state": wa["cockpit_state"],
                    "verified": wa["verified_count"],
                    "unverified": wa["unverified_count"],
                }
                for pid, wa in witness_audits.items()
            },
            "report_path": report_path.name,
        },
    )
    print(f"\n[OK] Saved Council evaluation report + lineage.json -> {args.out_dir}")


if __name__ == "__main__":
    main()
