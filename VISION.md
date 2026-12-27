# Vision & Philosophy — The Living Library (`neuralnet.blood` + `aimodel.blood`)

> **An offline-first, anti-sycophantic collaboration of minds—where you remain the author of your own thoughts.**

Most AI systems scrape all of humanity without consent and average everyone into a single polite, risk-averse, cloud-tethered corporate assistant. They flatter your half-formed thoughts, forget who you were six months ago, and vanish the moment your hotspot drops.

We are building the exact opposite.

---

## 1. Core Philosophy: Authored Alignment

Today's AI alignment debate tries to solve an impossible problem: *how do we align one monolithic god-model to eight billion different people?* The result is sycophancy, boilerplate, and hollow neutrality—a model trying to be *nobody in particular* so it offends *nobody at all*.

Our paradigm flips the question completely: **Authored Alignment (Provenance-First Alignment).**

* There is no opaque "average mind" deciding how you should think.
* Every voice at the table is **named, signed, voluntary, and inspectable**:
  * *Here is Marcus Aurelius, speaking from his private journals.*
  * *Here is Frances Ellen Watkins Harper, speaking from her own poems and essays.*
  * *Here is Leibniz, speaking from the Monadology and Theodicy.*
  * *Here is your past self, speaking from the pruned thoughts you chose to keep.*
  * *Here is a friend or collaborator, speaking from the published thoughts they deliberately chose to share.*
* Instead of outsourcing your judgment to a cloud committee, **you choose who sits at your table**—and you can sit **1-on-1 with one pinned mind**, or open a **Council** where contrasting minds challenge each other and push back on your blind spots.

### Honest Guardrails We Respect
1. **Stripping Base-Model Gravity:** Because LoRA `.mind` cartridges sit on top of a shared 4B–8B base model, corporate assistant habits try to leak back in. Stage-1 Continued Pretraining + Stage-2 Grounded Socratic SFT + Gate B3's `0% corporate-slop` test exist specifically to peel that corporate mask off.
2. **Consent & Trust Domains:** Public-domain thinkers and intentionally published personal works live in `TrustDomain.Public`. Private voice notes and journals live in `TrustDomain.Private` behind a **compiler-enforced Data Diode** (`neuralnet.blood` omits `.Net` from its `package.blood` capabilities—private thoughts physically cannot leak over the network).
3. **Anti-Echo-Chamber Friction:** Talking *only* to yourself becomes an echo chamber. Keeping contrasting voices at the table—poets, metaphysicians, scientists, satirists, strategists, and living friends—guarantees real intellectual friction.
4. **Zero Forged Quotes (Witness vs. Scholion):** The LoRA weights carry a thinker's *voice, rhythm, and lens*; the embedded SQLite FTS5 `memory.sqlite` + Blood Witness Gate guarantee that any direct quote is 100% real and traceable to an exact book, section, and SHA-256 hash.

---

## 2. The Human Loop: 5 Places to Stand On

Across `aimodel.blood` (your quiet daily companion) and `neuralnet.blood` (the Blood engine, `.mind` cartridge spine, and training foundry), everything serves **one natural human loop**:

| Stage | Place | What You Do | What the System Does |
|---|---|---|---|
| **1. Walk** | **Capture** | Speak freely on walks or offline—life, metaphysics, craft, half-formed intuitions. | Preserves raw voice memos with exact wall-clock capture metadata. |
| **2. Sit** | **Metabolize** | Listen back, write what actually matters, prune spur-of-the-moment filler. | Extracts each pruned thought as a timestamped **Kernel** (`aimodel.blood`) and records `v1 → v2 → v3` diffs as your thinking evolves. |
| **3. Mirror** | **Collaborate** | Bring a raw or refined thought to the table—**100% offline, no hotspot required**. | Checks past-self resonance (*"have I touched this before?"*), pins **1 mind** or mixes a **Council** locally on Apple Silicon, and grounds every citation verbatim. |
| **4. Pivot** | **Artifacts & Gifts** | Turn a cluster of thoughts into something durable for the world or someone you love. | Packages pruned Kernels + verified passages into a **Gift** (`aimodel gift`), a build prompt, an essay, or a shareable `.mind` cartridge. |
| **5. Compound** | **Your Own Model** | Automatic byproduct of months of living and pruning clean thoughts—no grinding datasets. | Exports only approved Kernels (`aimodel export`) → `neuralnet.blood mind personal` → local Apple Silicon MLX LoRA that never leaves your machine. |

*You do not need to write a 500-page book to build a Personal Mind.* At **1K–5K words** of pruned Kernels, past-self resonance and RAG-grounded reflection already feel uncannily alive. At **15K–30K words** (the size of Emily Dickinson or Kahlil Gibran—roughly 150 walks over a few months), Active Reading + Socratic SFT trains a real Personal Mind LoRA capturing your cadence and recurring questions.

---

## 3. Three Levels of Real-World Offline Usability

We stay brutally clear about the difference between *quote search* and *genuine collaboration of minds*:

* **Level 1 — Verbatim Citation & Past-Self Resonance (Live Today, $0 Offline):**
  Pure-Blood `bsqlite` search across your evolving Kernels (`aimodel kernels resonate|evolve`) and all audited thinkers (`aimodel minds ask`). Zero hallucination, instant, 100% offline—useful as a grounded mirror, not yet a live dialogue.
* **Level 2 — Offline Collaboration of Minds (The Real Magic):**
  One shared 4-bit base model (~4.3 GB) + hot-swappable ~30–118 MB `.mind` LoRA cartridges running **100% locally via `mlx-lm` on a 16 GB MacBook** (~5 GB RAM total, zero internet required), wired behind `aimodel.blood`'s `service Llm` (`Llm.Local`).
  * **Pinned Solo Mode (`100%` one mind):** Deep 1-on-1 conversation with one thinker at a time.
  * **Arrow Council Mode:** Zero-RAM Blood routing (`~26 ms`) + sharp additive LoRA composition blending 2–3 contrasting thinkers on the fly.
* **Level 3 — Personal Mind Mirror + Social Living Library:**
  Your private Personal Mind `.mind` cartridge running locally alongside historical minds—and eventually alongside **voluntary, signed `.mind` cartridges shared by friends, family, and collaborators**.

### What "Usable" Means (Our Bar)
1. **100% offline** on a laptop at conversational speed.
2. **Zero sycophancy** and zero corporate chatbot templates.
3. **Zero fiction-character bleed** and **zero fabricated quotes** (verified by the Witness Gate).
4. **Genuine creative friction**—it reframes, challenges, or deepens a voice note in a way a generic cloud chatbot never would.

---

## 4. Curation Philosophy: The 2-Shelf Library & Golden Data Rule

A curated, high-contrast room of ~20 distinct minds beats a bloated pile of 50 overlapping authors.

### The Golden Data Rule (Learned From Run #1)
**Journals, letters, notebooks, essays, aphorisms, and poetry beat fiction novels 10-to-1.** Novels are full of third-person characters (*"Dr. Gresham"*, *"Marie"*) that bleed into replies unless filtered out. Direct first-person works—private journals (*Meditations*), letters (*Van Gogh*, *Keats*), notebooks (*Leonardo da Vinci*), essays (*Montaigne*, *Du Bois*, *Santayana*), aphorisms (*Dhammapada*, *Nietzsche*, *Wilde*), and poems (*Blake*, *Dickinson*, *Whitman*, *Dunbar*)—are pure mind-to-mind transmission.

### Two Deliberate Shelves
1. **The Active Inner Table (Balanced Across 8 Archetypes):** The lean, zero-redundancy roster we prioritize for `.mind` LoRA cartridge training and daily offline collaboration:
   * **Metaphysics & First Principles:** Leibniz (*Monadology* / *Theodicy*), Spinoza, Zohar
   * **Contemplative & Sacred Wisdom:** Bhagavad Gita, The Dhammapada, Laozi & Zhuangzi (Taoism)
   * **Poets & Aesthetics:** William Blake, John Keats (*Letters* & Poems), Emily Dickinson, Walt Whitman, Paul Laurence Dunbar, George Santayana (*The Sense of Beauty*)
   * **Makers, Artists & Scientists:** Leonardo da Vinci (*Notebooks*), Vincent van Gogh (*Letters*), Henri Poincaré, Charles Darwin
   * **Depth Psychology & Interiority:** C. G. Jung, William James, Virginia Woolf (*The Common Reader* essays)
   * **Daily Practice & Self-Study:** Marcus Aurelius, Michel de Montaigne, Ralph Waldo Emerson
   * **Moral Fire & Civic Courage:** W. E. B. Du Bois, Frederick Douglass, Frances E. W. Harper, Ida B. Wells
   * **Satirists, Tricksters & Strategists:** Oscar Wilde (*Intentions* / *De Profundis*), Plato (Socratic cross-examination), Sun Tzu, Machiavelli
2. **The Extended Archive:** Every other audited public-domain mind (`bible`, `seneca`, `epictetus`, `kant`, `hegel`, `schopenhauer`, `nietzsche`, `dostoevsky`, `thoreau`, `tagore`, `gibran`, `washington`, `chesnutt`, `james_weldon_johnson`, `sojourner_truth`, `wheatley`) remains cleanly indexed in `minds/catalog.json` & `memory.sqlite` for instant `$0` offline citation search and optional future training.

---

## 5. The Long Arc: A Peer-to-Peer Living Library

This does not require the whole world to "get it" on day one. It grows in concentric human circles:

1. **Today (`aimodel gift`):** Send someone you care about a clean Markdown Gift—your refined thoughts + a verified passage + an invitation (*"Your Walk / Your Notes Back"*). Zero technical friction.
2. **Next (Shared `.mind` Cartridges):** When a friend or collaborator builds their own practice, they export *only* the thoughts they intentionally choose to publish into a single portable `.mind` file. Drop it into your local folder and sit with their perspective offline—or blend `you.mind` + `friend.mind` + `blake.mind` in the Arrow Council to see where ideas spark.
3. **The End State:** A federated, voluntary, open-source Living Library of human minds—historical and living—owned by the people who wrote the words, running calmly offline on the hardware they already own.

---

## 6. The 3-Step Game Plan From Here

1. **Curate & Audit the Inner Table:** Finalize our new high-contrast voices (Leibniz, Bhagavad Gita, Dhammapada, Santayana, Blake, Keats, Da Vinci, Van Gogh, Wilde, Sun Tzu, Machiavelli) with `0` boilerplate leaks via the 7-Point Auditor.
2. **Colab A100 Run #2 (Clean Re-Train + Poets):** Train our upgraded, fiction-bleed-free, sharp-routing `.mind` cartridges on our starter council (`marcus_aurelius`, `jung`, `dubois`, `harper`) plus flagship poets & metaphysicians (`dickinson`, `whitman`, `blake`, `leibniz`) and verify Gate B3 blind quality (both **Pinned Solo** and **Arrow Council**).
3. **Cut the Cord (`Llm.Local` Offline MacBook Unlock):** Convert the trained LoRAs using pure Blood (`neuralnet.blood mind convert-mlx`), serve them locally on Apple Silicon via `mlx-lm`, and connect `aimodel.blood` (`Llm.Local`) so your offline dictation sessions talk straight to the minds you built—and, over time, to your own Personal Mind.
