# Architecture Decision Records — `neuralnet.blood`

A zero-dependency, local-first deep learning engine, 2026 sequence-architecture lab, and
public-domain Mind Data Foundry written in Blood Lang (`v0.0.21`) + stdlib Python.
Designed as **forever software**: boring portable formats (`.safetensors`, SQLite FTS5,
JSONL, Markdown), compiler-enforced safety/determinism boundaries, zero paid MLOps SaaS,
and clean artifact seams into [../aimodel.blood](../../aimodel.blood/docs/ARCHITECTURE.md).

---

## ADR-01: Flat-Slab Zero-Allocation Autograd & Effect-Tracked Compute
- **Status:** Accepted (`v0.2`–`v0.8`, verified via `@budget(max_heap_allocs: 0)`)
- **Context:** Naive autograd engines allocate fresh tensor buffers per operation, causing
  massive GC/allocator churn and unpredictable memory spikes on laptops.
- **Decision:** Store all forward activations and backward gradients in a single reusable
  flat `f32` `Tape` slab (`autograd.blood`) with explicit named axes (`tensor.blood`,
  forbidding silent broadcasting). Route all math through Blood's effect system:
  - `service Compute`: swappable `Compute.Cpu`, `Compute.Simd` (4×16 AVX2 `f32x8` GEMM,
    53.14 GFLOP/s single-core), stackable `Compute.NanGuard`, and `Compute.Profile`.
  - `service Rng`: compiler-enforced deterministic `Rng.Seeded(seed)`.
- **Consequences:** Full Looped `MiniGpt` training steps run with `0` heap allocations and
  `0` buffer copies after warmup; every NaN or axis mismatch fails immediately at the exact
  op; every experiment is bit-reproducible by seed.

## ADR-02: Honest Multi-Seed Sequence Diagnostics & Anti-Hype Science
- **Status:** Accepted (`v0.7`–`v0.8`, logged in `RESEARCH_LOG.md` & `runs.jsonl`)
- **Context:** Toy single-seed experiments and strawman baselines produce illusory wins that
  collapse under real scaling.
- **Decision:** Every architectural claim must satisfy four gates:
  1. Analytical backward passes verified by central finite-difference `gradcheck`.
  2. Evaluated strictly on fresh held-out episodes (`seed + 99991`, zero memorization)
     across >=3 deterministic seeds (`mean ± std`).
  3. Matched controls: any upgrade (`InfiLoop`, `LLM-JEPA`, `GradAccum`) given to our
     variant (`SurpriseGDN2`) must also be tested on the strongest 2026 baseline
     (May 2026 `GatedDeltaNet-2`, `arXiv:2605.22791`) and quadratic `CausalGQA`.
  4. Null/negative results are recorded alongside wins in append-only `RESEARCH_LOG.md`.
- **Consequences:** Prevented false claims on `SurpriseGDN2` at 20-token vocab AND revealed
  a real `+32.9%` super-additive synergy (`GatedDeltaNet-2 + InfiLoop + LLM-JEPA`) via
  2×2 causal factorial ablation (`blood run --release -- ablate 600`).

## ADR-03: Shared Core + Independent LoRA Mind Experts -> `Arrow` Mixture-of-Minds
- **Status:** Accepted (Standing on Microsoft `mttl` / HF `peft` Arrow + `0xbstn/mola` on Apple Silicon)
- **Context:** Training a conversational reasoning model *from scratch* solely on one
  author's works (~50K–600K words) fails because fluent conversation requires billions of
  tokens; training a monolithic full-weight 35-expert MoE exceeds 100+ GB (impossible on a
  16 GB MacBook) and forbids adding new thinkers or private personal voice notes without
  retraining the entire MoE.
- **Decision:** Train **independent ~20–60 MB LoRA Mind Experts** (`adapter.safetensors`)
  on top of ONE shared open-weights 4B–8B reasoning core, unlocking **three modes from the
  exact same trained weights**:
  1. **Solo Mind Mode (`100%` pinned expert):** Pure 1-on-1 conversation with one thinker.
  2. **Council Mixture-of-Minds Mode (`PEFT Arrow`, `use_gks=True` GenKnowSub + Prefill Spectral Routing):**
     Dynamically composes the top-*k* Mind Experts per voice note **zero-shot** (no heavy
     router retraining!) while subtracting general-language overlap (`GenKnowSub`) and
     reporting live interpretable expert weights (`%` breakdown per thinker). Compare
     token-level `PEFT Arrow` vs. prefill-level weighted composition to prevent historical
     style clash.
  3. **Pure From-Scratch Micro-Minds (Artistic & Scientific Companion):** Tiny 10M–20M
     models trained *strictly* from zero on a single thinker's words — experiencing pure
     distilled cadence without base-model influence.
- **Validation Guard (Anti-Contamination):** Always include lesser-represented public-domain
  thinkers (e.g., Frances Ellen Watkins Harper, Charles W. Chesnutt) alongside famous
  thinkers (`jung`, `dubois`, `marcus_aurelius`) so we prove our pipeline builds a real
  mind from raw text rather than relying on base-model memorization.
- **Consequences:** 1 shared 4-bit base (~4 GB) + 35 LoRA experts (~1 GB) fits comfortably
  in ~5 GB on a 16 GB Apple Silicon MacBook (via `mlx-lm` / `0xbstn/mola`), allows
  plug-and-play addition of thinker #36 or your own private voice-note expert, and lets
  every expert be shared cleanly on Hugging Face.

## ADR-04: Two-Tier Mind Training (CPT + Active Reading -> Response-Only Socratic SFT)
- **Status:** Accepted (Grounded in 2025–2026 `EntiGraph` / `Active Reading` literature)
- **Context:** Naive continued pretraining on compact corpora (e.g., Marcus Aurelius at
  57K words, or personal voice notes at 20K words) causes verbatim memorization and loses
  conversational fluency, while naive SFT leaks modern corporate assistant clichés.
- **Decision:** Separate Mind Cartridge training into two disciplined stages:
  1. **Stage 1 — Continued Pretraining (CPT) + Active Reading:** Train all-linear LoRA
     layers (`q, k, v, o, gate, up, down`) at gentle LR on clean primary passages (`cpt.jsonl`)
     augmented with grounded Active Reading study connections (essential for `<200K`-word
     corpora so single-mention insights stick without inventing biography).
  2. **Stage 2 — Grounded Socratic Dialogue SFT:** Train on natural modern voice-note
     prompts paired with passage-grounded in-character responses using **response-only
     loss masking** (`completion_only=True`), strict anti-cliché filtering (zero `"As an AI..."`),
     and a **5–10% general conversational anchor** to prevent catastrophic forgetting.
- **Consequences:** Preserves authentic cadence and worldview without collapsing general
  reasoning or turning the thinker into a reciting parrot.

## ADR-05: Parametric Voice + Non-Parametric Verbatim Citation Memory (`memory.sqlite`)
- **Status:** Accepted (`minds/build_mind_corpus.py`, verified across 35 minds)
- **Context:** Pure parametric models inevitably hallucinate fake quotes and misattribute
  passages; pure RAG over an un-tuned chatbot sounds like a generic assistant reciting
  search results.
- **Decision:** Pair every Mind Cartridge with its own local **SQLite FTS5 (BM25)**
  verbatim passage database (`minds/data/<mind>/memory.sqlite`) keyed by exact work title,
  section, paragraph index, SHA-256, source URL, and license.
- **Consequences:** The LoRA weights carry the thinker's *voice, rhythm, and lens*, while
  `memory.sqlite` supplies 100% real, verifiable citations on demand.

## ADR-06: Automated 7-Point Data Hygiene & Versioned Recipes Over Raw Blobs
- **Status:** Accepted (Verified: `0` FAILs, `0` boilerplate leaks across 35 minds / 7.50M words)
- **Context:** Raw public-domain eBooks frequently contain 25%–47% non-author text
  (Benjamin Jowett's 100K-word intro in Plato's *Republic*, William Wallace's essays in
  Hegel, translator notes in Jung, editor prefaces in Marcus Aurelius & Douglass).
- **Decision:** Never store 370 MB+ of derived text blobs in Git. Version the deterministic
  **recipe** (`minds/catalog.json` + `minds/build_mind_corpus.py` with surgical per-work
  `start_pattern`/`stop_pattern` anchors) and gate every corpus on the **7-Point Automated
  Hygiene Auditor** (`--audit-all`). Every built corpus emits a `corpus_sha256` in
  `manifest.json` for cryptographic reproducibility.
- **Consequences:** Any contributor, Colab runtime, or MacBook can reproduce the exact
  7.50M-word Founding Library in ~60 seconds with verified provenance and zero editor noise.

## ADR-07: Strict Local Privacy Boundary for Personal Voice-Note Minds
- **Status:** Accepted
- **Context:** The second half of the project lets people turn their own voice notes,
  journals, and writings into a private conversational mirror of themselves.
- **Decision:** Enforce a hard architectural boundary between **Public Minds** and
  **Personal Minds**:
  - **Public-domain thinkers** train on Google Colab Ultra (A100) and can be published
    with standard Hugging Face Model Cards + Dataset Cards.
  - **Personal voice-note minds** (`--personal`) ingest, transcribe (local `mlx-whisper` /
    `whisper.cpp`), index (`memory.sqlite`), and fine-tune (local Apple Silicon `mlx-lm`
    LoRA) **100% on-device** — never touching cloud GPUs or third-party APIs unless the
    user explicitly opts in.
- **Consequences:** Personal journals remain truly private forever while reusing the exact
  same pipeline schemas (`manifest.json`, `cpt.jsonl`, `memory.sqlite`, `adapter.safetensors`).

## ADR-08: Clean 4-Layer Boundary Between `neuralnet.blood`, `minds/`, `eval/`, and `aimodel.blood`
- **Status:** Accepted (Mirrors AllenAI `OLMo-core` / `Dolma` / `OLMES` + App separation)
- **Context:** Mixing low-level ML training, corpus curation, blind evaluation, and human
  heartbeat/voice UX creates fragile coupling.
- **Decision:** Keep four cleanly separated boundaries communicating exclusively through
  boring portable files (`.safetensors`, SQLite 3, JSON/JSONL, Markdown):
  1. **`neuralnet.blood` (Engine & Lab):** Blood ML core, `grammar.blood` (0% invalid JSON),
     `quant.blood` (`Q4_0`), `kvcache.blood`, and `colab/` GPU training harnesses.
  2. **`minds/` (Data Foundry):** `catalog.json`, `build_mind_corpus.py`, `LIBRARY.md`.
  3. **`eval/` (Frozen Evaluation):** `golden_prompts.json` + blind comparison rubrics.
  4. **`../aimodel.blood` (Living Studio & Heartbeat Agent):** Voice-note `Source`,
     verbatim `memory.sqlite` `Tools`, calm consolidation `Sink`, flight recorder, and
     pluggable `service Llm` (connecting to local MLX, `Neutrino-2`, or `neuralnet.blood`).
- **Consequences:** Each piece evolves independently on its own schedule without breaking
  the others, and every trained artifact carries a self-contained `lineage.json` linking
  `git_commit` -> `corpus_sha256` -> `adapter.safetensors` -> `eval_report.json`.

## ADR-09: Idiomatic Blood Architecture (`v0.9` — Sum Types, Linear Protocols & `PoolTasks`)
- **Status:** Accepted (`v0.9`)
- **Context:** Auditing `neuralnet.blood` against Blood's native strengths revealed four
  previous-language smells carried over from Python/C/Rust: (1) `TransformerBlock` used
  6 separate `Option<...>` fields alongside `MixerKind` (making invalid combinations
  representable and allocating unused `delta_thresh` params for `GatedDeltaNet-2`);
  (2) `GradAccum` and `KvCache` branching relied on caller discipline to call `.zero()`,
  `.step_adamw()`, or `.rewind()`; (3) multi-seed ablations ran sequentially on 1 of 12
  CPU threads; and (4) `compute.blood` omitted Blood's tuned-kernel linkage header.
- **Decision:** Adopt four Blood-native patterns across the core engine:
  1. **Illegal-state-free sum types (`MixerParams`):** Replace `MixerKind` + 6 `Option`
     fields on `TransformerBlock` with a single `MixerParams` enum carrying exact
     per-mixer parameter handles — zero runtime `Option` unwrapping in `forward`, zero
     wasted parameters.
  2. **Compile-time `linear struct` protocols (`GradBatch` & `KvBranchGuard`):** Opening
     a mini-batch (`accum.begin_batch()`) or KV speculative branch (`cache.begin_branch()`)
     returns a `linear struct` that the Blood compiler forces you to consume exactly once
     (`commit_adamw`/`discard`, `commit`/`rewind`).
  3. **Structured multi-core parallelism (`std.tasks.par_map` over `PoolTasks`):** Run all
     independent `(architecture, seed)` training runs concurrently across CPU cores while
     preserving exact per-seed `Rng.Seeded` determinism.
  4. **Blood Tuned Kernel header (`// Kernel:`, `// Reference:`, `// Test:`)** linking our
     4×16 AVX2 micro-kernel directly to its scalar reference and parity test.
- **Consequences:** Cleaner code, stronger compile-time guarantees (impossible to leak a
  gradient batch, leak a KV branch, or construct a half-wired mixer), and multi-core
  wall-clock speedups on local CPU research runs.

