# Chronomancer (`neuralnet.blood`)

**Make your thoughts talk back to you — offline, in one `.mind` file you own.**

Chronomancer is an open-source local mind foundry built in **Blood Lang** ([`pkg/neuralnet`](pkg/neuralnet/)) and zero-dependency Python ([`kiln/`](kiln/), [`minds/`](minds/)). It proposes a different way to think with large language models: instead of talking to one giant cloud model that mashes the whole internet together and flatters every prompt, you pair **one local open base model** with small, self-contained **`.mind` SQLite cartridges** (`~30–100 MB`) fine-tuned strictly on untouched human words—historical thinkers, your own voice memos and notes, and thoughts cultivated together with friends.

---

## The 4-Word Architecture

Every `.mind` cartridge is a single portable SQLite file (`PRAGMA application_id = 0x4D494E44`) holding two permanent/swappable layers that snap onto a shared local Console:

| Term | What It Actually Is | Size | Changes When You Upgrade Base Models? |
|---|---|---|---|
| **Base Model** *(Console)* | Shared open reasoning engine (`Qwen3-4B-Instruct-2507` on 16 GB laptops; `14B`/`32B` on 36–64 GB Macs). Holds **zero** memories and **zero** personality. | `~2.3 GB` (`4B`) | *This IS what you upgrade.* |
| **Memory** *(Pocket A)* | **100% of your raw human text** inside `.mind` SQLite (FTS5 keyword search + `256d int8` offline semantic index + dates, `< 8 ms` retrieval, `0` bytes deleted). | `~10–50 MB` | **No** — permanent forever. |
| **Core** *(Highlighted Memory)* | The **highlighted passages & distilled Kernels inside Memory** that are inherent to a worldview (leaving out errands, setup chatter, and chatbot echoes). | Plain text | **No** — model-independent forever. |
| **Voice** *(Pocket B LoRA)* | The fine-tuned LoRA adapter (`.gguf` + `mlx`) baked strictly from **Core** via 100%-verbatim Reverse-Q + SimPO, stored inside the same `.mind` file. | `~31.5 MB` (`4B`) | **Yes** — re-baked in minutes to fit a new Base Model. |

---

## Why Build This Way

- **Compile-Time Privacy Wall (Blood Lang):** [`pkg/neuralnet/package.blood`](pkg/neuralnet/package.blood) declares **zero `.Net` capability**. Private voice-memo and Obsidian ingestion is compiled without a network socket in it, scanning 20,000 passages in `~210 ms`.
- **100%-Verbatim Human Training (Zero AI Slop in Weights):** Voice adapters train via **Instruction Backtranslation (Reverse-Q)**—locking untouched human text as the target `A:` while masking the inferred prompt `Q:` out of training loss. Zero AI-written prose ever enters your weights.
- **Verbatim Witness Gate & Engine X-Ray:** Every direct quote and `Book Ch:V` / date citation is verified against SQLite (`AMBER` flag on any unverified quote or unretrieved citation). Open **Engine X-Ray** or **Trace Inspector** (`Lens → Inspect cartridge`) to see live RRF retrieval scores and hold the human gavel (`Core | Archive | Quarantine`).
- **Anti-Sycophancy & Collaborative Digestion:** Built-in *Challenge First (Bar Plugta)*, *Questions Only (Quaker Clearness)*, zero-bleed **Sequential Roundtable**, and non-destructive **`.curation.json` sidecar ledgers** so friends and communities can co-curate `.mind` editions without touching a cloud server.

---

## Quick Start (100% Offline on a 16 GB Laptop)

### 1. Verify the Pure-Blood Engine
```bash
blood check && blood test
```

### 2. Boot the Offline Studio (`llama-server` + `studio_ui.py`)
```bash
# 1-command launcher (mounts ~/.chronomancer base GGUF + all .gguf Voice adapters)
./chronomancer up
```
Or launch both processes explicitly:
```bash
# Terminal 1: Local multi-LoRA llama-server
llama-server \
  -m ~/.chronomancer/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  --lora-init-without-apply \
  --lora ~/.chronomancer/models/public_loras/leibniz.gguf,~/.chronomancer/models/public_loras/marcus_aurelius.gguf \
  --cache-type-k q8_0 --cache-type-v q8_0 --ctx-size 4096 \
  --host 127.0.0.1 --port 8080

# Terminal 2: Zero-dependency offline Studio UI + Engine X-Ray + Trace Inspector
python3 kiln/studio_ui.py \
  --minds-dir ~/.chronomancer/table_minds \
  --llm-url http://127.0.0.1:8080/v1 \
  --model qwen3-4b \
  --host 127.0.0.1 --port 8787
```
Open `http://127.0.0.1:8787` (turn Wi-Fi off to confirm zero network egress).

### 3. Build & Train Your Own `.private.mind` Locally (Apple Silicon MLX)
```bash
# Optional local training deps (Studio UI itself needs zero pip packages)
pip install -r kiln/requirements.txt

# 1. Ingest Apple Voice Memos (`tsrp` atoms) or Obsidian Markdown in pure Blood (zero .Net cap)
blood run --release --package neuralnet -- mind ingest-voice <RecordingsDir> ~/.chronomancer/private_vault/clean
blood run --release --package neuralnet -- mind personal my_name ~/.chronomancer/private_vault/clean ~/.chronomancer/private_vault/minds

# 2. Curate Core in Studio (`Lens -> Inspect cartridge`) and bake Voice locally (~5-7 min on 4B; 1-command 14B/32B upgrade)
./chronomancer train ~/.chronomancer/private_vault/minds/my_name/my_name.private.mind
```

---

## Documentation & Repository Map

| Path | Role |
|---|---|
| [`VISION.md`](VISION.md) | **Philosophy & Open Proposal** — Cognitive debt vs. cognitive interest, solo alignment, collaborative digestion, and anti-instant-gratification. |
| [`docs/HOW_IT_WORKS.md`](docs/HOW_IT_WORKS.md) | **Technical & Contributor Guide** — `Base Model / Memory / Core / Voice`, 3 cartridge modes (`persona`, `textual_witness`, `scriptural_lens`), RRF Semantic Index, Corpus Sizing, Prior Art, Blood Data Diode, and 5-Point Stress Test. |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | **Architecture Decision Records & Milestone Ledger** — Pure-Blood zero-alloc autograd, `.mind` schema, multi-LoRA architecture, and sequence-lab history. |
| [`RESEARCH_LOG.md`](RESEARCH_LOG.md) | **Empirical Lab Log** — Multi-seed `GatedDeltaNet-2 + InfiLoop + LLM-JEPA` ablations, `Q4_0` quantization, and blind Mind Cartridge evaluations. |
| [`pkg/neuralnet/`](pkg/neuralnet/) | Pure-Blood ML & `.mind` spine (`mind.blood`, `ingest.blood`, `corpus.blood`, `peft_mlx.blood`, SIMD autograd, `Q4_0`, `grammar.blood`). **Zero `.Net` capability.** |
| [`kiln/`](kiln/) | Offline Studio UI + Engine X-Ray ([`studio_ui.py`](kiln/studio_ui.py)), hygiene ledger ([`hygiene.py`](kiln/hygiene.py)), static Semantic Index ([`semantic_index.py`](kiln/semantic_index.py)), Apple Silicon MLX baker ([`mlx_local/train_personal.py`](kiln/mlx_local/train_personal.py)), and `< 1 s` GGUF converter ([`mlx_to_gguf.py`](kiln/mlx_to_gguf.py)). |
| [`minds/`](minds/) | 47-recipe Public-Domain Founding Library ([`catalog.json`](minds/catalog.json), [`LIBRARY.md`](minds/LIBRARY.md), [`build_mind_corpus.py`](minds/build_mind_corpus.py), [`cartridge.py`](minds/cartridge.py)). |
| [`site/index.html`](site/index.html) | Self-contained fine-press open-source showcase page (zero external assets, zero trackers). |
| [`LICENSE`](LICENSE) | Apache License 2.0 (see also [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)). |
