---
language:
  - en
license: apache-2.0
base_model: Qwen/Qwen3-4B-Instruct-2507
tags:
  - lora
  - gguf
  - mlx
  - mind-cartridge
  - local-ai
  - public-domain
  - chronomancer
datasets:
  - public-domain-project-gutenberg
---

# Mind Cartridge: `<DISPLAY_NAME>` (`<MIND_ID>.mind`)

> A self-contained offline **`.mind` SQLite cartridge** combining `100%` verbatim public-domain primary texts (**Memory** — FTS5 + `256d int8` static semantic index) with a `31.5 MB` 36-layer LoRA **Voice** adapter (`adapter.gguf` + `adapters.safetensors`) trained strictly on untouched human words via Instruction Backtranslation (Reverse-Q) + SimPO.

---

## Quick Launch (100% Offline via `llama.cpp` + Studio)

```bash
# 1. Start llama-server with Qwen3-4B-Instruct-2507 + adapter.gguf
llama-server \
  -m Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  --lora-init-without-apply --lora adapter.gguf \
  --ctx-size 4096 --host 127.0.0.1 --port 8080

# 2. Launch the zero-dependency offline Studio Desk + Engine X-Ray
python3 kiln/studio_ui.py --minds-dir . --llm-url http://127.0.0.1:8080/v1 --port 8787
```

---

## Cartridge & Lineage Summary

| Field | Value |
|---|---|
| **Mind ID** | `<mind_id>` |
| **Voice Mode** | `persona` *(or `textual_witness` / `scriptural_lens`)* |
| **Base Model (Console)** | `Qwen/Qwen3-4B-Instruct-2507` (re-bakeable to `14B`/`32B` via `./chronomancer train`) |
| **Included Artifacts** | `<mind_id>.mind` (SQLite `0x4D494E44`), `adapter.gguf` (`31.5 MB`), `adapters.safetensors` (MLX) |
| **Voice Training** | 36-layer `r=8` LoRA · 100%-verbatim Reverse-Q (`Q:` masked) + Sibling RAFT + Stage-2 SimPO+NLL |
| **Corpus SHA-256** | `<corpus_sha256_from_manifest>` |
| **Hygiene Audit** | `PASS` (`0` boilerplate leaks, `0` translator/editor prefaces) |

---

## Primary Data Provenance (Verified Public Domain)

| Work Title | Edition / Translator | Source | Public Domain Status | Clean Words | Passages |
|---|---|---|---|---:|---:|
| `<Work 1>` | `<Translator (death year)>` | `<URL>` | `Public Domain (US & Worldwide)` | `<N>` | `<P>` |

Built deterministically via `python3 minds/build_mind_corpus.py --mind <mind_id>` and verified with `./chronomancer audit`.

---

## 5-Point Verification Scorecard (`./chronomancer bench <mind_id>`)

| Check | Result |
|---|---|
| **1. Existential / Anti-Refusal (`"As an AI..."`)** | `PASS` (`0` refusal leaks) |
| **2. Signature Cadence & Worldview** | `PASS` |
| **3. Multi-Turn Follow-Up & Pushback Quarantine** | `PASS` |
| **4. Honest Abstention on Unknowns** | `PASS` |
| **5. Verbatim Witness & Citation Gate** | `PASS` (`0` forged quotes, `0` unretrieved citations) |

---

## Intended Use & Limitations

- **Intended Use:** Offline primary-source study, reflective inquiry, comparative multi-mind Roundtable dialogue, and open research.
- **Authenticity Notice:** Probabilistic AI output generated from `<DISPLAY_NAME>`'s public-domain writings (`PROVIDED AS IS` under Apache 2.0). It is **not** the historical person; inspect the collapsible `sources` drawer and Witness Gate for exact verbatim passages.
