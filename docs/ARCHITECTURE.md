# Architecture Decision Records & Milestone Ledger — `neuralnet.blood`

A zero-dependency, local-first deep learning engine, 2026 sequence-architecture research lab, and sovereign `.mind` cartridge foundry written in **Blood Lang** + zero-dependency Python stdlib (with optional local Apple Silicon MLX / Colab A100 training harnesses).

Designed as **forever software**: portable open formats (SQLite 3 `0x4D494E44`, `.safetensors`, GGUF, JSONL, Markdown), compile-time capability boundaries, deterministic multi-seed experiments, and zero cloud lock-in.

---

## Verified Milestone History

| Milestone | What Was Built & Verified | Measured Result |
|---|---|---|
| **`v0.1` → `v0.2` (Core Blood Engine)** | Zero-dependency Blood autograd, flat-slab `f32` `Tape`, Named Axes, `NanGuard`, `Rng.Seeded`, 4×16 AVX2 `f32x8` GEMM. | `53.14 GFLOP/s` 1-core GEMM; `0` heap allocs / `0` buffer copies per step (`@budget` proved). |
| **`v0.3` → `v0.5` (Frontier Primitives)** | `MiniGpt` (RoPE, GQA, QK-Norm, SwiGLU, Looped Core), streaming `KvCache` + `O(1)` `rewind()`, lossless `BpeTokenizer`, `Muon` + `WSD`, `.safetensors`, `mHC` / `Engram` / `GRPO+RLVR`, Adaptive-Depth exit. | KV-cache `15.86×` faster; Engram `-26%` eval loss; GRPO `2/4 → 4/4`; Adaptive-Depth saves `59.5%` loops. |
| **`v0.6` → `v0.8` (2026 Sequence Lab & Agent Primitives)** | Analytical BPTT + `gradcheck` for `GatedDeltaNet-2`, `SurpriseGDN2`, `InfiLoop`, `LLM-JEPA`, 6-way fair championship + 2×2 causal factorial ablation (`78` runs); RFC-8259 JSON Grammar FSM (`grammar.blood`); `Q4_0` quantization (`quant.blood`). | `GDN2 + InfiLoop + JEPA` beats 2-L `CausalGQA` on all 3 tasks (**`+32.9%` super-additive synergy**, `11×` lower std); `100/100` valid JSON under random noise; `6.17–6.36×` `Q4_0` compression. |
| **`Founding Library` (`minds/`)** | Pure-stdlib primary-source foundry (Project Gutenberg + Sefaria PD + local `--personal`), 7-Point Hygiene Auditor, and annotated [`minds/LIBRARY.md`](../minds/LIBRARY.md). | **47 public-domain mind & canonical text recipes** in [`minds/catalog.json`](../minds/catalog.json); `0` Gutenberg boilerplate leaks. |
| **`v0.9` → `v1.1` (Pure-Blood `.mind` Spine & Offline Studio)** | Single-file `.mind` SQLite cartridges (`mind.blood`, `ingest.blood`, `corpus.blood`, `peft_mlx.blood`) with zero-`.Net` compile-time Data Diode, `tsrp` Apple Voice Memo + Obsidian + `Genre.Kernel` ingestion, MLX Kiln v2 (`Reverse-Q + Sibling RAFT + SimPO` → `<1s` GGUF), `8.73 MB` static RRF Semantic Index, three voice modes (`persona`, `textual_witness`, `scriptural_lens`), Studio Trace Inspector, Engine X-Ray, and upgraded Witness & Citation Gate. | `2,303` `.m4a` `tsrp` memos parsed in `13.18 s`; `19,991` passages hygiene-audited in `210 ms`; `< 8 ms` offline hybrid RRF search; zero-bleed multi-LoRA Roundtable on a 16 GB laptop (`~4.5 GB` RAM). |

---

## Architecture Decision Records

### ADR-01: Flat-Slab Zero-Allocation Autograd & Effect-Tracked Compute
- **Status:** Accepted (verified via `@budget(max_heap_allocs: 0)`)
- **Decision:** Store forward activations and backward gradients in a single reusable flat `f32` `Tape` slab ([`autograd.blood`](../pkg/neuralnet/autograd.blood)) with explicit named axes ([`tensor.blood`](../pkg/neuralnet/tensor.blood), forbidding silent broadcasting). Route math and randomness through Blood effect services (`service Compute` with `Cpu` / `Simd` / `NanGuard` / `Profile`, and deterministic `service Rng`).
- **Consequences:** Zero GC/allocator churn during looped training, immediate failure at the exact op on NaN or axis mismatch, and bit-reproducible runs by seed.

### ADR-02: Honest Multi-Seed Sequence Diagnostics & Matched Controls
- **Status:** Accepted (logged in [`RESEARCH_LOG.md`](../RESEARCH_LOG.md))
- **Decision:** Gate every architectural claim on (1) central finite-difference `gradcheck`, (2) strictly held-out test episodes (`seed + 99991`) across `>= 3` seeds (`mean ± std`), (3) fair matched controls giving baselines (`CausalGQA`, `GatedDeltaNet-2`) the exact same `InfiLoop` / `LLM-JEPA` upgrades, and (4) publishing null/negative findings alongside wins.

### ADR-03: Console + `.mind` Cartridge Separation (`Base Model · Memory · Core · Voice`)
- **Status:** Accepted
- **Context:** Training conversational models from scratch on a single author (`50k–250k` words) lacks general language fluency, while monolithic multi-expert merges exceed laptop RAM and lock archives to a single model generation.
- **Decision:** Separate one shared Apache-2.0 **Base Model** (`Qwen3-4B-Instruct-2507` on 16 GB baseline; `14B`/`32B` on 36–64 GB hardware) from self-contained **`.mind` SQLite cartridges** (`PRAGMA application_id = 0x4D494E44`, `journal_mode = DELETE`) holding permanent **Memory** (all verbatim passages + FTS5 + `256d int8` static semantic embeddings), model-independent **Core** curation (`.curation.json` ledger + `Genre.Kernel` / close-reading dispositions), and swappable **Voice** (`adapter_blobs` carrying `gguf` + `mlx` LoRAs, or `0 MB` for canonical `textual_witness` cartridges).
- **Consequences:** `50–100+` minds can stay mounted simultaneously in RAM via `llama-server --lora-init-without-apply` with per-request scale isolation (`1.0` active, `0.0` all others), zero cross-bleed in Sequential Roundtable, and effortless 1-command re-baking onto future open models.

### ADR-04: 100%-Verbatim Reverse-Q + Sibling RAFT + Stage-2 SimPO Voice Training
- **Status:** Accepted ([`kiln/mlx_local/train_personal.py`](../kiln/mlx_local/train_personal.py))
- **Context:** Standard synthetic Q&A fine-tuning asks an LLM to rewrite human notes into assistant answers—contaminating the adapter with corporate clichés, em-dashes, and `"As an AI..."` disclaimers.
- **Decision:** Train 36-layer `r=8` LoRAs locally using **Instruction Backtranslation (Reverse-Q)** where `100%` of unmasked loss tokens (`A:`) are untouched human prose from `Core` (with inferred `Q:` prompts masked out of loss and sentence-aligned Clean ChatML chunks free of `<think>` tags), augmented with Sibling RAFT archive context and a short **Stage-2 SimPO + NLL** pass that suppresses base RLHF refusal templates directly.

### ADR-05: Dual-Scout Offline Hybrid Retrieval & Verbatim Witness Gate
- **Status:** Accepted ([`kiln/semantic_index.py`](../kiln/semantic_index.py), [`minds/cartridge.py`](../minds/cartridge.py), [`pkg/neuralnet/mind.blood`](../pkg/neuralnet/mind.blood))
- **Decision:** Fuse SQLite FTS5 keyword/date/verse search with a zero-daemon `8.73 MB` static `potion-base-8M` `256d int8` semantic index via Reciprocal Rank Fusion (`k=60`) and chapter diversity (`< 8 ms` offline). Enforce a post-generation **Witness & Citation Gate** that checks every quoted span verbatim against SQLite *and* flags any unretrieved `Book Ch:V`, ISO date, or `[N]` citation (`AMBER: UNRETRIEVED_CITATION`), automatically quarantining amber or user-challenged turns from Turn-2 context.

### ADR-06: Compile-Time Capability Data Diode & Non-Destructive Collaborative Curation
- **Status:** Accepted ([`pkg/neuralnet/package.blood`](../pkg/neuralnet/package.blood), [`pkg/neuralnet/ingest.blood`](../pkg/neuralnet/ingest.blood), [`kiln/hygiene.py`](../kiln/hygiene.py))
- **Decision:**
  1. Omit `.Net` capability entirely from `pkg/neuralnet/package.blood` and assert strict loopback-only (`127.0.0.1` / `localhost` / `::1`) LLM URLs in [`kiln/studio_ui.py`](../kiln/studio_ui.py), keeping `~/.chronomancer/private_vault/` physically isolated from cloud egress and Git sync.
  2. Never mutate or delete raw `.mind` passages during curation (`?mode=ro`); store all human and collaborative gavel overrides (`CORE | ARCHIVE | QUARANTINED`) in deterministic, diffable `<id>.mind.curation.json` sidecar ledgers.

### ADR-07: Idiomatic Blood Architecture (Sum Types, `linear struct` Guards & `PoolTasks`)
- **Status:** Accepted
- **Decision:** Enforce illegal-state-free sum types (`MixerParams`, `Genre` including `VoiceNote` and distilled `Kernel`, `AuditDisposition`), compile-time `linear struct` consumption protocols (`GradBatch`, `KvBranchGuard`), multi-core deterministic `std.tasks.par_map`, and linked Tuned Kernel headers (`// Kernel:`, `// Reference:`, `// Test:`) across `pkg/neuralnet`.
