# Chronomancer (`neuralnet.blood`)

**One local open model. Many sovereign `.mind` cartridges. Zero cloud rent.**

Chronomancer is an open-source, offline-first mind foundry built in **Blood Lang** (`pkg/neuralnet`) and zero-dependency Python (`kiln/`, `minds/`). It turns curated public-domain works—or your own private essays, Obsidian notes, and Apple Voice Memos—into portable **`.mind` SQLite cartridges** (`~30–80 MB`) that run 100% offline in Airplane Mode on any **16 GB laptop**.

---

## Why This Exists

- **Console + Cartridge:** One shared `2.5 GB` open base model (`Qwen3-4B-Instruct-2507`, Apache 2.0 via `llama-server`) provides language and logic; each `.mind` file carries **Pocket A** (*Hippocampus* — verbatim FTS5 + date-indexed SQLite archive) and **Pocket B** (*Neocortex* — `28 MB` LoRA voice weights trained strictly on 100%-verbatim human text via Reverse-Q / Instruction Backtranslation).
- **Compile-Time Privacy Wall (Blood Lang):** Our entire Blood workspace (`pkg/neuralnet`) declares **zero `.Net` capability** in [`pkg/neuralnet/package.blood`](pkg/neuralnet/package.blood). Private ingestion and close-reading hygiene are physically incapable of opening a network socket at compile time—and scan 20,000 passages in `~210 ms`.
- **Observable Curation & Verbatim Witness Gate:** The offline Studio includes a non-destructive **Trace Inspector** (`Lens → Inspect cartridge`) where the human holds the gavel (`Core | Archive | Quarantine`), exports a SHA-256 **Mastering & Audit Sheet**, and verifies direct quotes sub-millisecond against source passages.
- **Anti-Sycophancy by Default:** Built-in *Challenge First (Bar Plugta)*, *Questions Only (Quaker Clearness)*, Honest Abstention, and zero-bleed **Sequential Roundtable** multi-LoRA hot-swapping.

---

## Quick Start (100% Offline on a 16 GB Laptop)

### 1. Verify the Pure-Blood Engine
```bash
blood check && blood test
```

### 2. Run the Offline Multi-Mind Studio (`llama-server` + `studio_ui.py`)
```bash
# Terminal 1: Start local llama-server with Qwen3-4B + your mounted 28 MB GGUF cartridges
llama-server \
  -m ~/.chronomancer/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  --lora-init-without-apply \
  --lora ~/.chronomancer/models/public_loras/leibniz.gguf,~/.chronomancer/models/public_loras/marcus_aurelius.gguf \
  --cache-type-k q8_0 --cache-type-v q8_0 --ctx-size 4096 \
  --host 127.0.0.1 --port 8080

# Terminal 2: Launch the zero-dependency offline Studio UI + Observable Trace Inspector
python3 kiln/studio_ui.py \
  --minds-dir ~/.chronomancer/table_minds \
  --llm-url http://127.0.0.1:8080/v1 \
  --model qwen3-4b \
  --host 127.0.0.1 --port 8787
```
Open `http://127.0.0.1:8787` (turn Wi-Fi off to verify zero network egress).

### 3. Forge Your Own Private `.private.mind` Locally (Apple Silicon MLX)
```bash
# Optional local training deps (Studio UI itself needs zero pip packages)
pip install -r kiln/requirements.txt

# 1. Ingest voice memos / markdown vault natively in pure Blood (zero .Net cap)
blood run --release --package neuralnet -- mind ingest-voice <RecordingsDir> ~/.chronomancer/private_vault/clean
blood run --release --package neuralnet -- mind personal my_name ~/.chronomancer/private_vault/clean ~/.chronomancer/private_vault/minds

# 2. Audit in Studio (`Lens -> Inspect cartridge`) and train local 4B LoRA on CORE passages only
python3 kiln/mlx_local/train_personal.py \
  --mind-file ~/.chronomancer/private_vault/minds/my_name/my_name.private.mind \
  --full-voice
```

---

## Repository Map

| Path | Role |
|---|---|
| [`pkg/neuralnet/`](pkg/neuralnet/) | Pure-Blood ML & `.mind` spine (`mind.blood`, `ingest.blood`, `corpus.blood`, `peft_mlx.blood`, SIMD autograd, `Q4_0`, `blood test` suite). **Zero `.Net` capability.** |
| [`kiln/studio_ui.py`](kiln/studio_ui.py) | Zero-dependency offline Studio UI (Streaming Desk, Sequential Roundtable, Observable Trace Inspector, Human Gavel sidecar). |
| [`kiln/hygiene.py`](kiln/hygiene.py) | Shared genre-aware hygiene auditor & non-destructive `.curation.json` ledger mirroring `pkg/neuralnet/ingest.blood`. |
| [`kiln/audit_sheet.py`](kiln/audit_sheet.py) | Print-ready HTML & Markdown Client Mastering & Provenance Audit Sheet renderer. |
| [`kiln/mlx_local/train_personal.py`](kiln/mlx_local/train_personal.py) | 100% local Apple Silicon MLX LoRA trainer (Clean ChatML + 100%-verbatim Reverse-Q + auto GGUF embed). |
| [`kiln/mlx_to_gguf.py`](kiln/mlx_to_gguf.py) | Zero-PyTorch NumPy MLX → `llama.cpp` GGUF LoRA converter (`< 1 s`). |
| [`minds/`](minds/) | Public-domain Founding Library (`catalog.json`, `build_mind_corpus.py`, `cartridge.py` date-aware retrieval & Witness Gate). |
| [`site/index.html`](site/index.html) | Self-contained fine-press showcase page (`chronomancer.me`, zero external assets). |
| [`chronomancer`](chronomancer) | 1-command local shortcut (`./chronomancer up`, `train`, `audit`, `bench`). |
| [`docs/TESTING_AND_UPGRADING.md`](docs/TESTING_AND_UPGRADING.md) | Tester best practices, 5-point stress test, and 1-command upgrade to 14B/32B models. |
| [`docs/HOW_IT_WORKS.md`](docs/HOW_IT_WORKS.md) | Plain-English technical breakdown & Corpus Sizing Guide. |
| [`docs/PRIOR_ART_AND_NOVELTY.md`](docs/PRIOR_ART_AND_NOVELTY.md) | Honest prior art, what Chronomancer innovates, Blood Lang differentiator, and four communication lenses. |
| [`VISION.md`](VISION.md) | Core philosophy (Authored Alignment, Console + Cartridge, Anti-Sycophancy). |
