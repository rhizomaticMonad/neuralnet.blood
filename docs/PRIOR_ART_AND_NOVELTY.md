# Prior Art, What Is New, and How to Speak About Chronomancer

> An honest field map: what already existed before us, what Chronomancer actually innovates, why **Blood Lang** is a real technical differentiator (not trivia), and how to explain this project clearly through four different lenses—to a customer, an open-source builder, an investor, or a philosopher.

---

## 1. What Came Before Us (Honest Prior Art)

Never pretend you invented LoRAs, SQLite, or RAG. Naming what already exists—and exactly where it stops—makes your actual innovation unmistakable to anyone technical.

| Prior Art | Examples | What It Solved | Where It Stops Short |
|---|---|---|---|
| **Cloud Personal AI / Digital Twin SaaS** | Delphi.ai, Coachvox, Limitless (acquired by Meta), Mem.ai (shutting down), HereAfter AI (404), Uare.ai | Proved people will pay `$1,000–$10,000/yr` to query a person's archive in their voice. | Cloud lock-in, platform mortality, monthly rent, plaintext decrypted in vendor RAM, sycophantic filler, and fabricated quotes. |
| **Standalone Philosopher LoRAs on Hugging Face** | `AlbertoB12/Stoicism2_Llama3.1-8b-lora`, `Reg1/marcus-aurelius-mistral7b-stoic-t1-support-lora`, `federicomoreno/marcus-aurelius-7b-qwen-sdk` | Proved small LoRAs can shift tone on open base models (`Llama` / `Mistral` / `Qwen`). | Shipped as bare weight files with **no searchable primary archive**, **no quote verification**, and typically trained on **AI-rewritten synthetic Q&A** (leaking corporate chatbot cadence). |
| **Local SQLite RAG / Agent Memory** | `Swarms` (`SqliteChannel`), local Obsidian RAG plugins, `hakua-memory` | Proved SQLite is a clean local store for text retrieval and chat history. | Pastes chunks into a generic assistant—remembers facts, but still **sounds like a customer-support bot** and rarely packs weights + memory into one portable format. |
| **Bible / Scripture Apps & AI Wrappers** | Logos, Accordance, Sefaria, BibleGPT, Bible.ai | Exact `Book Ch:V` lookup & intertextual links (Logos/Sefaria); quick natural-language Q&A (BibleGPT). | `$500–$3,000` proprietary lock-in (Logos) or irreverent "speaking as God" cosplay, misquoted verses, and cloud logging of deeply personal spiritual questions (BibleGPT). |
| **Research Precedents We Build Upon** | **Meta Humpback** (*Instruction Backtranslation*, Li et al.), **Stanford Cartridges** (KV-cache sidecars), **LoRA** (Hu et al.), **llama.cpp** multi-LoRA | Proved prompts can be back-translated from human text, and lightweight adapters can snap onto a shared base model. | Research papers—not a sovereign consumer file format, not paired with human-gavel curation, and not backed by compile-time privacy walls. |

---

## 2. What Chronomancer Actually Innovates

Chronomancer is not "another prompt wrapper" and not "another fine-tune script." Its innovation is **the unified sovereign artifact and craft system**:

1. **The Single-File `.mind` Cartridge (`PRAGMA application_id = 0x4D494E44`):**
   One portable, self-contained SQLite file (no `-wal` sidecars, SHA-256 verifiable) holding **both** **Pocket A** (*Hippocampus* — 100% verbatim FTS5 + `created_at` date index + offline `256`-dim `int8` static semantic index `witness_embeddings` fused via RRF in `< 8 ms` with zero ML daemon) **and Pocket B** (*Neocortex* — portable `31.5 MB` GGUF + MLX LoRA voice weights, or `0 MB` for canonical `textual_witness` corpora). Copy one ~60–100 MB file to a USB drive or a bigger Mac in 2029, swap the base model underneath, and your mind upgrades without losing a single word.
2. **100%-Verbatim Human Reverse-Q Voice Training:**
   Adapts Instruction Backtranslation strictly for **authorship preservation**: every target training token is **100% untouched human text** (`A:`), while the local model only infers the prompting question (`Q:`, masked out during loss). Zero AI-rewritten prose ever enters the weights.
3. **Live Verbatim Witness & Citation Gate + Observable Trace Inspector:**
   - Every direct quote is verified verbatim against SHA-256 source text **and** the full reply (quoted and unquoted) is audited for unretrieved `Book Ch:V` citations, ISO dates, or `[N]` indices (`AMBER: UNRETRIEVED_CITATION`); amber or user-pushed-back turns are automatically quarantined from poisoning Turn 2.
   - Every raw archive stays untouched (`?mode=ro`, `0` raw bytes ever deleted). Pure Blood separates high-texture Core prose from errands, Obsidian/PKM setup noise, and spoken chatbot echoes—while **the human holds the gavel** (`Core | Archive | Quarantine`) in a visual Trace Inspector that governs live Desk retrieval in `< 1` second and exports a cryptographic **Mastering & Provenance Audit Sheet**.
4. **One Local `2.5 GB` Model, Many Unblended Minds (16 GB Laptop Baseline):**
   Per-request LoRA isolation on `llama-server` (`Qwen3-4B-Instruct-2507`, Apache 2.0) runs a full Sequential Roundtable—seating your own mind across from Leibniz, Wittgenstein, Nietzsche, Marcus Aurelius, or Laozi in `~4.5 GB` RAM with **zero cross-bleed** and **Wi-Fi turned off**.
5. **Philosophical Spine Built Into the Software (Authored Alignment):**
   Instead of optimizing for flattery and engagement, Chronomancer builds **Anti-Sycophancy** directly into the desk: *Challenge First (Bar Plugta)*, *Questions Only (Quaker Clearness)*, and *Honest Abstention* when the archive doesn't know.

---

## 3. Why Blood Lang Is a Real Differentiator (Not Just a Language Choice)

Most AI projects are 100% Python glue wrapped around cloud APIs. Building Chronomancer's core in **Blood Lang** gave us properties that Python and JavaScript literally cannot guarantee—and gives builders a real, concrete reason to pay attention to Blood:

1. **Compile-Time Privacy Wall (Capability-Based Data Diode):**
   - In Python or Node, "we don't upload your data" is a policy promise—any package in `site-packages` or `node_modules` can open an HTTP socket silently.
   - In Blood, [`pkg/neuralnet/package.blood`](../pkg/neuralnet/package.blood) declares:
     ```blood
     caps: [.Fs, .Stdio, .Env, .Clock, .Process, .Scheduler]
     ```
     **Notice what is missing: `.Net`.** Our entire Blood workspace has **zero network capability**. If anyone ever tries to add an HTTP call or telemetry ping to private ingestion or cartridge packing, **the compiler refuses to build it.**
   - *Plain-English line you can say anywhere:* **"Other local AI apps promise not to upload your private vault; our private vault program is compiled without an internet plug even built into it."**
2. **Native Millisecond Binary Performance (Zero C/FFmpeg/Pandas Glue):**
   - Our single compiled pure-Blood binary parses **`2,303` raw Apple Voice Memos `.m4a` `tsrp` binary atoms (`1.32M` words) in `13.18 s`** and runs New-Criticism close-reading hygiene across **`19,991` passages in `210 ms`**—memory-safe, borrow-checked, zero GC pauses, and verified by `blood test` + fuzzing.
3. **One Cohesive Systems + ML Foundation:**
   - Native SQLite (`bsqlite`), bit-exact `PEFT → MLX` safetensors conversion, SIMD neural primitives, `Q4_0` quantization, and deterministic corpus hygiene all live inside one clean, auditable native package (`pkg/neuralnet`).

---

## 4. How to Speak About Chronomancer (Four Lenses)

Different people care about different truths of the same system. Never flatten them into one generic pitch:

### Lens A — To a Customer (Author, Founder, Coach, Family Historian)
> **Lead with custody, voice, and clarity—never compiler caps or LoRA math.**
> *"Most AI tools rent your thoughts back to you from a cloud server, flatter your assumptions, and invent fake quotes. I take your real essays, notes, and voice memos, help you prune out the everyday noise into your true philosophical spine, and master them into a single ~60 MB `.mind` file that runs 100% offline on the laptop you already own—in your unmistakable voice, with clickable verbatim citations and built-in pushback against your blind spots. Zero cloud upload. Zero monthly rent. You own the file forever."*

### Lens B — To Open-Source Builders & Hugging Face
> **Lead with verifiable proof, format design, and radical honesty.**
> *"We're publishing open-source `.mind` cartridges (`leibniz`, `wittgenstein`, `nietzsche`, `marcus_aurelius`, `taoism`, …) on top of Apache-2.0 `Qwen3-4B-Instruct-2507`. Each cartridge is one portable SQLite file combining FTS5+date-indexed verbatim primary texts with a 28 MB GGUF LoRA trained via 100%-verbatim Reverse-Q (zero AI-rewritten training targets). Clone the repo, turn Wi-Fi off, inspect the SQLite tables, run it in ~4.5 GB RAM on a 16 GB laptop—and notice the private ingestor is written in Blood with zero `.Net` capability at compile time."*

### Lens C — To Investors or Strategic Partners
> **Lead with the trust collapse, unit economics, and standard-setting moat.**
> *"Cloud personal-AI startups burned user trust in 2026 (Limitless sold to Meta, Mem.ai shutting down, HereAfter 404ing, Delphi charging $5k–$10k/yr for cloud-locked bots). Chronomancer flips the economics to ~$0 cloud COGS by moving inference onto the 16–64 GB laptops customers already own, anchored by an open single-file `.mind` standard (`0x4D494E44`). Open-source public minds drive bottom-up adoption and credibility; high-margin bespoke Mastering (`$2.5k–$15k`) and quarterly Re-Mastering (`$750/qtr`) monetize authors, retiring founders, and oral-history biographers immediately with zero idle GPU burn."*

### Lens D — The Philosophical Lens (From Finished Books to Atomic Bursts)
> **Lead with what has already been proven—and the obvious question it unlocks for living minds.**
> *"First, we proved that the minds of the past—Leibniz, Wittgenstein, Nietzsche, Hegel, Marcus Aurelius—can live again offline inside a 60 MB file on an ordinary laptop. Their finished books already separated their spine from their errands. That unlocks an obvious truth about the minds of today: modern people don't write 18th-century treatises—we think in atomic bursts of input (voice memos, fragments, late-night notes, evolving ideas). The real craft of our era is refining those atomic bursts into a living, fluid `.mind`—keeping 100% of raw memory safe in your Hippocampus while consciously curating what shapes your Neocortex."*

---

## 5. Technical Comparison: Chronomancer `.mind` vs. 2025–2026 ML Frontier

| Method / Architecture | What Lives on Disk | Fits 16 GB Multi-Mind Hot-Swap? | 100% Verbatim Human Training Targets? | Kills `"As an AI..."` Refusals? | Verbatim Quote Verification? |
|---|---|---|---|---|---|
| **Chronomancer `.mind` v2** (36-layer `r=8` LoRA + Sibling RAFT + SimPO+NLL + SQLite FTS5) | `~31.5 MB` GGUF LoRA + SQLite archive in one `.mind` file | **Yes** (`~4.5 GB` RAM on `llama-server`, trains in ~5–7 min locally) | **Yes** (Reverse-Q + SimPO `chosen` = 100% verbatim human text) | **Yes** (SimPO pushes down base RLHF refusal logits directly) | **Yes** (SQLite + live Witness Gate) |
| **DoRA** (Weight-Decomposed LoRA) | LoRA `(A, B)` + magnitude vector `.m` | **No** (`llama.cpp` GGUF multi-LoRA lacks `.m`; must merge into `2.5 GB` per mind) | Yes (if paired with Reverse-Q) | Partial (SFT-only unless paired with DPO/SimPO) | External RAG needed |
| **Stanford Cartridges** (*Self-Study*, 2025) | Compressed trainable KV-cache prefix | **No** (quant/runtime-locked KV tensors; not GGUF `--lora` portable) | **No** (distills full-context teacher LLM answers = AI cadence) | No (inherits teacher RLHF priors) | No (lossy KV state) |
| **Sakana Doc-to-LoRA** (2026) | Hypernetwork-emitted LoRA in `<1s` | **Poor fit** (extra hypernetwork in RAM; ephemeral QA focus) | **No** (meta-trained on teacher QA distillation) | No | No |
| **Anthropic Persona Vectors** (2025–2026) | Rank-1 middle-layer steering vector (`~360 KB`) | **Partial** (global mood steering, not per-mind rich voice) | N/A | Helps damp global `"Assistant Axis"` | No |

---

## 6. Hugging Face Release Playbook (How Open Proof Fuels Bespoke Craft)

- **Never re-upload Qwen's 2.5 GB base weights.** Link `base_model: Qwen/Qwen3-4B-Instruct-2507` in each Hugging Face `README.md` YAML header so Hugging Face automatically attaches your cartridges to Qwen3-4B's official Model Tree for free discovery.
- **Ship 6 verified, worldwide Public Domain philosopher minds + `bible.mind` for v1** (100% pre-1929 Public Domain: `marcus_aurelius`, `leibniz`, `kant`, `hegel`, `nietzsche`, `wittgenstein`, plus canonical 66-book KJV `bible.mind`), each repo containing:
  1. `README.md` (technical breakdown + unedited blind eval + 2-command `llama.cpp` / Ollama / Studio launch),
  2. `adapter.gguf` (`~31.5 MB` for persona minds; works anywhere `llama.cpp` or Ollama runs),
  3. `adapters.safetensors` (Apple Silicon MLX),
  4. `<mind_id>.mind` (complete portable SQLite cartridge with **both** `gguf` + `mlx` embedded + FTS5 + offline `256d int8` semantic index + verbatim witnesses).
- **Why open-sourcing the engine + historical minds strengthens paid Mastering:** Anyone skeptical can verify the technology in 60 seconds with Wi-Fi off—turning builders into your megaphone while authors, founders, and biographers hire you for the irreducibly human craft of pruning, mastering, and aligning *their own* living mind.

---

## 7. Open-Source vs. Paid Engineering Deliverables (And License Choice)

| Layer | 100% Open Source (Free for Any DIY Engineer) | Paid Mastering & Engineering Deliverables (`$2.5k–$15k`) |
|---|---|---|
| **Format & Engine** | `.mind` SQLite spec (`0x4D494E44`), pure-Blood zero-`.Net` ingestor (`pkg/neuralnet`), MLX Kiln v2 trainer, GGUF converter, Offline Semantic Indexer, Studio UI + Trace Inspector + Engine X-Ray, and Public Domain Founding Library cartridges. | — *(Remains open and auditable so clients never face vendor lock-in or black-box custody.)* |
| **Messy Real-World Data Engineering** | Standard Markdown / Apple Voice Memos `.m4a` parsers. | Custom extractors & cleanup for 10+ years of mixed real-world exports (Voice Memos, Google Docs, Substack, Notion, Word manuscripts, PDFs, broken ASR transcripts), deduplication, and third-party/consent screening. |
| **Editorial Mastering & LoRA Tuning** | Self-serve Trace Inspector & `train_personal.py`. | Separating a client's authentic Core from errands/echoes, tuning LoRA rank/schedule/SimPO anti-refusal steps, and running blind A/B evals + Witness Gate checks until voice fidelity genuinely passes. |
| **Turnkey Custody Handoff** | Local CLI launch scripts. | End-to-end offline Console + Studio installation on the client's own Mac (16–64 GB), print-ready **Mastering & Provenance Audit Sheet** (SHA-256), and key-separated encrypted staging with **Cryptographic Deletion Certificate**. |
| **Re-Mastering & Custom Integrations** | Manual re-baking when new models drop. | Quarterly/annual Re-Mastering (`v1 → v2 → v3`), upgrading the same `.mind` file from 4B → 14B/32B on newer hardware/models, and wiring local `.mind` access into custom client tools (Obsidian, CLI/editor hooks). |

- **MIT vs. Apache 2.0 (Plain-English License Choice):** Both are permissive open-source licenses that let anyone use/modify the code commercially while giving you the `"PROVIDED AS IS, WITHOUT WARRANTY"` legal shield. **MIT** is one short paragraph (copyright notice + no warranty); **Apache 2.0** gives the exact same freedom **plus** explicit **trademark protection** (§ 6 — forks can't imply endorsement or misuse the *Chronomancer* name), an explicit **patent grant + patent-retaliation shield**, and a **modification notice** requirement (§ 4(b)). **Apache 2.0** is the recommended root license for `neuralnet.blood` (matching `Qwen3-4B-Instruct-2507`).
