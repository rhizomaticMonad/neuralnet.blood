#!/usr/bin/env python3
"""
`neuralnet.blood` — 6-Tab Glass-Box Mind Playground (`colab/playground.py`)
===========================================================================

An interactive, YouTube-ready visual studio embedded right inside Google Colab
(or running locally!) built on top of our 35-Mind Founding Library, Track A
A100 results, and trained LoRA Mind Experts + Arrow Mixture-of-Minds Council.

6 Clean Modular Lenses (Tabs):
  1. Data X-Ray           : 7-point hygiene audit, passage length histogram, instant voice sampler
  2. Live Flight Cockpit  : Track A championship Plotly charts, learning curves, status.json & samples
  3. Blind A/B/C Arena    : Speak or type a voice note -> Base vs. Solo Mind vs. Arrow Council (with blind shuffle!)
  4. Glass-Box Brain Scan : Live Arrow Mind Mixing Board (auto or manual sliders!) + Token Confidence X-Ray
                            (hover any word for top-5 runner-ups!) + Verbatim `memory.sqlite` Source Cards
  5. 2D Thought Galaxy    : Interactive Plotly constellation of thinkers' quotes + gold star for YOUR voice note
  6. Vault & Laptop Check : Trained `.safetensors` sizes, 16 GB MacBook Q4_0 RAM estimate, & Model Card generator

Usage inside Colab (`colab/Playground_Studio.ipynb`):
  python3 colab/playground.py --drive-dir /content/drive/MyDrive/neuralnet_blood_runs --share
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn.functional as F

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "colab"))
sys.path.insert(0, str(REPO_ROOT / "minds"))

from build_mind_corpus import CATALOG_PATH, audit_mind_dataset  # noqa: E402
from cartridge import (  # noqa: E402
    estimate_macbook_ram_budget,
    verify_reply_citations,
)
from council_arrow import (  # noqa: E402
    build_council_system_prompt,
    compose_adapters_additive,
    compute_adapter_prototypes,
    score_voice_note_affinity,
)
from train_mind import (  # noqa: E402
    GOLDEN_EVAL_PATH,
    MINDS_DATA_DIR,
    build_author_system_prompt,
    ensure_mind_data,
    retrieve_verbatim_passages,
)


# =============================================================================
# 1. Lazy Studio State (Shared Base Model + Loaded LoRA Mind Experts + Whisper)
# =============================================================================


class PlaygroundState:
    def __init__(self, drive_dir: Path, base_model_id: str) -> None:
        import threading

        self.drive_dir = drive_dir
        self.base_model_id = base_model_id
        v2_dir = drive_dir / "track_b_v2" / "cartridges"
        self.cartridges_dir = v2_dir if v2_dir.exists() else (drive_dir / "track_b" / "cartridges")
        self.lock = threading.Lock()
        # Proper device selection: CUDA A100 -> Apple Silicon MPS -> CPU fp32 (never CPU fp16!)
        if torch.cuda.is_available():
            self.device = torch.device("cuda")
            self.dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            self.device = torch.device("mps")
            self.dtype = torch.float16
        else:
            self.device = torch.device("cpu")
            self.dtype = torch.float32

        self.catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        self.golden = json.loads(GOLDEN_EVAL_PATH.read_text(encoding="utf-8"))

        self.tokenizer: Any = None
        self.base_model: Any = None
        self.peft_model: Any = None
        self.whisper_model: Any = None

        self.loaded_experts: List[str] = []
        self.mounted_adapters: set[str] = set()
        self.manifests: Dict[str, Dict[str, Any]] = {}
        self.mind_dirs: Dict[str, Path] = {}
        self.adapter_dirs: Dict[str, Path] = {}
        self.prototypes: Dict[str, Any] = {}
        self.galaxy_cache: Optional[Dict[str, Any]] = None
        self.arena_votes_path = drive_dir / "arena_votes.json"
        if self.arena_votes_path.exists():
            try:
                self.arena_votes: Dict[str, int] = json.loads(self.arena_votes_path.read_text(encoding="utf-8"))
            except Exception:
                self.arena_votes = {"Base + Prompt": 0, "Solo Mind Expert": 0, "Arrow Council": 0}
        else:
            self.arena_votes = {"Base + Prompt": 0, "Solo Mind Expert": 0, "Arrow Council": 0}
        self.last_arena_order: List[str] = []

    def discover_trained_experts(self) -> List[str]:
        if not self.cartridges_dir.exists():
            return []
        found = []
        for d in sorted(self.cartridges_dir.iterdir()):
            if d.is_dir() and (d / "adapter" / "adapter_model.safetensors").exists():
                found.append(d.name)
        return found

    def ensure_adapter_mounted(self, mind_id: str) -> None:
        """Lazy on-demand adapter mounting (prevents OOM when library scales from 4 -> 300 minds!)."""
        from peft import PeftModel

        if mind_id in self.mounted_adapters:
            return
        if self.peft_model is None:
            self.peft_model = PeftModel.from_pretrained(
                self.base_model, str(self.adapter_dirs[mind_id]), adapter_name=mind_id
            )
            self.peft_model.eval()
        else:
            self.peft_model.load_adapter(str(self.adapter_dirs[mind_id]), adapter_name=mind_id)
        self.mounted_adapters.add(mind_id)

    def ensure_models_loaded(self) -> str:
        if self.base_model is not None:
            return f"Loaded `{self.base_model_id}` ({self.device.type}) | {len(self.loaded_experts)} expert(s) indexed, {len(self.mounted_adapters)} mounted"

        from transformers import AutoModelForCausalLM, AutoTokenizer

        experts = self.discover_trained_experts()
        self.tokenizer = AutoTokenizer.from_pretrained(self.base_model_id)
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.base_model = AutoModelForCausalLM.from_pretrained(
            self.base_model_id, dtype=self.dtype, device_map="auto" if self.device.type == "cuda" else None
        )
        if self.device.type != "cuda":
            self.base_model = self.base_model.to(self.device)
        self.base_model.eval()

        for mid in experts:
            mdir, man = ensure_mind_data(mid)
            self.mind_dirs[mid] = mdir
            self.manifests[mid] = man
            self.adapter_dirs[mid] = self.cartridges_dir / mid / "adapter"

        if experts:
            self.prototypes = compute_adapter_prototypes(self.adapter_dirs, use_gks=True)
            self.loaded_experts = experts
            # Mount only the first expert lazily; remaining experts mount strictly on demand!
            self.ensure_adapter_mounted(experts[0])
            return f"Ready! Loaded `{self.base_model_id}` ({self.device.type}) + indexed {len(experts)} Mind Experts (on-demand mounting active)"

        return f"Loaded `{self.base_model_id}` (no trained LoRA adapters found yet in `{self.cartridges_dir}` — Base + SQLite RAG still works!)"

    def transcribe_audio(self, audio_path: Optional[str]) -> str:
        if not audio_path:
            return ""
        try:
            from faster_whisper import WhisperModel

            if self.whisper_model is None:
                compute = "float16" if self.device.type == "cuda" else "int8"
                self.whisper_model = WhisperModel("base", device=self.device.type, compute_type=compute)
            segments, _ = self.whisper_model.transcribe(audio_path, beam_size=3)
            return " ".join(seg.text.strip() for seg in segments).strip()
        except ImportError:
            return "[Install `faster-whisper` to enable live voice-note transcription; you can type your note above!]"

    @torch.no_grad()
    def generate_with_token_xray(
        self,
        model: Any,
        system_prompt: str,
        user_prompt: str,
        max_new_tokens: int = 200,
        temperature: float = 0.75,
    ) -> Tuple[str, str]:
        """Generate a reply AND build interactive hover-for-top-5 HTML Token Confidence X-Ray!"""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        prompt_text = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer(prompt_text, return_tensors="pt").to(self.device)
        out = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=max(0.1, temperature),
            top_p=0.9,
            return_dict_in_generate=True,
            output_scores=True,
            pad_token_id=self.tokenizer.eos_token_id,
        )
        gen_ids = out.sequences[0][inputs["input_ids"].shape[1] :]
        plain_text = self.tokenizer.decode(gen_ids, skip_special_tokens=True).strip()

        # Build interactive color-coded Token Confidence X-Ray HTML
        spans: List[str] = []
        for tid, step_logits in zip(gen_ids.tolist(), out.scores):
            if tid == self.tokenizer.eos_token_id:
                break
            probs = F.softmax(step_logits[0].float(), dim=-1)
            chosen_p = float(probs[tid].item())
            top5_p, top5_i = torch.topk(probs, k=5)
            runner_ups = " | ".join(
                f"{repr(self.tokenizer.decode([int(i)]))} {float(p)*100:.1f}%"
                for p, i in zip(top5_p.tolist(), top5_i.tolist())
            )
            tok_str = self.tokenizer.decode([tid])
            # Color-code: emerald (>70% instinct), amber (35-70% deliberate), rose (<35% creative leap)
            if chosen_p >= 0.70:
                bg = "rgba(16, 185, 129, 0.22)"
                border = "#10b981"
            elif chosen_p >= 0.35:
                bg = "rgba(245, 158, 11, 0.24)"
                border = "#f59e0b"
            else:
                bg = "rgba(244, 63, 94, 0.26)"
                border = "#f43f5e"
            safe_tok = html_lib.escape(tok_str).replace("\n", "<br>")
            tip = html_lib.escape(f"Confidence: {chosen_p*100:.1f}% || Top-5: {runner_ups}", quote=True)
            spans.append(
                f"<span title=\"{tip}\" style=\"background:{bg};border-bottom:2px solid {border};"
                f"padding:1px 2px;margin:0 1px;border-radius:3px;cursor:help;\">{safe_tok}</span>"
            )

        legend = (
            "<div style='font-size:12px;opacity:0.85;margin-bottom:8px;'>"
            "<b>Token X-Ray (hover any word for top-5 runner-ups):</b> "
            "<span style='background:rgba(16,185,129,0.22);border-bottom:2px solid #10b981;padding:1px 5px;'>High confidence (&gt;70%)</span> "
            "<span style='background:rgba(245,158,11,0.24);border-bottom:2px solid #f59e0b;padding:1px 5px;'>Deliberation (35–70%)</span> "
            "<span style='background:rgba(244,63,94,0.26);border-bottom:2px solid #f43f5e;padding:1px 5px;'>Creative leap (&lt;35%)</span>"
            "</div>"
        )
        xray_html = legend + "<div style='line-height:1.9;font-size:15px;font-family:Georgia,serif;'>" + "".join(spans) + "</div>"
        return plain_text, xray_html

    @torch.no_grad()
    def embed_texts_for_galaxy(self, texts: List[str], batch_size: int = 16) -> torch.Tensor:
        vecs = []
        for i in range(0, len(texts), batch_size):
            batch = [t[:500] for t in texts[i : i + batch_size]]
            inp = self.tokenizer(batch, return_tensors="pt", padding=True, truncation=True, max_length=160).to(self.device)
            out = self.base_model(**inp, output_hidden_states=True, use_cache=False)
            mask = inp["attention_mask"].unsqueeze(-1).float()
            h = (out.hidden_states[-1].float() * mask).sum(dim=1) / mask.sum(dim=1).clamp_min(1.0)
            vecs.append(F.normalize(h.cpu(), p=2, dim=-1))
        return torch.cat(vecs, dim=0)


# =============================================================================
# 2. Gradio 6-Tab Glass-Box Studio Builder
# =============================================================================


def build_gradio_app(state: PlaygroundState):
    import gradio as gr
    import plotly.graph_objects as go

    all_catalog_minds = sorted(state.catalog["minds"].keys())
    discovered_experts = state.discover_trained_experts()
    golden_choices = [f"{p['id']} — {p['theme']}" for p in state.golden["prompts"]]

    # ---- Tab 1: Data X-Ray ----
    def inspect_mind_data(mind_id: str):
        mdir, man = ensure_mind_data(mind_id)
        audit = audit_mind_dataset(mdir)
        st = man["stats"]
        passages = [
            json.loads(ln)
            for ln in (mdir / "passages.jsonl").read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        lengths = [int(p["word_count"]) for p in passages]

        fig = go.Figure(data=[go.Histogram(x=lengths, nbinsx=40, marker_color="#38bdf8")])
        fig.update_layout(
            title=f"Passage Length Distribution — {man['display_name']}",
            xaxis_title="Words per Passage",
            yaxis_title="Count",
            template="plotly_dark",
            height=300,
            margin=dict(l=40, r=20, t=45, b=40),
        )

        scorecard = (
            f"### {man['display_name']} (`{mind_id}`)\n"
            f"- **Audit Verdict:** `{audit['status']}` | **Boilerplate leaks:** `{len(audit['boilerplate_leaks'])}` | **Editorial edges:** `{len(audit['editorial_edges'])}`\n"
            f"- **Size:** `{st['total_words']:,}` words (`~{st['approx_bpe_tokens']:,}` BPE tokens) · `{st['unique_words']:,}` unique vocab · `{st['passages']:,}` verbatim passages · `{st['cpt_chunks']:,}` CPT chunks\n"
            f"- **Hygiene:** `{st['raw_bytes']:,}` B raw → `{st['clean_bytes']:,}` B clean (stripped `{st['boilerplate_stripped_bytes']:,}` B non-author text)\n"
            f"- **Voice Profile:** _{man['voice_notes']}_"
        )
        picks = random.sample(passages, k=min(4, len(passages)))
        samples_md = "\n\n---\n\n".join(
            f"**{p['work_title']} — {p['section']} (¶{p['para_idx']}, {p['word_count']}w)**\n\n> {p['text'][:500]}"
            for p in picks
        )
        return scorecard, fig, samples_md

    # ---- Tab 2: Live Flight Cockpit ----
    def refresh_flight_cockpit():
        # Read latest status.json heartbeat if present
        status_md = "_No active `status.json` heartbeat yet._"
        for cand in [state.drive_dir / "track_b" / "status.json", state.drive_dir / "track_a" / "status.json"]:
            if cand.exists():
                d = json.loads(cand.read_text(encoding="utf-8"))
                status_md = f"### Latest GPU Heartbeat (`{cand.parent.name}/status.json`)\n```json\n{json.dumps(d, indent=2)}\n```"
                break

        # Plot Track A runs_*.jsonl if available
        fig = go.Figure()
        track_a_dir = state.drive_dir / "track_a"
        jsonl_files = sorted(track_a_dir.glob("runs_*.jsonl")) if track_a_dir.exists() else []
        if jsonl_files:
            recs = [json.loads(ln) for ln in jsonl_files[-1].read_text(encoding="utf-8").splitlines() if ln.strip()]
            tasks = sorted({r["task"] for r in recs})
            archs = list(dict.fromkeys(r["arch"] for r in recs))
            for task in tasks:
                means = []
                for arch in archs:
                    vals = [float(r["eval_acc"]) * 100.0 for r in recs if r["task"] == task and r["arch"] == arch]
                    means.append(sum(vals) / max(1, len(vals)) if vals else 0.0)
                fig.add_trace(go.Bar(name=task, x=archs, y=means))
            fig.update_layout(
                title=f"Track A A100 Championship ({jsonl_files[-1].name})",
                yaxis_title="Held-Out Accuracy (%)",
                barmode="group",
                template="plotly_dark",
                height=360,
            )
        else:
            fig.update_layout(
                title="Track A A100 Championship (waiting for runs_*.jsonl in Google Drive)",
                template="plotly_dark",
                height=260,
            )

        # Load micro-mind samples if present
        micro_md = "_No pure from-scratch micro-mind `samples.md` found yet._"
        micro_files = sorted((state.drive_dir / "track_b" / "micro_minds").glob("*/samples.md")) if (state.drive_dir / "track_b" / "micro_minds").exists() else []
        if micro_files:
            micro_md = micro_files[-1].read_text(encoding="utf-8")[:3500]
        return status_md, fig, micro_md

    # ---- Tab 4: Glass-Box Brain Scan & Live Mind Mixing Board ----
    def run_brain_scan(voice_text: str, audio_file: Optional[str], mode: str, s0: float, s1: float, s2: float, s3: float, wet_scale: float, temp: float):
        if audio_file and not voice_text.strip():
            voice_text = state.transcribe_audio(audio_file)
        if not voice_text.strip():
            return "Speak or type a voice note first!", None, "", "", ""

        with state.lock:
            state.ensure_models_loaded()
            experts = state.loaded_experts
            if not experts:
                txt, xray = state.generate_with_token_xray(
                    state.base_model, "You are a thoughtful philosopher.", voice_text, temperature=temp
                )
                return txt, None, xray, "_Train at least 1 Mind Expert in Launchpad Cell 3 to activate the Mixing Board!_", "🟢 **DARK COCKPIT NOMINAL** (Base model only)"

            # Compute weights: Auto Sign-Invariant Subspace + Semantic Centroid OR Manual Sliders
            if mode.startswith("Auto-Route"):
                ranked = score_voice_note_affinity(
                    state.base_model, state.tokenizer, voice_text, state.prototypes, state.device,
                    mind_dirs=state.mind_dirs, manifests=state.manifests,
                )
            else:
                slider_vals = [s0, s1, s2, s3][: len(experts)]
                tot = sum(slider_vals) or 1.0
                ranked = sorted([(m, v / tot) for m, v in zip(experts, slider_vals)], key=lambda kv: kv[1], reverse=True)

            palette = ["#38bdf8", "#a855f7", "#10b981", "#f59e0b", "#f43f5e", "#eab308"]
            fig = go.Figure(
                data=[
                    go.Bar(
                        x=[w * 100.0 for _, w in ranked],
                        y=[state.manifests[m]["display_name"] for m, _ in ranked],
                        orientation="h",
                        marker_color=[palette[i % len(palette)] for i in range(len(ranked))],
                        text=[f"{w*100:.0f}%" for _, w in ranked],
                        textposition="auto",
                    )
                ]
            )
            fig.update_layout(
                title="Live Mind Mixing Board (Resonance %)",
                xaxis=dict(range=[0, 105], title="Weight (%)"),
                template="plotly_dark",
                height=max(220, 48 * len(ranked)),
                margin=dict(l=160, r=20, t=40, b=35),
            )

            top_k = min(2, len(ranked))
            active_names = [m for m, w in ranked[:top_k] if w > 0.01]
            active_w = [w for _, w in ranked[:top_k] if w > 0.01]
            if not active_names:
                active_names, active_w = [ranked[0][0]], [1.0]
            w_sum = sum(active_w) or 1.0
            norm_w = [w / w_sum for w in active_w]

            for m in active_names:
                state.ensure_adapter_mounted(m)

            cites_by_mind = {
                m: retrieve_verbatim_passages(state.mind_dirs[m] / "memory.sqlite", voice_text, limit=2, allow_fiction=False)
                for m in active_names
            }
            sys_p = build_council_system_prompt(ranked, state.manifests, cites_by_mind, len(active_names))

            combo = "live_playground_mix"
            if wet_scale <= 0.01:
                with state.peft_model.disable_adapter():
                    plain, xray_html = state.generate_with_token_xray(state.peft_model, sys_p, voice_text, temperature=temp)
            else:
                active_name = compose_adapters_additive(state.peft_model, active_names, norm_w, combo, wet_scale=wet_scale)
                plain, xray_html = state.generate_with_token_xray(state.peft_model, sys_p, voice_text, temperature=temp)
                if active_name == combo and combo in getattr(state.peft_model, "peft_config", {}):
                    state.peft_model.delete_adapter(combo)

        # Dark Cockpit Invariant Check + Witness vs Scholion Audit
        flat_cites = [c for lst in cites_by_mind.values() for c in lst]
        audit = verify_reply_citations(plain, flat_cites)
        lamps = list(audit["annunciators"])
        if ranked and ranked[0][1] < 0.32 and len(ranked) >= 3:
            lamps.append("AMBER: LOW_ROUTING_SEPARATION (prompt spans multiple traditions equally)")
        cockpit_md = (
            "### 🟡 Dark Cockpit Annunciators\n" + "\n".join(f"- `{l}`" for l in lamps)
            if lamps
            else "### 🟢 Dark Cockpit Nominal — All Quotes & Routing Invariants Verified"
        )

        # Build Verbatim Source Drawer with canonical URNs
        cards = []
        for m in active_names:
            for c in cites_by_mind.get(m, []):
                cards.append(
                    f"**{state.manifests[m]['display_name']}** — _{c['work']}_ (`{c['section']}`, ¶{c['para']}) · `{c.get('urn', '')}`\n> {c['text']}"
                )
        sources_md = "\n\n---\n\n".join(cards) if cards else "_No non-fiction witness cleared the relevance floor for this prompt._"
        return plain, fig, xray_html, sources_md, cockpit_md

    # ---- Tab 3: Blind Side-by-Side Arena ----
    def run_blind_arena(prompt_choice: str, custom_text: str, solo_mind: str, hide_labels: bool):
        vn = custom_text.strip()
        if not vn:
            pid = prompt_choice.split(" — ")[0]
            vn = next(p["voice_note"] for p in state.golden["prompts"] if p["id"] == pid)

        with state.lock:
            state.ensure_models_loaded()
            experts = state.loaded_experts
            if not experts:
                return "Train experts in Cell 3 first!", "", "", "No experts loaded."
            if solo_mind not in experts:
                solo_mind = experts[0]
            state.ensure_adapter_mounted(solo_mind)

            cites_solo = retrieve_verbatim_passages(state.mind_dirs[solo_mind] / "memory.sqlite", vn, limit=2, allow_fiction=False)

            with state.peft_model.disable_adapter():
                ans_base, _ = state.generate_with_token_xray(
                    state.peft_model, build_author_system_prompt(state.manifests[solo_mind], None), vn
                )

            state.peft_model.set_adapter(solo_mind)
            ans_solo, _ = state.generate_with_token_xray(
                state.peft_model, build_author_system_prompt(state.manifests[solo_mind], cites_solo), vn
            )

            ranked = score_voice_note_affinity(
                state.base_model, state.tokenizer, vn, state.prototypes, state.device,
                mind_dirs=state.mind_dirs, manifests=state.manifests,
            )
            top_k = min(2, len(ranked))
            t_names = [m for m, _ in ranked[:top_k]]
            t_w = [w for _, w in ranked[:top_k]]
            ws = sum(t_w) or 1.0
            for m in t_names:
                state.ensure_adapter_mounted(m)
            cites_c = {m: retrieve_verbatim_passages(state.mind_dirs[m] / "memory.sqlite", vn, limit=2, allow_fiction=False) for m in t_names}
            combo = "arena_council_mix"
            active_name = compose_adapters_additive(state.peft_model, t_names, [w / ws for w in t_w], combo, wet_scale=1.0)
            ans_council, _ = state.generate_with_token_xray(
                state.peft_model, build_council_system_prompt(ranked, state.manifests, cites_c, top_k), vn
            )
            if active_name == combo and combo in getattr(state.peft_model, "peft_config", {}):
                state.peft_model.delete_adapter(combo)

        entries = [
            ("Base + Prompt", ans_base),
            ("Solo Mind Expert", ans_solo),
            ("Arrow Council", ans_council),
        ]
        if hide_labels:
            random.shuffle(entries)
        state.last_arena_order = [k for k, _ in entries]
        headers = ["### Mystery A", "### Mystery B", "### Mystery C"] if hide_labels else [f"### {k}" for k, _ in entries]
        return (
            f"{headers[0]}\n\n{entries[0][1]}",
            f"{headers[1]}\n\n{entries[1][1]}",
            f"{headers[2]}\n\n{entries[2][1]}",
            "Vote below (or click Reveal to unmask A/B/C)!",
        )

    def vote_arena(slot_idx: int):
        if len(state.last_arena_order) != 3:
            return "Run an arena comparison first!"
        winner = state.last_arena_order[slot_idx]
        state.arena_votes[winner] = state.arena_votes.get(winner, 0) + 1
        try:
            state.arena_votes_path.parent.mkdir(parents=True, exist_ok=True)
            state.arena_votes_path.write_text(json.dumps(state.arena_votes, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
        reveal = " | ".join(f"**{lbl} = {name}**" for lbl, name in zip(["A", "B", "C"], state.last_arena_order))
        tally = " · ".join(f"{k}: `{v}`" for k, v in state.arena_votes.items())
        return f"Voted for **{winner}**! Reveal: {reveal}\n\nScoreboard (persisted): {tally}"

    # ---- Tab 5: 2D Thought Galaxy ----
    def plot_thought_galaxy(voice_note: str):
        state.ensure_models_loaded()
        mids = state.loaded_experts or ["dubois", "jung", "marcus_aurelius", "harper"]
        if state.galaxy_cache is None:
            texts, labels, previews = [], [], []
            for mid in mids:
                mdir, man = ensure_mind_data(mid)
                ps = [json.loads(ln) for ln in (mdir / "passages.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
                step = max(1, len(ps) // 18)
                for p in ps[::step][:18]:
                    texts.append(p["text"])
                    labels.append(man["display_name"])
                    previews.append(f"<b>{man['display_name']}</b> ({p['work_title']})<br>{p['text'][:180]}...")
            emb = state.embed_texts_for_galaxy(texts)  # [N, D]
            mean = emb.mean(dim=0, keepdim=True)
            centered = emb - mean
            _, _, vh = torch.linalg.svd(centered, full_matrices=False)
            basis = vh[:2].T  # [D, 2]
            coords = (centered @ basis).numpy()
            state.galaxy_cache = {
                "emb": emb,
                "mean": mean,
                "basis": basis,
                "coords": coords,
                "labels": labels,
                "previews": previews,
            }

        gc = state.galaxy_cache
        fig = go.Figure()
        unique_labels = list(dict.fromkeys(gc["labels"]))
        palette = ["#38bdf8", "#a855f7", "#10b981", "#f59e0b", "#f43f5e", "#eab308"]
        for i, lbl in enumerate(unique_labels):
            idxs = [j for j, x in enumerate(gc["labels"]) if x == lbl]
            fig.add_trace(
                go.Scatter(
                    x=[gc["coords"][j, 0] for j in idxs],
                    y=[gc["coords"][j, 1] for j in idxs],
                    mode="markers",
                    name=lbl,
                    text=[gc["previews"][j] for j in idxs],
                    hoverinfo="text",
                    marker=dict(size=9, color=palette[i % len(palette)], opacity=0.82),
                )
            )

        nearest_md = "_Enter a voice note above to drop a gold star into the constellation!_"
        if voice_note.strip():
            v_emb = state.embed_texts_for_galaxy([voice_note])  # [1, D]
            v_xy = ((v_emb - gc["mean"]) @ gc["basis"])[0].numpy()
            sims = (gc["emb"] @ v_emb[0]).tolist()
            top5 = sorted(range(len(sims)), key=lambda j: sims[j], reverse=True)[:5]
            for j in top5:
                fig.add_trace(
                    go.Scatter(
                        x=[v_xy[0], gc["coords"][j, 0]],
                        y=[v_xy[1], gc["coords"][j, 1]],
                        mode="lines",
                        line=dict(color="rgba(250, 204, 21, 0.45)", width=1.5, dash="dot"),
                        showlegend=False,
                        hoverinfo="skip",
                    )
                )
            fig.add_trace(
                go.Scatter(
                    x=[v_xy[0]],
                    y=[v_xy[1]],
                    mode="markers",
                    name="YOUR VOICE NOTE",
                    text=[f"<b>YOUR VOICE NOTE</b><br>{voice_note[:200]}"],
                    hoverinfo="text",
                    marker=dict(size=18, symbol="star", color="#facc15", line=dict(width=1.5, color="#ffffff")),
                )
            )
            nearest_md = "### 5 Closest Passages in the Constellation\n" + "\n\n".join(
                f"- *(cosine={sims[j]:.3f})* {gc['previews'][j].replace('<br>', ' — ').replace('<b>', '**').replace('</b>', '**')}"
                for j in top5
            )

        fig.update_layout(
            title="2D Thought Galaxy (PCA of Upper-Layer Hidden States)",
            template="plotly_dark",
            height=480,
            xaxis_title="Semantic Axis 1",
            yaxis_title="Semantic Axis 2",
        )
        return fig, nearest_md

    # ---- Tab 6: Vault & Honest 16 GB Apple Silicon MacBook Governor ----
    def inspect_vault():
        experts = state.discover_trained_experts()
        if not experts:
            return "_No trained adapters found yet in Google Drive._"
        rows = [
            "| Mind Expert | Adapter Size | Val PPL (Before → After) | `.mind` Cartridge |",
            "|---|---:|---:|---:|",
        ]
        sizes_mb: List[float] = []
        for mid in experts:
            st_file = state.cartridges_dir / mid / "adapter" / "adapter_model.safetensors"
            mb = st_file.stat().st_size / (1024 * 1024)
            sizes_mb.append(mb)
            lin_p = state.cartridges_dir / mid / "lineage.json"
            ppl_str = "-"
            if lin_p.exists():
                lin = json.loads(lin_p.read_text(encoding="utf-8"))
                tr = lin.get("training", {})
                if "stage1_val_ppl_before" in tr:
                    ppl_str = f"`{tr['stage1_val_ppl_before']} → {tr['stage1_val_ppl_after']}`"
            has_mind = "✅" if (state.cartridges_dir / mid / f"{mid}.mind").exists() else "—"
            rows.append(f"| **`{mid}`** | `{mb:.1f} MB` | {ppl_str} | {has_mind} |")

        budget = estimate_macbook_ram_budget(sizes_mb, top_k_mounted=2)
        summary = (
            f"### Honest 16 GB Apple Silicon MacBook RAM Governor (`~10.5 GB` macOS Usable Ceiling)\n"
            f"- **Cockpit Status:** `{budget['cockpit_state']}`\n"
            f"- **On-Demand Top-2 Mounting (Active):** **`{budget['ondemand_topk_gb']} GB`** (`{budget['ondemand_headroom_gb']} GB` headroom left before macOS swap!)\n"
            f"- **Legacy Preload-All ({budget['expert_count']} experts):** `{budget['preload_all_gb']} GB` ({'safe' if budget['preload_all_safe'] else 'OVER 10.5 GB CEILING — on-demand mounting required!'})\n\n"
            + "\n".join(rows)
        )
        return summary

    # ---- Assemble Clean 6-Tab Gradio Studio ----
    with gr.Blocks(theme=gr.themes.Soft(primary_hue="sky", neutral_hue="slate"), title="neuralnet.blood — Glass-Box Mind Playground") as demo:
        gr.Markdown(
            "# 🧠 `neuralnet.blood` — Glass-Box Mind Playground\n"
            "Explore clean public-domain data, live A100 scaling results, blind side-by-side comparisons, "
            "your interactive **Arrow Mind Mixing Board**, **Token Confidence X-Ray**, and **2D Thought Galaxy**."
        )

        with gr.Tabs():
            with gr.Tab("1. Data X-Ray"):
                with gr.Row():
                    mind_pick = gr.Dropdown(choices=all_catalog_minds, value="dubois", label="Choose any of the 35 Minds")
                    btn_data = gr.Button("Inspect Corpus & Run 7-Point Audit", variant="primary")
                data_card = gr.Markdown()
                data_hist = gr.Plot()
                data_samples = gr.Markdown()
                btn_data.click(inspect_mind_data, inputs=[mind_pick], outputs=[data_card, data_hist, data_samples])

            with gr.Tab("2. Live Flight Cockpit"):
                btn_cockpit = gr.Button("Refresh Telemetry from Google Drive", variant="primary")
                cockpit_status = gr.Markdown()
                cockpit_plot = gr.Plot()
                cockpit_micro = gr.Markdown()
                btn_cockpit.click(refresh_flight_cockpit, outputs=[cockpit_status, cockpit_plot, cockpit_micro])

            with gr.Tab("3. Blind A/B/C Arena"):
                with gr.Row():
                    arena_preset = gr.Dropdown(choices=golden_choices, value=golden_choices[0], label="Frozen Golden Voice-Note Prompt")
                    arena_solo = gr.Dropdown(choices=discovered_experts or ["dubois"], value=(discovered_experts[0] if discovered_experts else "dubois"), label="Solo Mind Expert")
                    arena_blind = gr.Checkbox(value=True, label="Hide & Shuffle Labels (Blind Test)")
                arena_custom = gr.Textbox(lines=2, label="Or type your own voice note (overrides preset)")
                btn_arena = gr.Button("Run 3-Way Comparison (Base vs Solo vs Arrow Council)", variant="primary")
                with gr.Row():
                    out_a = gr.Markdown()
                    out_b = gr.Markdown()
                    out_c = gr.Markdown()
                with gr.Row():
                    v_a = gr.Button("Vote A")
                    v_b = gr.Button("Vote B")
                    v_c = gr.Button("Vote C")
                arena_score = gr.Markdown()
                btn_arena.click(run_blind_arena, inputs=[arena_preset, arena_custom, arena_solo, arena_blind], outputs=[out_a, out_b, out_c, arena_score])
                v_a.click(lambda: vote_arena(0), outputs=[arena_score])
                v_b.click(lambda: vote_arena(1), outputs=[arena_score])
                v_c.click(lambda: vote_arena(2), outputs=[arena_score])

            with gr.Tab("4. Glass-Box Brain Scan & Mixing Board"):
                with gr.Row():
                    scan_text = gr.Textbox(lines=3, label="Type a thought / voice note", placeholder="I keep having a dream about discovering locked rooms in my own house...")
                    scan_audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="Or Record / Upload a Voice Note")
                with gr.Row():
                    scan_mode = gr.Radio(["Auto-Route (Subspace + Semantic Centroid)", "Manual Mixing Board Sliders"], value="Auto-Route (Subspace + Semantic Centroid)", label="Routing Mode")
                    scan_wet = gr.Slider(0.0, 1.5, value=1.0, step=0.05, label="CLAP Dry/Wet Modulation (0 = Pure Base, 1 = Full Mind)")
                    scan_temp = gr.Slider(0.1, 1.3, value=0.75, step=0.05, label="Temperature")
                e_names = (discovered_experts + ["expert_1", "expert_2", "expert_3", "expert_4"])[:4]
                with gr.Row():
                    sl0 = gr.Slider(0, 100, value=50, label=f"Slider 1: {e_names[0]}")
                    sl1 = gr.Slider(0, 100, value=50, label=f"Slider 2: {e_names[1]}")
                    sl2 = gr.Slider(0, 100, value=0, label=f"Slider 3: {e_names[2]}")
                    sl3 = gr.Slider(0, 100, value=0, label=f"Slider 4: {e_names[3]}")
                btn_scan = gr.Button("Converse & Run Brain X-Ray", variant="primary")
                scan_cockpit = gr.Markdown()
                scan_plot = gr.Plot()
                scan_xray = gr.HTML(label="Token Confidence X-Ray")
                with gr.Accordion("Plain Text Reply", open=False):
                    scan_plain = gr.Textbox(lines=5)
                with gr.Accordion("Verbatim Witness Drawer (memory.sqlite)", open=True):
                    scan_sources = gr.Markdown()
                btn_scan.click(
                    run_brain_scan,
                    inputs=[scan_text, scan_audio, scan_mode, sl0, sl1, sl2, sl3, scan_wet, scan_temp],
                    outputs=[scan_plain, scan_plot, scan_xray, scan_sources, scan_cockpit],
                )

            with gr.Tab("5. 2D Thought Galaxy"):
                gal_text = gr.Textbox(lines=2, label="Drop YOUR voice note into the constellation (gold star!)")
                btn_gal = gr.Button("Render Interactive Thought Galaxy", variant="primary")
                gal_plot = gr.Plot()
                gal_near = gr.Markdown()
                btn_gal.click(plot_thought_galaxy, inputs=[gal_text], outputs=[gal_plot, gal_near])

            with gr.Tab("6. Vault & 16 GB MacBook Check"):
                btn_vault = gr.Button("Audit Saved Mind Experts & Laptop RAM Budget", variant="primary")
                vault_md = gr.Markdown()
                btn_vault.click(inspect_vault, outputs=[vault_md])

    return demo


def main() -> None:
    default_drive = Path("/content/drive/MyDrive/neuralnet_blood_runs")
    if not default_drive.exists():
        default_drive = REPO_ROOT / "local_runs"
    parser = argparse.ArgumentParser(description="Launch the 6-Tab Glass-Box Mind Playground")
    parser.add_argument("--drive-dir", type=Path, default=default_drive)
    parser.add_argument("--base-model", type=str, default="Qwen/Qwen2.5-7B-Instruct")
    parser.add_argument("--share", action="store_true", help="Create a temporary public Gradio share link")
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()

    state = PlaygroundState(drive_dir=args.drive_dir, base_model_id=args.base_model)
    demo = build_gradio_app(state)
    demo.queue().launch(server_name="0.0.0.0", server_port=args.port, share=args.share, inline=True)


if __name__ == "__main__":
    main()
