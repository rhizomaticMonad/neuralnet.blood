# Features & Ways of Working — `aimodel.blood`

> **A quiet, local-first companion for turning spoken thought into lasting works — and eventually, your own personal model.**

Most AI tools want to replace your voice or trap you in an endless chat window. `aimodel.blood` is built around a different philosophy: **you remain the author of your own thoughts.** The software sits quietly beside your notes, remembers what you've said across time, tracks how your ideas evolve, brings in real verified voices from history as a second opinion, and helps you turn refined thoughts into gifts, conversations, prompts, and eventually a private model of how *you* think.

---

## The 5 Places to Stand On

| Stage | Place | What You Do | What the Software Does |
|---|---|---|---|
| **1. Walk** | **Capture** | Speak freely on a walk — life, metaphysics, ideas, half-formed intuitions. | Holds raw memos with exact time metadata so you never have to mention the time. |
| **2. Sit** | **Metabolize** | Listen back, type what matters (e.g. in Neovim), prune spur-of-the-moment filler. | Extracts each pruned bullet as a timestamped, addressable **Kernel** and records `v1 → v2 → v3` diffs as your thinking evolves. |
| **3. Mirror** | **React & Connect** | Read calmly on a predictable rhythm — never interrupted mid-flow. | Surfaces past-self resonance (*"have I mentioned something like this before?"*) and real verbatim passages from your 35-mind Founding Library (*"another opinion"*). |
| **4. Pivot** | **Artifacts & Gifts** | Decide what a cluster of thoughts wants to become. | Packages refined thoughts + optional verified passages into a **Gift** for someone you care about, a **Conversational Handle**, a **Build Prompt**, or a **Public Piece**. |
| **5. Compound** | **Your Own Model** | Automatic byproduct of months of making clean works for yourself. | Exports only your pruned, approved works into `neuralnet.blood --personal` to train a private on-device Personal Mind. |

---

## Live Today (Built & Verified)

Everything below is implemented in pure Blood (`36/36` tests passing, `0` lint findings) and compiled into a single native binary (`.blood/aimodel`).

### 1. Timestamped Informational Kernels & Evolution Over Time
- **Pruned Bullet Extraction (`.blood/aimodel kernels sync <file.md>` & automatic on every Gather beat):** Turns bullet points from rolling Neovim files (like `meditative-endgame.md`) into individual addressable **Kernels** with automatic `lived_at` / `updated_at` timestamps — while ignoring raw unpruned transcript noise.
- **Automatic Thought Evolution (`v1 → v2 → v3`):** When you refine or rephrase a bullet later, `aimodel.blood` detects the evolution, keeps every previous version, and computes a unified diff between revisions (`.blood/aimodel kernels evolve <ID | query>`).
- **Past-Self Resonance (`.blood/aimodel kernels resonate <query>` & `search_kernels` tool):** Answers *"have I mentioned something like this before?"* across all files and dates, showing which exact concepts resonated and how many times the thought has evolved.

### 2. 35-Mind Founding Library Second Opinion ($0 Offline, Pure Blood)
- **Read-Only `neuralnet.blood` Bridge (`.blood/aimodel minds list|ask` & `search_minds` / `MindMemoryTools`):** Opens `neuralnet.blood/minds/data/<mind>/memory.sqlite` directly read-only via pure-Blood `bsqlite` (zero Python, zero FFI, zero risk of modifying your library).
- **Verified Verbatim Passages:** Pulls word-for-word passages with exact author, book title, section, and paragraph citations across all 35 audited minds (`jung`, `dubois`, `marcus_aurelius`, `spinoza`, `emerson`, `zohar`, `taoism`, `whitman`, `woolf`, etc.) — zero hallucinated quotes.

### 3. Shareable Gift Artifacts (Person-to-Person Thought Exchange)
- **Gift Generator (`.blood/aimodel gift <topic> [--for NAME] [--mind M] [--out FILE]`):** Packages your matching pruned kernels (+ optional verified passages from a thinker in your library) into a warm, self-contained Markdown Gift with a **"Your Walk / Your Notes Back"** invitation section — built for asynchronous, high-care thought exchange with family, friends, and collaborators.

### 4. Clean Personal-Model Export (Stage 5 → `neuralnet.blood --personal`)
- **Zero-Noise Dataset Export (`.blood/aimodel export [--out DIR]`):** Atomically writes `personal-kernels.md` and `personal-cpt.jsonl` containing *only* your pruned Kernels and consolidated Briefs (with timestamps & revision counts, zero throwaway filler), ready for local on-device Personal Mind training.

### 5. Calm Two-Phase Rhythm & Interactive Blood TUI
- **Quiet Gather Heartbeat + Predictable Consolidation Alarm:** Costs **$0 / 0 LLM calls** when nothing changed; writes user-visible files atomically (`std.sys.Fs.write_atomic`) so open Neovim buffers never corrupt.
- **Interactive TUI (`.blood/aimodel tui`):** Four live tabs — **Brief**, **Kernels** (with revision counts & status), **Proposals** (with inline unified diffs and 1-key `[a]` approve / `[r]` reject), and **Flight Recorder** traces.

### 6. Structural Safety, FinOps Gates & $0 Offline Time-Travel
- **"Read Freely, Propose Mutations":** Never silently overwrites your notes, `agent.toml` (comments preserved), or skills (`skills/*.md`).
- **Formally Verified Taint Firewall (`pkg/verify`):** Exhaustively proved across all action sequences that untrusted web reads permanently lock out live mutations.
- **Compile-Time Capability Walls (`caps`):** Core packages (`pkg/llm`, `pkg/store`, `pkg/harness`, `pkg/eval`) cannot access `.Net` or `.Env` at compile time.
- **Pre-Flight Token Caps & Flight Recorder:** Enforces window + daily token limits (`Llm.Budgeted`), records every LLM exchange cleanly to SQLite (`Llm.FlightRecorder` with `std.Redacted<str>`), and grades historical beats offline at $0 API cost (`.blood/aimodel replay <beat>` + `pkg/eval`).

---

## Everyday Commands

```sh
# Stage 2: Extract timestamped Kernels, check past-self resonance, watch thoughts evolve
.blood/aimodel kernels sync meditative-endgame.md
.blood/aimodel kernels list
.blood/aimodel kernels resonate "natural agency conditioning"
.blood/aimodel kernels evolve 3
.blood/aimodel kernels evolve "cognitive investments"

# Stage 3: Pull verified verbatim passages from neuralnet.blood's 35-mind library ($0 offline)
.blood/aimodel minds list
.blood/aimodel minds ask "freedom reason mind" --mind spinoza

# Stage 4: Package pruned kernels + verified quotes into a Gift for someone you care about
.blood/aimodel gift "walking meditation agency" --for Mom --mind marcus_aurelius --out data/briefs/gift-for-mom.md

# Stage 5: Export only your pruned works for local neuralnet.blood --personal training
.blood/aimodel export --out data/personal-export

# Living Heartbeat, Proposals, Memory, Replay & Interactive TUI
.blood/aimodel init [agent.toml]                 # Create starter config, folders & skill
.blood/aimodel beat [--consolidate]              # Run one Gather beat (+ optional Brief)
.blood/aimodel daemon [--poll-secs 5]            # Run quiet background heartbeat loop
.blood/aimodel tui                               # Brief, Kernels, Proposals & Flight Recorder TUI
.blood/aimodel proposals [list|approve|reject]   # Review & apply unified diffs atomically
.blood/aimodel memory <query...>                 # Search durable briefs & fresh findings
.blood/aimodel replay [list | BEAT_NUM]          # Inspect or offline-score past beats ($0 API)
```

---

## Next Horizon

- **Stage 1 Friction Remover (`Source.VoiceNotes`):** Automatic local voice-memo inbox + on-device transcription (`mlx-whisper` / `whisper.cpp`) carrying true wall-clock capture timestamps (`As-lived` vs `As-written`), eliminating Voice Memos ↔ Neovim tab-switching.
- **Live Daemon Inside TUI (`scope` + `Channel`):** Run the heartbeat loop concurrently inside `.blood/aimodel tui` with live pulse updates and clean `CancelToken` shutdown.
- **Local Model Layer (`Llm.Local`):** Connect `service llm.Llm` directly to a local `mlx-lm` / `Neutrino-2` / `neuralnet.blood` server running your Personal Mind + 35-Mind Arrow Council 100% offline.
