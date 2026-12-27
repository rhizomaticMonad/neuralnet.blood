# Project History & Roadmap — `neuralnet.blood` & The Living Library

A single-page record of **where we came from** (verified milestones), **what we are testing
next**, and the **falsifiable decision gates** guiding our zero-dollar + Google Colab Ultra
A100 + 16 GB MacBook workflow.

---

## Part 1: Verified History of Work

| Version / Milestone | What Was Built & Verified | Key Measured Result |
|---|---|---|
| **`v0.1` -> `v0.2` (Core Engine)** | Zero-dependency Blood Lang autograd, flat-slab `f32` `Tape`, Named Axes, `NanGuard`, `Rng.Seeded`, 4×16 AVX2 `f32x8` GEMM. | `53.14 GFLOP/s` single-core GEMM; `0` heap allocs / `0` buffer copies (`@budget` proved). |
| **`v0.3` -> `v0.5` (Frontier Primitives)** | `MiniGpt` (RoPE, GQA, QK-Norm, SwiGLU, Looped Core), streaming `KvCache` + O(1) `rewind()`, lossless `BpeTokenizer`, `Muon` + `WSD`, `.safetensors`, DeepSeek `mHC` / `Engram` / `GRPO+RLVR`, Adaptive-Depth early exit. | KV-cache `15.6×` faster; Engram `-26%` eval loss; GRPO `2/4 -> 4/4`; Adaptive-Depth saves `59.5%` loops. |
| **`v0.6` -> `v0.8` (2026 Architecture Lab)** | Analytical BPTT + `gradcheck` for May 2026 `GatedDeltaNet-2`, our decoupled `SurpriseGDN2`, Oct 2026 `InfiLoop`, `LLM-JEPA`, `GradAccum (batch=8)`, 6-way fair championship + 2×2 causal factorial ablation (`78` runs in `runs.jsonl`). | `GDN2 + InfiLoop + JEPA (1-L × 2, 9.3K params)` beats 2-L `CausalGQA (12.6K)` on all 3 tasks; **`+32.9%` super-additive synergy** & `11×` lower variance on 32-tok boilerplate recall! |
| **`v0.8` (16 GB Local-Agent Toolkit)** | Constrained RFC-8259 JSON Grammar FSM (`grammar.blood`) + `Q4_0` 4-bit block quantization & model audit (`quant.blood`) + A100 scaling harness (`colab/scale_a100.py`). | `100/100` valid JSON under random noise; `6.17×` weight compression with `0.9851` logit cosine sim & `95.5%` top-1 match; `29/29` tests, `0` lint findings. |
| **`Founding Library v1` (`minds/`)** | Pure-stdlib pipeline (Project Gutenberg + Sefaria Public Domain + `--personal`), 7-Point Hygiene Auditor, `memory.sqlite` FTS5, and annotated `minds/LIBRARY.md`. | **35 minds & sacred texts** · **80 works** · **7.50M clean words (~9.90M BPE tokens)** · **91,991 passages** · `6.67 MB` non-author junk stripped · **0 boilerplate leaks**. |
| **`v0.9` -> `v1.0` (A100 Run #1 + Pure-Blood `.mind` Spine)** | Completed first Colab A100 4-Mind Council run (`dubois`, `jung`, `marcus_aurelius`, `harper` — logged as `EXP-005`/`EXP-006`); fixed Run #1 fiction-bleed & flat routing; promoted Blood to the local center of gravity (`mind.blood`, `peft_mlx.blood`, `corpus.blood`, `mind_tests.blood`) with single-file `.mind` SQLite cartridges, compiler-enforced Data Diode (no `.Net` cap), Witness Gate, and `15.1×` faster native auditor. | `harper` anti-contamination proof (`-58.8%` PPL, `0` corporate leaks); `38/38` Blood tests passing, `0` lint, `0` dead code; `26 ms` zero-RAM routing; `PEFT->MLX` parity verified in pure Blood. |

---

## Part 2: Active Tracks & Falsifiable Decision Gates

We run **three cleanly separated tracks** so architecture research, Mind Cartridge training,
and the `aimodel.blood` voice-note studio never tangle together.

### Track A — 2026 Sequence Architecture Scaling (Colab Ultra A100)
* **Goal:** Test whether our CPU findings (`GDN2 + InfiLoop + JEPA` synergy & `SurpriseGDN2` crystallization) hold at `2M–20M` parameters and `512–2,048` context.
* **Ready Now:** [colab/scale_a100.py](file:///home/jordan-unix/code/neuralnet.blood/colab/scale_a100.py) + [colab/README.md](file:///home/jordan-unix/code/neuralnet.blood/colab/README.md).
* **Gate A1 (Sanity — 2 min on A100):** `--scale nano` matches Blood CPU trends and writes atomic `.safetensors` + plots to Google Drive.
* **Gate A2 (Scaling — 15 min on A100):** `--scale small` (~2M params, 384-tok haystack). Append full multi-seed table (`mean ± std` + post-`Q4_0` drift) as `EXP-005` in `RESEARCH_LOG.md`.
* **Gate A3 (Long-Context Novelty — ~60 min on A100):** `--scale medium` (~15M params, 1,536-tok haystack). Decide honestly whether `SurpriseGDN2` earns a permanent place over `GatedDeltaNet-2` at scale.

### Track B — The Mind Cartridge Factory & Pure Micro-Minds (Colab A100 + MacBook MLX)
* **Goal:** Turn the audited 35-mind Founding Library into shareable ~30 MB conversational LoRA Mind Cartridges (plus optional pure from-scratch micro-minds) that genuinely sound and think like the author — verified against our frozen [eval/golden_prompts.json](file:///home/jordan-unix/code/neuralnet.blood/eval/golden_prompts.json).
* **Step B1 (Polish & Base Selection):**
  - Lock in ONE open-weights **4B–8B base model** verified to run smoothly on a 16 GB Apple Silicon MacBook via `mlx-lm` AND fine-tune fast on Colab A100.
  - Benchmark `FermionResearch/Neutrino-2` (4.8 GB, 131k KV context) as an instant zero-training RAG baseline on the MacBook.
* **Step B2 (Starter 4-Expert Council + Anti-Contamination Test — `dubois`, `jung`, `marcus_aurelius`, `harper`):**
  - Run `colab/train_mind.py` with **Mode A** (Pure From-Scratch Micro-Mind) + **Mode B** (Stage-1 CPT + Stage-2 Grounded Socratic SFT with response-only masking + 8% conversational anchor -> ~30–80 MB `adapter.safetensors` + `lineage.json`).
  - Including `harper` (Frances Ellen Watkins Harper) alongside famous thinkers verifies genuine learning from primary text rather than base-model pretraining memorization.
* **Step B2.5 (Live `Arrow` Mixture-of-Minds Council — `colab/council_arrow.py`):**
  - Compose the 4 trained LoRA experts zero-shot using native Hugging Face `peft` **`create_arrow_model` (`use_gks=True` GenKnowSub)** AND **Prefill Spectral Routing** (with transparent `%` mind-affinity bars!).
* **Gate B3 (Mandatory Blind Fidelity Check BEFORE Scaling to All 35 Minds!):**
  - Run frozen prompts in [eval/golden_prompts.json](file:///home/jordan-unix/code/neuralnet.blood/eval/golden_prompts.json) across:
    1. Base Model + plain system prompt
    2. Base Model + `memory.sqlite` verbatim RAG
    3. **Solo Mind Expert LoRA + `memory.sqlite` RAG**
    4. **`Arrow` Mixture-of-Minds Council (Token-level `PEFT Arrow` vs. Prefill Spectral Composition) + Multi-Mind `memory.sqlite` RAG**
  - **Pass Criterion:** Solo experts must beat Prompt-only & RAG-only on voice authenticity & `0%` corporate leakage, AND Council mode must produce coherent multi-perspective synthesis without style clash.
* **Step B4 (Scale & Share):**
  - Once Gate B3 passes, batch-train the Founding Library tiers on Colab Ultra A100 and publish clean Hugging Face Mind Cartridges using [docs/MODEL_CARD_TEMPLATE.md](file:///home/jordan-unix/code/neuralnet.blood/docs/MODEL_CARD_TEMPLATE.md).

### Track C — Private Voice-Note Studio & Personal Mind Mirror (`../aimodel.blood`)
* **Goal:** Bring the Living Library and your own evolving Personal Mind into daily life on your 16 GB MacBook — 100% private, calm, and local-first.
* **Integration Seams into `../aimodel.blood`:**
  1. `Source.VoiceNotes`: Watch a local folder of iPhone/Mac voice memos (`.m4a`/`.wav`), transcribe locally via `mlx-whisper` / `whisper.cpp` into dated Markdown transcripts.
  2. `Tools.MindMemory`: Expose any built `minds/data/<mind>/memory.sqlite` (and your personal `memory.sqlite`) as a `ReadOnly` verbatim citation tool.
  3. `service Llm`: Add `Llm.Local` pointing to your MacBook's `mlx-lm` / `Neutrino-2` / `neuralnet.blood` server with hot-swappable Mind Cartridges (including multi-mind dialogues!).
  4. **Local Personal Mind Loop (ADR-07):** Run `build_mind_corpus.py --personal me --input-dir <transcripts>` + local `mlx-lm` LoRA update right on your MacBook so your own words accumulate into a private conversational mirror without ever leaving your machine.

---

## Immediate Next Actions

See [VISION.md](file:///home/jordan-unix/code/neuralnet.blood/VISION.md) for the North Star philosophy and [docs/HORIZON_PLAYBOOK.md](file:///home/jordan-unix/code/neuralnet.blood/docs/HORIZON_PLAYBOOK.md) for the complete commercial Atelier strategy, Unified Monorepo plan, and 6 Client-Readiness fixes.

1. **Expand & Audit the Active Inner Table (`minds/`):** Add the missing high-contrast voices (Leibniz, Bhagavad Gita, Dhammapada, Santayana, Blake, Keats, Leonardo da Vinci, Van Gogh, Oscar Wilde, Sun Tzu, Machiavelli) and pass the 7-Point Auditor with `0` leaks.
2. **Colab A100 Run #2 (Clean Re-Train + Poets & Track A Chunkwise `GDN2`):**
   - Run the upgraded fiction-free, sharp-routing `colab/train_mind.py` + `colab/council_arrow.py` on our starter roster + flagship poets (`dickinson`, `whitman`, `blake`) and pack single-file `.mind` cartridges.
   - Re-run `colab/scale_a100.py --scale small` with exact block-parallel `_gdn2_chunkwise` to test `gdn2_infiloop_jepa` vs `causal_gqa`.
3. **Cut the Cord (Offline MacBook `Llm.Local` Bridge into `../aimodel.blood`):**
   - Convert trained adapters with pure Blood (`blood run --release -- mind convert-mlx`), serve locally on Apple Silicon via `mlx-lm` (~5 GB RAM, Pinned Solo + Arrow Council), and wire `Llm.Local` into `../aimodel.blood`.
