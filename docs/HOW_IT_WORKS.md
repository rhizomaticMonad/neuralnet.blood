# How Chronomancer Works (Plain-English Technical Breakdown)

> Everything you need to explain Chronomancer clearly on camera, in docs, or to a skeptical engineer—without hiding behind hype or buzzwords.

---

## The One-Sentence Mental Model

**One shared `2.5 GB` open model acts as the *Console*; each person or thinker is a tiny, self-contained `.mind` SQLite file that plugs in like a *Cartridge*.**

| Component | What It Is | Size | Changes When? |
|---|---|---|---|
| **The Console** (`Qwen3-4B-Instruct-2507` GGUF via `llama-server`) | Pure language fluency & logic. Holds **zero** memories and **zero** personality. | `~2.5 GB` (Apache 2.0, free) | Swap whenever a better open model drops—or move to a 14B/32B model on a 36–64 GB laptop. |
| **The Cartridge** (`<name>.mind` or `<name>.private.mind`) | One single ACID SQLite database (`PRAGMA application_id = 0x4D494E44`) you own forever. | `~30–80 MB` | Evolves as you add new writings, voice notes, and curated versions (`v1 → v2 → v3`). |

Because the **file** and the **engine** are cleanly separated, you never pay monthly cloud rent, never get locked into a startup that might shut down, and every future breakthrough in open-source AI upgrades your `.mind` file for free.

---

## Inside Every `.mind` Cartridge: Two Strictly Separated Layers

Think of a `.mind` file as having **two pockets** modeled on how human memory works:

```text
┌──────────────────────────────────────────────────────────────────────┐
│  <name>.mind  (Single Portable SQLite File · 0 cloud dependency)     │
│                                                                      │
│  POCKET A — The Hippocampus (Verbatim Searchable Archive)            │
│    • Every essay, verse, or voice transcript preserved word-for-word │
│    • Dual offline scouts running in < 8 ms with zero ML daemon:      │
│        1. Keyword Scout: SQLite FTS5 + archaic/register synonyms     │
│           + `created_at` date index + exact `Book Ch:V` verse index  │
│        2. Semantic Index (`witness_embeddings`): 256-byte `int8`     │
│           meaning fingerprints (static `potion-base-8M` lexicon)     │
│    • Reciprocal Rank Fusion (RRF) + chapter diversity merges both    │
│      scouts into the 5 sharpest passages (skipping Quarantined URNs) │
│                                                                      │
│  POCKET B — The Neocortex (31.5 MB LoRA Voice Weights)               │
│    • Tiny mathematical lens ("Low-Rank Adapter") trained ONLY on     │
│      your sharpest, close-read Core passages                         │
│    • Teaches the Console your rhythm, worldview, and cadence—        │
│      WITHOUT filling the weights with errands or app-setup chatter   │
│    • (Optional: `0 MB` for `textual_witness` corpora like the Bible) │
└──────────────────────────────────────────────────────────────────────┘
```

### How the Semantic Index Works (And How Pocket A + Pocket B Team Up)
Keyword search alone is like the alphabetical index in the back of a textbook: unbeatable for exact names (`Joseph`, `Benjamin`), dates (`December 2025`), or technical terms (`thing in itself`), but blind when you ask about *"burnout"* and Isaiah wrote *"faint and weary"*, or *"worrying about what people think"* and Marcus Aurelius wrote *"regard other men's opinions"*.

Chronomancer's offline Semantic Index ([kiln/semantic_index.py](../kiln/semantic_index.py)) solves this without running PyTorch, ONNX, or any cloud embedding API:
1. **One `8.73 MB` static lexicon (`~/.chronomancer/models/semantic_lexicon.sqlite`):** Built once from MIT-licensed `potion-base-8M`. Every English word/subword already has a pre-computed 256-coordinate "meaning compass."
2. **One `256`-byte fingerprint per passage (`witness_embeddings` inside each `.mind` file):** Indexing averages a passage's word coordinates into a tiny `int8` vector stored right beside its verbatim text (`~1.6 MB` for all 6,483 Bible pericopes; `~0.4 MB` for Kant).
3. **Two scouts, one shortlist (RRF):** On every question, Pocket A runs **Keyword + Semantic** in parallel (`< 8 ms` warm) and fuses both rankings via Reciprocal Rank Fusion (`k=60`) plus per-chapter diversity decay—so exact hits and conceptual/metaphorical hits lift each other cleanly.
4. **Clean relay to Pocket B:**

```text
Your question
   │
   ▼
[Pocket A: Keyword Scout + Offline Semantic Index]  (~5–8 ms, 100% offline)
   │  hands the 5 sharpest verbatim passages right beside your question
   ▼
[Console (Qwen3-4B) + Pocket B (Mind's LoRA Voice)]
   │  reads those 5 passages with strict Evidence Contract & speaks in voice
   ▼
[Witness Gate]
   │  checks every quote AND every Book Ch:V / date back against Pocket A
   ▼
Reply on your Desk (quiet when clean · amber badge if unverified/unretrieved)
```

- **Zero retraining required:** Upgrading Pocket A's search never touches Pocket B's trained LoRA weights—every existing `.mind` file gets sharper immediately, and upgrading from 4B to 14B/32B later carries both your verbatim archive and semantic fingerprints along in the same file.

### Why Two Layers Matter (And Why Raw Dumps Fail)
- **Leibniz works on a tiny 4B laptop model** because three centuries of editors separated `192,000` words of pure philosophical writing from his everyday errands.
- **Un-audited voice dumps fail** because thousands of raw voice memos contain grocery reminders, software troubleshooting, and moments where you read an AI chatbot's screen out loud. If those leak into Pocket B (or get pulled as top search results), the model snaps back into polite chatbot phrasing.
- **Mastering fixes this without deleting history:** 100% of your raw archive stays safe in SQLite (`0` bytes deleted), while only clean, verified Core prose trains Pocket B.

---

## The End-to-End Pipeline (Point A → Point B)

### Stage 1 — Local-Only Intake (Compile-Time Data Diode)
- Your private files (Obsidian Markdown, plain notes, or Apple Voice Memos `.m4a` files with built-in millisecond `tsrp` transcripts) are ingested locally by our **pure-Blood** binary ([ingest.blood](../pkg/neuralnet/ingest.blood)).
- **Why Blood here?** Most Python apps only *promise* not to phone home. Our private ingestion package (`pkg/neuralnet`) declares **zero `.Net` capability** in `package.blood`—the compiler refuses to build it if any network socket is ever added. Private files stay strictly outside Git (`~/.chronomancer/private_vault/`) and are hard-blocked from cloud GPU scripts.

### Stage 2 — Observable Hygiene & The Trace Inspector
- Pure Blood scans `20,000` passages in **~210 ms** using deterministic, genre-aware close-reading rules (no black-box AI rewriting!) and sorts every passage into three buckets:
  1. **`CORE` (Neocortex + Desk):** High-texture, substantive prose with living tension/ideas.
  2. **`ARCHIVE` (Hippocampus only):** Searchable verbatim memory, kept out of LoRA weights (short notes, third-party transcripts, fiction).
  3. **`QUARANTINED` (Muted contaminant):** Spoken chatbot echoes, Obsidian/PKM setup noise, mundane errands, mic-check fragments—**preserved untouched in SQLite**, immediately excluded from Desk retrieval and training.
- Inside the offline **Studio Trace Inspector** (`Lens → Inspect cartridge`), **the human holds the gavel**:
  - `.mind` files stay strictly read-only (`?mode=ro`, preserving their `SHA-256` fingerprint).
  - Any override (`Core | Archive | Quarantine`) or human author-name fix saves to a reversible sidecar (`<name>.mind.curation.json`) and takes effect on live Desk replies in `< 1` second.
  - One click exports a print-ready **Mastering & Provenance Audit Sheet** (`.html` or `.md`) showing exact word counts, contaminant checks, human gavel log, and cryptographic hashes.

### Stage 3 — Local Voice Training (LoRA + Instruction Backtranslation)
- Instead of fine-tuning a whole 4-billion-parameter model (which would take a server rack and create a multi-gigabyte file per person), we train a **LoRA adapter** (`~28 MB` in GGUF format)—a lightweight set of steering weights that snaps onto the shared `2.5 GB` Console on demand.
- **How we avoid "AI slop" during training (Instruction Backtranslation / Reverse-Q):**
  - Classic fine-tuning asks an LLM to *rewrite* your notes into Q&A answers—which contaminates your voice with em-dashes and corporate phrasing.
  - Chronomancer reverses it: your **100% untouched human words** stay as the **Answer (`A:`)**, and the local model only generates the natural **Question (`Q:`)** that would have prompted that passage.
  - Training masks out `Q:` so gradient updates **only learn from verbatim human tokens**. Zero AI-authored words enter your weights.
- **Clean ChatML Guard:** We strip hidden `<think>` tags and split chunks strictly at complete sentence boundaries so token #0 never starts mid-word or fires stray special tokens.
- **Speed & Cost:** Trains locally on a 16 GB Apple Silicon MacBook via MLX in **~4–7 minutes for `$0`**, then converts in `< 1` second via [mlx_to_gguf.py](../kiln/mlx_to_gguf.py) into a portable `31.5 MB` `adapter.gguf` (all 36 layers @ `r=8`).

### Stage 4 — Offline Inference, Multi-Mind Hot-Swapping & Verification
When you send a message in the offline Studio (`http://127.0.0.1:8787`):
1. **Loopback Data Diode:** Studio only talks to `127.0.0.1` (`llama-server` on port `8080`). Zero external network requests; works with Wi-Fi completely turned off.
2. **Per-Request LoRA Isolation:** `llama-server` loads all mounted `31.5 MB` cartridges once in RAM and activates **only** the requested mind's adapter (`scale=1.0`, every other adapter strictly `0.0`; `textual_witness` cartridges explicitly zero all LoRAs) on each request. In **Sequential Roundtable**, Mind A speaks with 100% Mind A weights + Mind A sources, then Mind B responds with 100% Mind B weights + Mind B sources—**zero cross-bleed**.
3. **Hybrid Witness Retrieval + Recency Placement (Pocket A):** SQLite runs FTS5 + Offline Semantic Index (`RRF`) filtering out `QUARANTINED` URNs, carries forward prior *user* topic anchors on pushbacks (`"I thought..."`, `"Wait..."`), quarantines any amber-flagged or pushed-back prior assistant reply so Turn-1 mistakes can't poison Turn 2, and places the **5 verbatim passages directly beside your current question** under a strict Evidence Contract (`temp=0.15` for `textual_witness`, `0.55` for `persona`).
4. **Anti-Sycophancy Modes:**
   - *Challenge first (Bar Plugta):* surfaces your strongest hidden premise and blind spot first.
   - *Questions only (Quaker Clearness):* zero praise, zero advice—2–4 honest open questions.
5. **Verbatim Witness & Citation Gate + 1-Click Trace Export:** After the reply generates, every quoted span is verified verbatim against SQLite **and** the entire reply (quoted and unquoted) is scanned for any `Book Ch:V`, ISO date, or `[N]` index absent from the retrieved passages (`AMBER: UNRETRIEVED_CITATION`). Inside each turn's collapsible `N sources` drawer, **`Copy trace`** (and **`Lens → Copy thread trace (.md)`**) copies the full diagnostic bundle in one click.

---

## Two Cartridge Modes: Persona Minds vs. Canonical Textual Witnesses

Chronomancer separates two fundamentally different kinds of `.mind` cartridges via `voice_mode` in SQLite `meta`:

| Mode | Examples | Pocket A (SQLite Archive) | Pocket B (LoRA Weights) | How It Speaks |
|---|---|---|---|---|
| **`persona`** *(default)* | Marcus Aurelius, Leibniz, Kant, Hegel, Nietzsche, Wittgenstein, `me.private.mind` | Full verbatim archive indexed by FTS5 + `created_at` dates | `31.5 MB` GGUF LoRA (all 36 layers @ `r=8`, Reverse-Q + Sibling RAFT + SimPO+NLL) | Speaks **as** that single voice/lens without chatbot filler or AI disclaimers. |
| **`textual_witness`** | `bible.mind` (King James Version — all 66 books, 1,189 chapters, 31,102 verses, `19.46 MB`) | Atomic `verses` table (`O(1)` `Book Ch:V` lookup) + `6,483` chapter-bounded pericopes | **Basted (`0 MB` LoRA overhead!)** — sits at any Roundtable for free | Sober **Canonical Study Companion**: quotes exact `Book Ch:V` verbatim first, names the specific book/genre (*Qoheleth*, *Johannine Prologue*, *Davidic Psalm*), summarizes in clear modern prose, **never** cosplays as God or invents verses. |

*v2 Offline Hexapla Runway:* Because `bible.mind`'s `verses` table keys every verse by `(edition, osis, chapter, verse)` (`urn:bible:kjv:john:1:1`), parallel public-domain translations (World English, Koine Greek NT, Hebrew WLC, Latin Vulgate, Spanish Reina-Valera) and the 1836 *Treasury of Scripture Knowledge* (`500,000` cross-references) can live side-by-side inside the exact same offline SQLite cartridge.

---

## Corpus Sizing Guide (Is a Small Core Okay?)

**Yes — small and pure beats large and noisy every single time.**

| Clean Core Words | What It Looks Like | Best Approach |
|---|---|---|
| **`< 15,000` words** | Focused distilled nodes, a few essays, or 1–2 hrs of clean audio | Start as a **Basted Cartridge** (clean SQLite Witnesses + zero-noise search) or light low-rank LoRA so it doesn't memorize sentences verbatim. |
| **`15,000 – 45,000` words** | Refined personal node collection, 1 short book, or ~30 essays | Clean, sharp LoRA (`r=8`–`16`). Distinct voice without overfitting. |
| **`50,000 – 250,000` words** | Marcus Aurelius (`57k`), Leibniz (`192k`), or 10–35 hrs clean solo audio | **Peak sweet spot**—rich cadence, wide conceptual coverage, low noise. |
| **`500,000 – 2M+` words** | Years of raw journals or thousands of voice memos | **Two-Layer Split:** keep 100% searchable in Pocket A (*Hippocampus*), train Pocket B (*Neocortex*) only on the pruned `50k–250k` close-read core. |

---

## Honest Boundaries & FAQ (What Skeptics Ask)

### "Isn't this just RAG or a Custom GPT?"
No.
- **Custom GPTs / cloud SaaS** rent your thoughts back from third-party servers (which can shut down, change terms, or read plaintext in RAM), wrap your notes in generic corporate phrasing, and cannot change the underlying weights.
- **Plain RAG** pastes text snippets into a generic assistant—it remembers facts, but still *sounds* like a customer-support bot.
- **Chronomancer combines both locally:** Pocket A (SQLite + Witness Gate) handles exact verbatim recall and quote verification, while Pocket B (28 MB LoRA trained on 100% verbatim human prose) shifts the voice, cadence, and lens itself—all offline inside one file you own.

### "What can a 4B model on a 16 GB laptop actually do—and what can't it do?"
- **What it does well today:** Runs in `~4.5 GB` RAM at `~30–45 tok/s` completely offline, strips away chatbot filler, speaks in an unmistakable lens (like Leibniz's *Monadology* or your own distilled voice), and grounds answers in clickable verbatim archive passages.
- **What it is NOT:** A 4B model is not GPT-5 or a Frontier coding/math oracle. It can still misread dates if retrieval isn't date-indexed, or make mistakes on dense multi-step reasoning.
- **Why that isn't a dead end:** A 16 GB laptop running 4B is the *floor*, not the ceiling. Copy the exact same `.mind` file onto a 36 GB or 64 GB laptop running a 14B–32B local model (or next year's open weights) and re-bake Pocket B in minutes—the exact same archive gets dramatically smarter automatically.

### "How many `.mind` cartridges can one base model support—and does it depend on parameter count (4B vs 14B vs 32B)?"
- **Total library on disk: virtually unlimited.** The base model never "fills up" or gets confused because its weights stay frozen and only the active mind's LoRA is turned on (`scale=1.0`, every other adapter `0.0`) per request. You can keep 10, 100, or 1,000 `.mind` files on an SSD without degrading quality.
- **Mounted in RAM at once (instant 0 ms hot-swap): bounded by free RAM, not "brain capacity."**
  - **`4B` Console (`~2.3 GB` base + `~32 MB` per LoRA):** On a **16 GB laptop**, you can easily keep **50–100+ minds** mounted simultaneously in RAM.
  - **`14B` Console (`~9 GB` base + `~65–90 MB` per LoRA):** On a **36 GB Mac**, still **100+ minds** mounted at once.
  - **`32B` Console (`~18–20 GB` base + `~100–140 MB` per LoRA):** On a **64 GB Mac**, still **100+ minds** mounted at once.
- **What billions of parameters *actually* govern:** Larger base models don't hold "more minds"—they give *each individual mind* deeper reasoning, subtler nuance, and stronger multi-passage synthesis (while requiring more RAM for both the base weights and each LoRA).
- **At a Roundtable:** In **Sequential Roundtable** (each mind speaks at 100% on its own turn), there is zero cross-bleed regardless of table size (practically 2–6 voices for readability). Only *simultaneous weight blending* (merging voices into one reply) caps around 2–4 minds before styles muddy together.

### "What about prompt injection if I share a public `.mind` file?"
A LoRA-tuned model can still be talked into weird phrasing by adversarial prompts—never pretend weights alone are a security firewall. Real safety comes from **hard architectural walls**:
1. **Zero network capability** on private ingestion (Blood Data Diode),
2. **Read-only (`?mode=ro`)** cartridges with `SHA-256` seals,
3. **No unguarded tool execution** (`.mind` is counsel before you act, never an autonomous bot firing off texts or payments), and
4. **Separate public vs. private cartridges** (`PRIVATE` notes never enter a `PUBLIC` `.mind` export).
