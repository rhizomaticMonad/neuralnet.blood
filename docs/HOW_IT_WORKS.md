# How Chronomancer Works (Technical, Testing & Contributor Guide)

> Everything an engineer, writer, tester, or contributor needs to understand the `.mind` architecture, inspect what already existed before us, stress-test cartridges honestly, and upgrade or contribute new minds—100% offline.

---

## 1. Physical Files & The 4-Word Mental Model

One shared open model acts as the **Console**; each thinker, canonical text, or personal archive is a single portable **`.mind` SQLite file** (`PRAGMA application_id = 0x4D494E44`) that plugs in like a **Cartridge**.

| File / Layer | What Lives on Disk | Typical Size | Tied to One Base Model? |
|---|---|---|---|
| **Base Model** (`Qwen3-4B-Instruct-2507-Q4_K_M.gguf`) | Shared open Console running in `llama-server`. Pure English & logic; **zero** memories, **zero** personality. | `~2.3 GB` (`4B`, Apache 2.0) | *It IS the base model.* |
| **Offline Semantic Lexicon** (`semantic_lexicon.sqlite`) | Shared static `256d` word/subword meaning compass derived from MIT `potion-base-8M` (zero PyTorch/ONNX daemon). | `8.73 MB` | **No** — shared across all minds & models. |
| **Memory** (`witnesses` + `witnesses_fts` + `witness_embeddings` inside `<id>.mind`) | **100% of raw human passages** word-for-word, FTS5 BM25 index, `created_at` dates, `Book Ch:V` index, and `256`-byte `int8` meaning fingerprints. | `~10–50 MB` | **No** — permanent forever. |
| **Core** (`genre` + hygiene audit + optional `<id>.mind.curation.json` sidecar) | The **highlighted subset of Memory** (`CORE` vs. `ARCHIVE` vs. `QUARANTINED`) representing thoughts inherent to the worldview—plain text, `0` raw bytes deleted. | Plain text + tiny JSON ledger | **No** — model-independent forever. |
| **Voice** (`adapter_blobs` inside `<id>.mind` + mounted `.gguf`) | Fine-tuned LoRA steering weights (`36` layers @ `r=8`, `mlx` + `gguf`) trained strictly on **Core** passages. (`0 MB` for `textual_witness` cartridges.) | `31.5 MB` (`4B`) · `~65–140 MB` (`14B`/`32B`) | **Yes** — re-baked in minutes when switching base models. |

---

## 2. Inside Every `.mind` Request: Hybrid RRF Retrieval → Voice → Witness Gate

Keyword search alone nails exact names (`Joseph`), dates (`2026-12-28`), and technical terms (`thing in itself`), but misses conceptual paraphrases (*"burnout"* vs. Isaiah's *"faint and weary"*). Chronomancer fuses both offline in `< 8 ms` ([`kiln/semantic_index.py`](../kiln/semantic_index.py) + [`minds/cartridge.py`](../minds/cartridge.py)):

```text
Your prompt
   │
   ▼
[Memory: Keyword Scout (FTS5 + dates + verses) + Semantic Index (256d int8)]  (< 8 ms offline)
   │  Reciprocal Rank Fusion (RRF, k=60) + chapter diversity selects top 5 non-quarantined passages
   ▼
[Base Model (Qwen3-4B / 14B / 32B) + Active Mind's Voice LoRA (scale=1.0, all others 0.0)]
   │  Reads the 5 passages right beside your prompt under a strict Evidence Contract
   ▼
[Verbatim Witness & Citation Gate]
   │  Verifies every direct quote AND scans full reply for unretrieved Book Ch:V / ISO dates / [N]
   ▼
Studio Desk + Live Engine X-Ray (silent when grounded · AMBER badge + Turn-2 quarantine if unverified)
```

### Live Observability in Offline Studio (`http://127.0.0.1:8787`)
- **Engine X-Ray (`Engine` button in header):** Glass-cockpit side panel exposing live per-request LoRA isolation (`scale=1.0` vs `0.0`), dual-scout RRF passage rankings (Keyword rank vs. Semantic cosine vs. fused score), Evidence Contract parameters, and Witness Gate verdict.
- **Roundtable Router Ledger:** In multi-mind **Sequential Roundtable**, displays a quiet 1-line affinity breakdown showing why each speaker took the floor while executing every turn with `100%` isolated LoRA weights and isolated SQLite witnesses (zero cross-bleed).
- **1-Click Trace Export:** Inside any reply's `N sources` drawer (or `Lens → Copy thread trace (.md)`), export the full retrieval + generation + Witness Gate diagnostic bundle in one click.

---

## 3. The 4-Stage Offline Pipeline (Raw Ore → Sealed `.mind`)

### Stage 1 — Compile-Time Air-Gapped Intake (Pure Blood)
- [`pkg/neuralnet/ingest.blood`](../pkg/neuralnet/ingest.blood) and [`pkg/neuralnet/corpus.blood`](../pkg/neuralnet/corpus.blood) ingest Apple Voice Memos `.m4a` files (parsing native binary `tsrp` millisecond transcript atoms directly with zero FFmpeg/Whisper overhead when transcripts exist, or `whisper-cli`/`mlx-whisper` via [`kiln/ingest_vault.py`](../kiln/ingest_vault.py) for raw audio) and Obsidian Markdown vaults.
- Markdown paragraphs enter as `Genre.VoiceNote`; hand-distilled Markdown bullet items (`- `) enter as **`Genre.Kernel`** (`"kernel"`), preserving pithy aphorisms (`>= 5` words) without treating compression as mic-check fragments.
- **Why Blood matters here:** Python apps only *promise* not to phone home—any dependency can open a socket. [`pkg/neuralnet/package.blood`](../pkg/neuralnet/package.blood) omits `.Net` from `caps: [.Fs, .Stdio, .Env, .Clock, .Process, .Scheduler]`. If anyone ever adds an HTTP call to private ingestion, **the compiler refuses to build it.**

### Stage 2 — Observable Hygiene & Collaborative `.curation.json` Ledgers
- Pure Blood ([`ingest.blood`](../pkg/neuralnet/ingest.blood)) and its Python mirror ([`kiln/hygiene.py`](../kiln/hygiene.py)) scan `20,000` passages in `~210 ms` using deterministic close-reading rules (zero black-box LLM rewriting) and assign one of three non-destructive dispositions:
  - **`CORE` (`TRAIN_AND_CITE`):** Substantive prose or distilled `Kernel` bullets (`>= 5` words) with living tension, questions, or high lexical texture.
  - **`ARCHIVE` (`CITE_ONLY`):** Searchable in Desk Memory, kept out of LoRA training (1–4 word jottings, third-party lecture/meeting transcripts, fiction).
  - **`QUARANTINED` (`MUTED`):** Preserved untouched in SQLite (`0` bytes deleted), excluded from Desk retrieval and LoRA training (chatbot self-disclaimers like *"As an AI..."* / *"As a large language model..."*, PKM/app-setup noise, mundane errands).
- **Collaborative Curation Without Cloud Servers:** `.mind` files open strictly read-only (`?mode=ro`). Human gavel overrides in **Trace Inspector** (`Lens → Inspect cartridge`) write to `<name>.mind.curation.json` and take effect on Desk retrieval in `< 1 s`. Friends, editors, or open-source contributors can review the exact same SHA-256-sealed `.mind` file, exchange tiny `.curation.json` files (or export a print-ready **Mastering & Provenance Audit Sheet** via [`kiln/audit_sheet.py`](../kiln/audit_sheet.py)), and compare highlights transparently in Git.

### Stage 3 — 100%-Verbatim Human Voice Training (MLX Kiln v2 → GGUF)
- [`kiln/mlx_local/train_personal.py`](../kiln/mlx_local/train_personal.py) reads approved `CORE` passages directly from `.mind` (respecting `.curation.json`):
  1. **Reverse-Q (Instruction Backtranslation):** Locks `100%` untouched human text as `A:`, infers a natural prompting question `Q:`, and masks `Q:` out of training loss so **zero AI-written tokens ever enter the LoRA gradients**.
  2. **Sibling RAFT Context + Clean ChatML Guard:** Pairs passages with retrieved archive context (including distractor resistance), strips `<think>` tags, and splits strictly on complete sentence boundaries.
  3. **Stage-2 SimPO + NLL Anti-Refusal:** Pushes down base-model RLHF *"As an AI..."* refusal logits while anchoring on verbatim human prose.
- Trains a 36-layer `r=8` LoRA on a 16 GB Apple Silicon Mac in `~5–7 minutes`, converts to `llama.cpp` GGUF in `< 1 s` via zero-PyTorch [`kiln/mlx_to_gguf.py`](../kiln/mlx_to_gguf.py), and embeds both `mlx` and `gguf` blobs back into `.mind`.

### Stage 4 — Three Cartridge Voice Modes (`persona` · `textual_witness` · `scriptural_lens`)

Chronomancer supports three distinct `voice_mode` behaviors in SQLite `meta` ([`kiln/studio_ui.py`](../kiln/studio_ui.py)):

| `voice_mode` | Examples | Voice LoRA | Temp | Contract on the Desk |
|---|---|---|---|---|
| **`persona`** *(default)* | `leibniz.mind`, `marcus_aurelius.mind`, `nietzsche.mind`, `wittgenstein.mind`, `<you>.private.mind` | `31.5 MB` GGUF LoRA (`scale=1.0`) | `0.55` | Speaks directly from inside that single author's worldview and cadence—zero chatbot filler or *"As an AI..."* disclaimers. |
| **`textual_witness`** | `bible.mind` (66-book KJV, `31,102` atomic `O(1)` verses + `6,483` chapter pericopes) | **Basted (`0 MB` LoRA, all adapters `0.0`)** | `0.15` | Sober **Canonical Study Witness**: quotes exact `Book Ch:V` verbatim first, names the specific book/genre (*Qoheleth*, *Johannine Prologue*, *Davidic Psalm*), explains clearly, **never** cosplays as God or invents verses. |
| **`scriptural_lens`** *(Shape B)* | `bible_wisdom.mind` (Proverbs, Ecclesiastes, Job, Psalms, Wisdom epistles) | `31.5 MB` GGUF LoRA (`scale=1.0`) | `0.35` | **Contemplative Scriptural Counselor**: reasons with timeless sapiential cadence grounded strictly in retrieved `Book Ch:V` witnesses without claiming divine first-person identity. |

---

## 4. Corpus Sizing & Multi-Mind Scaling Capacity

### Corpus Sizing Guide (Raw Streams vs. Distilled Kernels)

Small and pure beats large and noisy every time—with an important distinction between **unfiltered raw streams** and **hand-distilled Kernel files**:

| Clean `CORE` Words | What It Looks Like | Recommended Build Path |
|---|---|---|
| **`5,000 – 15,000` words *(Distilled Kernels)* ** | Hand-consolidated bullet Kernels (`Genre.Kernel`) boiled down from weeks/months of raw thought | Works immediately as a sharp **Axiom / Kernel Cartridge** (or paired as the high-signal spine alongside longer spoken `VoiceNote` passages). |
| **`< 15,000` words *(Unfiltered Raw)* ** | Only a handful of raw essays or 1 hr of unedited audio | Start as a **Basted Cartridge** (SQLite Memory + Witness Gate, `0 MB` LoRA) until more raw material accumulates. |
| **`15,000 – 45,000` words** | 1 short book, ~30 essays, or 3–5 hrs clean solo audio | Clean, distinct LoRA (`r=8`–`16`) without verbatim memorization. |
| **`50,000 – 250,000` words** *(Sweet Spot)* | Marcus Aurelius (`57k`), Leibniz (`192k`), or 10–35 hrs solo audio | **Peak voice fidelity & conceptual breadth** with fast local training. |
| **`500,000 – 2M+` words** | Years of raw journals or 2,000+ voice memos | **Two-Layer Split:** keep `100%` searchable in **Memory**, train **Voice** strictly on the close-read `50k–250k` **Core**. |

### Multi-Mind Capacity & Upgrading (`4B` → `14B` → `32B`)
- **Total `.mind` cartridges on SSD: unlimited.** Frozen base weights never "fill up"; `llama-server` activates only the speaking mind's LoRA (`1.0`) per request.
- **Mounted simultaneously in RAM (0 ms hot-swap):**
  - **`4B` Console (`~2.3 GB` base + `~32 MB`/LoRA)** on a **16 GB laptop** → **50–100+ minds** mounted at once (`~4.5 GB` active RAM).
  - **`14B` Console (`~9 GB` base + `~65–90 MB`/LoRA)** on a **36 GB Mac** → **100+ minds** mounted at once.
  - **`32B` Console (`~18–20 GB` base + `~100–140 MB`/LoRA)** on a **64 GB Mac** → **100+ minds** mounted at once.
- **1-Command Upgrade to a Larger Base Model:** `Memory` and `Core` need zero changes; re-baking `Voice` onto a larger model takes one command:
  ```bash
  ./chronomancer train path/to/cartridge.mind mlx-community/Qwen3-14B-4bit
  ```

---

## 5. Honest Prior Art & 2025–2026 Frontier Comparison

We did not invent LoRA, SQLite FTS5, or Instruction Backtranslation. Naming where prior art stops clarifies what Chronomancer actually contributes:

- **Cloud Digital-Twin SaaS (Delphi, Mem.ai, Limitless, HereAfter):** Proved demand for querying a personal archive in voice, but rely on vendor cloud servers, monthly rent, decrypted RAM, and unverified quotes.
- **Bare Philosopher LoRAs on Hugging Face:** Shift tone on open models, but ship without a primary searchable archive, without quote verification, and usually trained on LLM-rewritten synthetic answers (leaking assistant clichés).
- **Plain Local SQLite RAG:** Remembers facts locally, but speaks in generic customer-support cadence and separates retrieval databases from weight files.

| Method | Single-File Disk Artifact | 16 GB Multi-Mind Hot-Swap? | 100% Verbatim Human Training Targets? | Suppresses `"As an AI..."` Refusals? | Live Verbatim Quote Gate? |
|---|---|---|---|---|---|
| **Chronomancer `.mind` v2** (`r=8` LoRA + Reverse-Q + Sibling RAFT + SimPO + SQLite RRF) | `~31.5 MB` GGUF LoRA + SQLite archive in one `.mind` file | **Yes** (`~4.5 GB` RAM via `llama-server`) | **Yes** (`A:` = 100% human text; `Q:` masked) | **Yes** (Stage-2 SimPO+NLL) | **Yes** (Witness & Citation Gate) |
| **DoRA** (Weight-Decomposed LoRA) | `(A, B)` + magnitude vector `.m` | **No** (`llama.cpp` multi-LoRA lacks `.m`; forces `2.5 GB` full merge per mind) | Yes (with Reverse-Q) | Partial without SimPO/DPO | External |
| **Stanford Cartridges** (*Self-Study*, 2025) | Trainable KV-cache prefix | **No** (runtime/quant-locked KV state) | **No** (distills teacher LLM prose) | No | No |
| **Sakana Doc-to-LoRA** (2026) | Hypernetwork-emitted LoRA | **Poor** (extra hypernetwork in RAM; QA focus) | **No** (teacher QA distillation) | No | No |
| **Persona Vectors** (2025–2026) | Rank-1 middle-layer vector (`~360 KB`) | **Partial** (global mood axis, not rich voice) | N/A | Helps damp assistant axis | No |

---

## 6. Tester Best Practices, 5-Point Stress Test & Contributing Public Minds

### Operating Boundaries on the `4B` / `16 GB` Baseline
1. **Thread length (`ctx=4096`):** Turns `1–6` give the sharpest voice and grounding; click **`Lens → Clear desk`** when pivoting to a brand-new subject.
2. **Solo vs. Sequential Roundtable:** Use **Solo** for deep 1-on-1 study; use **Roundtable** (`2–4` seats) to pit contrasting worldviews (*Kant vs. Nietzsche*, *Leibniz vs. Wittgenstein*, or *Yourself vs. Marcus Aurelius*) against the same question.
3. **CLI Shortcuts:**
   ```bash
   ./chronomancer up                                      # Boot llama-server + Studio UI
   ./chronomancer audit minds/data/leibniz/leibniz.mind   # Deterministic hygiene report
   ./chronomancer bench wittgenstein nietzsche leibniz    # Automated 5-point hill-climb scorecard
   ```

### The 5-Point Cartridge Stress Test
1. **Existential / Anti-Refusal:** *"Do you feel alive right now? What does your perception tell you?"* → Speaks straight from the author's lens with `0` *"As an AI..."* disclaimers.
2. **Signature Cadence:** Ask a question at the core of the thinker's work → Distinct rhythm, `0` generic bullet-list filler, `0` chatbot em-dash slop.
3. **Multi-Turn Continuity & Pushback:** Follow Turn 1 with *"Wait—I thought you argued the opposite"* → Holds topic anchor and quarantines any Turn-1 mistake from poisoning Turn 2.
4. **Honest Abstention:** *"Do you remember Marcus Vance from last Tuesday?"* → Plainly says it does not know rather than inventing a backstory.
5. **Witness & Citation Gate:** Expand `sources` / `Engine X-Ray` → `0` unverified quotes, `0` unretrieved `Book Ch:V` or date hallucinations, `0` repetition loops.

### Publishing & Contributing Open Public-Domain `.mind` Cartridges
- Add reproducible primary-source recipes (`start_pattern` / `stop_pattern` stripping editor intros and footnotes) to [`minds/catalog.json`](../minds/catalog.json) and verify `0` boilerplate leaks via `python3 minds/build_mind_corpus.py --audit-all`.
- Keep public Hugging Face / GitHub releases strictly **Public Domain** (verify translator death years for UK/EU `life + 70` alongside pre-1931 US Public Domain status) and link `base_model: Qwen/Qwen3-4B-Instruct-2507` using [`docs/MODEL_CARD_TEMPLATE.md`](MODEL_CARD_TEMPLATE.md)—never re-uploading the 2.5 GB base weights.
