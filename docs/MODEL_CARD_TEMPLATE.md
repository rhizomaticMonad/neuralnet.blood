---
language:
  - en
license: apache-2.0
base_model: <BASE_MODEL_REPO_ID>
tags:
  - lora
  - mind-cartridge
  - philosophy
  - public-domain
  - mlx
  - peft
  - neuralnet-blood
datasets:
  - public-domain-project-gutenberg
---

# Mind Cartridge: `<DISPLAY_NAME>` (`<MIND_ID>`)

> A lightweight (~20–60 MB) LoRA **Mind Cartridge** trained exclusively on verified public-domain primary works by **<DISPLAY_NAME>**, paired with a verbatim local SQLite FTS5 citation index (`memory.sqlite`).

---

## Model & Lineage Summary

| Field | Value |
|---|---|
| **Mind ID** | `<mind_id>` |
| **Base Model** | `<base_model_id>` |
| **Adapter Format** | PEFT / MLX compatible `adapter.safetensors` (rank `r=64`, `alpha=128`, all-linear modules) |
| **Adapter Size** | `~XX MB` |
| **Training Pipeline** | Stage 1 CPT + Active Reading -> Stage 2 Response-Only Grounded Socratic SFT (5% general conversational anchor) |
| **Source Code Commit** | `<git_commit_sha>` |
| **Corpus SHA-256** | `<corpus_sha256_from_manifest>` |
| **Hygiene Audit Status** | `PASS` (0 boilerplate leaks, 0 editorial/translator intros) |

---

## Primary Data Provenance (100% Public Domain)

| Work Title | Edition / Translator | Source | License | Clean Words | Passages |
|---|---|---|---|---:|---:|
| `<Work 1>` | `<Translator>` | `<URL>` | `Public Domain (US)` | `<N>` | `<P>` |

Built deterministically using `minds/build_mind_corpus.py --mind <mind_id>` and audited via `--audit <mind_id>`.

---

## Blind Fidelity Evaluation (`eval/golden_prompts.json`)

Evaluated on the frozen 15-prompt timeless voice-note suite against base-model controls:

| System | Voice Authenticity (1–5) | Verbatim Quote Grounding | Corporate Leakage (`"As an AI..."`) | Reasoning Depth (1–5) |
|---|---:|---:|---:|---:|
| Base Model + System Prompt | `X.X` | `X%` | `X%` | `X.X` |
| Base Model + `memory.sqlite` RAG | `X.X` | `X%` | `X%` | `X.X` |
| **Mind Cartridge + `memory.sqlite` RAG** | **`X.X`** | **`X%`** | **`0%`** | **`X.X`** |

---

## Intended Use, Authenticity & Limitations

* **Intended Use:** Reflective conversation, philosophical exploration, education, comparative dialogue between thinkers, and creative study grounded in primary texts.
* **Authenticity Notice:** This adapter produces **simulated dialogue** inspired by the documented public-domain writings of `<DISPLAY_NAME>`. It is **not** the historical person and cannot know their true views on modern events. Whenever exact quotes are needed, consult the paired `memory.sqlite` verbatim citation output.
* **Historical Context:** Public-domain works reflect the language, assumptions, and blind spots of their era (`<ERA>`).

---

## Companion `lineage.json` Schema (Saved Beside Every Trained Artifact)

```json
{
  "schema_version": 1,
  "mind_id": "dubois",
  "mode": "lora_cartridge",
  "created_utc": "2026-12-25T00:00:00Z",
  "git_commit": "<40-char-sha>",
  "base_model": "<hf-repo-id>",
  "corpus_sha256": "<from minds/data/<mind_id>/manifest.json>",
  "corpus_words": 303366,
  "corpus_passages": 4706,
  "hygiene_status": "PASS",
  "training": {
    "seed": 2026,
    "stage1_cpt_steps": 600,
    "stage2_sft_steps": 400,
    "lora_r": 64,
    "lora_alpha": 128,
    "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    "completion_only_sft": true,
    "anchor_ratio": 0.08
  },
  "eval": {
    "golden_suite": "eval/golden_prompts.json",
    "val_perplexity": 0.0,
    "corporate_leak_rate": 0.0,
    "blind_win_rate_vs_prompt": 0.0
  }
}
```
