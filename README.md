# `neuralnet.blood`

A **zero-dependency, zero-allocation 2026 frontier deep learning lab** written from first principles in **Blood Lang (`v0.0.21`)** — with an AVX2 FMA SIMD compute engine, compiler-enforced deterministic RNG & NaN guards, 2026 sequence architectures (`CausalGQA`, `GatedDeltaNet-2`, `SurpriseGDN2`, `InfiLoop`, `LLM-JEPA`, DeepSeek `Engram`/`mHC`/`GRPO`), a 16 GB laptop local-agent toolkit (guaranteed-valid JSON grammar decoding + `Q4_0` 4-bit quantization), and a matching Google Colab A100 scaling harness.

---

## Quick Start

Requires [Blood `v0.0.21`](https://github.com/anomalyco/blood/releases). Zero external dependencies.

```bash
# Run all 29 unit tests, finite-difference gradchecks, and zero-alloc @budget proofs
blood test --release

# Verify types, ownership, and 0 lint findings
blood check && blood lint

# Run the full Frontier Discovery Lab showcase
blood run --release

# Run the 2026 6-Way Fair SOTA Championship (MQAR-Noise, RULER-VT, MQAR-Boilerplate)
blood run --release -- bench 600

# Run the 2x2 Causal Factorial Ablation (InfiLoop x LLM-JEPA on GatedDeltaNet-2)
blood run --release -- ablate 600

# Train a BPE + Looped Core + Engram + Muon/WSD model on ANY text/code file
blood run --release -- train README.md 150 my_model.safetensors
```

---

## Measured Highlights

| Metric | Verified Result |
|---|---|
| **Single-Core SIMD GEMM (`256×256`)** | **`53.14 GFLOP/s`** (`std.simd.f32x8` 4×16 FMA micro-kernel on Ryzen 5 3600) |
| **Autograd Memory Budget** | **`@budget(max_heap_allocs: 0, max_buffer_copies: 0)`** proved for full Looped `MiniGpt` step |
| **Streaming KV-Cache Speedup** | **`15.86×` faster** (`9.92 ms → 0.63 ms`) with bit-exact parity + O(1) prefix `rewind()` |
| **Adaptive-Depth Early Exit** | **`59.5%` compute saved** (`25/28` tokens exit after loop 1, hard tokens run loop 3) |
| **Constrained JSON Grammar (`grammar.blood`)** | **`100/100` (100%) RFC-8259 valid JSON** even under pure random Gaussian logits |
| **4-Bit Block Quantization (`quant.blood`)** | **`6.17×` weight compression** (`0.9851` logit cosine sim, `95.5%` top-1 match) |
| **2026 Championship Winner (`9,257` params)** | **`GDN2 + InfiLoop + JEPA (1-L × 2)` beats 2-L `CausalGQA` (`12,624` params) on all 3 tasks** (`+32.9%` super-additive synergy on 32-token boilerplate recall!) |
| **Quality Gate** | **39/39 tests passing · `blood check` clean · `0` lint findings · `0` dead code** |
| **Native `.mind` Spine (`mind.blood`, `peft_mlx.blood`)** | **15.1× faster** corpus auditor (`47.9 ms` vs `722.5 ms` Python), **`26 ms` zero-RAM routing**, compiler-enforced Privacy Data Diode (no `.Net` cap) |

See [RESEARCH_LOG.md](RESEARCH_LOG.md) for the complete, unspun multi-seed tables, causal ablations, and honest limitations.

---

## Module Map

| File | What It Does |
|---|---|
| `rng.blood` | Effect-tracked deterministic `service Rng` + `Rng.Seeded(seed)` |
| `tensor.blood` | Flat contiguous `f32` `Tensor`, Named `Axis`/`Shape` (blocks silent broadcasting), finite checks |
| `compute.blood` | Zero-alloc `service Compute` (`Compute.Cpu`, `Compute.Simd` 4×16 AVX2, stackable `NanGuard` & `Profile`) |
| `autograd.blood` | Reusable flat-slab `Tape` with exact analytical backward for `causal_gqa`, `rope`, `rms_norm_heads`, `delta_attn`, `gdn2_attn` (May 2026 Gated DeltaNet-2 + `SurpriseGDN2`), and `jepa_next_loss` |
| `nn.blood` | `ParamStore`, `GradAccum` mini-batching, `WsdSchedule`, `AdamW`, **Muon** (5-step Newton-Schulz), `Linear`, `RmsNorm`, `SwiGlu` |
| `gpt.blood` | `MiniGpt` with Looped Core, Oct 2026 `InfiLoop` streaming attention residual, `LLM-JEPA` head, and `EngramMemory` |
| `kvcache.blood` | Streaming GQA + Looped + Engram `KvCache` with oMLX-style `KvSnapshot` & O(1) `rewind()` |
| `bpe.blood` | Lossless byte-level `BpeTokenizer` & `CompactBpe` (~2.3× compression on code/prose) |
| `safetensors.blood` | Memory-safe standard Hugging Face `.safetensors` encoder/decoder + atomic file save/load |
| `frontier.blood` | DeepSeek `mHC` (Sinkhorn-Knopp Birkhoff projection), DeepSeek `Engram`, and DeepSeek-R1 `GRPO + RLVR` |
| `neuro_memory.blood` | Catastrophic-interference benchmark (`SurpriseDelta` vs `FixedDeltaNet` vs `Hebbian`) + Adaptive-Depth generation |
| `experiment.blood` | Strictly held-out `MQAR-Noise`, `RULER-VT`, and `MQAR-Boilerplate` benchmarks + private `runs.jsonl` ledger |
| `grammar.blood` | Deterministic RFC-8259 JSON FSM logit masker for `CharTokenizer` & `CompactBpe` (0% invalid tool calls) |
| `quant.blood` | `Q4_0` (block-32) symmetric 4-bit quantization, direct `linear_q4_into` matmul, and end-to-end model audit |
| `main.blood` | CLI (`default` Discovery Lab, `bench`, `ablate`, `train`, `mind pack|inspect|route|query|audit|personal|convert-mlx|verify-quotes|replay|bagit|sync|ram-check`) |
| `mind.blood` | Native `bsqlite` single-file `.mind` cartridge spine, compiler-enforced Privacy Data Diode, genre-aware Witness retriever, Zero-RAM semantic router, Witness vs. Scholion citation gate, 16 GB MacBook RAM governor & BagIt export |
| `peft_mlx.blood` | Pure-Blood `PEFT -> Apple Silicon MLX` LoRA Safetensors converter with F32 parity verification |
| `corpus.blood` | `15.1×` faster native 7-Point Corpus Hygiene Auditor & private `--personal` cartridge builder |
| `neuralnet_tests.blood` & `mind_tests.blood` | 38 unit tests, finite-difference gradchecks, zero-alloc `@budget` proofs, Data Diode & fuzz checks |
| `colab/` | Preemption-proof Google Colab Ultra A100 scaling harness (`scale_a100.py`, `train_blood_on_colab.sh`, `README.md`) |

---

## Documentation & Architecture

* **[VISION.md](VISION.md)**: The North Star & Philosophy — Authored Alignment, Technomysticism & the Shared Mental Plane, the Three Domains (`chronomancer.me` / `.dev` / `.world`), Metabolic Citation Karma, and the Anti-Sycophancy Trio.
* **[docs/HORIZON_PLAYBOOK.md](docs/HORIZON_PLAYBOOK.md)**: Complete Commercial Strategy, 2026 Market Analysis, 3-Tier Atelier & Mastering Craft Protocol, Unified Monorepo Architecture, and the 6 Client-Readiness Engineering Fixes.
* **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**: Architecture Decision Records (`ADR-01`–`ADR-09`) covering our Blood engine, Mind Cartridges, local privacy boundary, and clean seam into `../aimodel.blood`.
* **[docs/ROADMAP.md](docs/ROADMAP.md)**: Verified project history (`v0.1` → `v0.8`) and falsifiable milestone gates across Track A (A100 architecture scaling), Track B (Mind Cartridge Factory), and Track C (`aimodel.blood` voice-note studio).
* **[RESEARCH_LOG.md](RESEARCH_LOG.md)**: Append-only chronological lab notebook with exact multi-seed tables, causal ablations, and negative results.
* **[minds/LIBRARY.md](minds/LIBRARY.md)**: Annotated Founding Library Compendium — **35 audited public-domain minds & sacred texts** (7.50M clean words, 91,991 verbatim indexed passages, 0 boilerplate leaks).
* **[eval/golden_prompts.json](eval/golden_prompts.json)** & **[docs/MODEL_CARD_TEMPLATE.md](docs/MODEL_CARD_TEMPLATE.md)**: Frozen 15-prompt voice-note evaluation set and Hugging Face Mind Cartridge Model Card / `lineage.json` standard.

---

## Scaling on Google Colab Ultra (A100) & Plugging Into `aimodel.blood`

- **Scale to 2M–20M params on A100:** Follow the 3-step launch guide in [colab/README.md](colab/README.md). Checkpoints save atomically to Google Drive in standard `.safetensors` format.
- **Future local agent integration (`../aimodel.blood`):** `kvcache.blood` (O(1) prefix caching), `grammar.blood` (guaranteed-valid JSON tool calls), `quant.blood` (`Q4_0` 6× smaller weights), and `safetensors.blood` are designed to drop directly behind `aimodel.blood`'s `service Llm` as a 100% local `Llm.Local` backend on a 16 GB MacBook.
