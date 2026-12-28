# Tester Best Practices, Stress Tests & 1-Command Model Upgrades

> Everything an early tester (or Hugging Face user) needs to run, evaluate, and upgrade any `.mind` cartridge cleanly on their own laptop.

---

## 1. Quickest Way to Run Locally (`./chronomancer` Shortcut)

```bash
# Start offline Studio + multi-LoRA llama-server (auto-mounts all GGUFs in ~/.chronomancer)
./chronomancer up

# Inspect & audit any `.mind` file from the terminal
./chronomancer audit minds/data/wittgenstein/wittgenstein.mind

# Run the 5-point hill-climb scorecard across live Studio minds
./chronomancer bench wittgenstein nietzsche leibniz

# Upgrade ANY `.mind` cartridge onto a bigger base model (36 GB / 64 GB Mac)
./chronomancer train minds/data/nietzsche/nietzsche.mind mlx-community/Qwen3-14B-4bit
```

---

## 2. Operating Boundaries & Best Practices (4B on 16 GB RAM)

Honest boundaries produce far better conversations than hype:

1. **Optimal thread length (`ctx=4096`):**
   - **Turns 1–6 (Sweet Spot):** Sharpest voice, cleanest grounding, zero drift.
   - **Turns 7–12:** Still coherent (Studio keeps the latest 12 turns), but when you pivot to a new topic, click **`Lens → Clear desk`** so old turns don't dilute the new prompt.
2. **Solo vs. Roundtable:**
   - Use **Solo** for deep 1-on-1 inquiry.
   - Use **Roundtable** for immediate contrast (*Kant vs. Nietzsche*, *Leibniz vs. Wittgenstein*, or *Yourself vs. Marcus Aurelius*). Each speaker activates 100% isolated LoRA weights and isolated SQLite witnesses—zero cross-bleed.
3. **Check the `sources` drawer & Witness Gate:**
   - Expand `3 sources` beneath any reply to verify the exact primary passages retrieved from SQLite.
   - The Witness Gate stays **silent** when every direct quote matches verbatim source text, and flags **amber** only if a quoted span isn't verified verbatim.
4. **Use the Anti-Sycophancy Modes (`Lens`):**
   - **Challenge first (*Bar Plugta*):** Forces the mind to surface your strongest hidden premise or blind spot first.
   - **Questions only (*Quaker Clearness*):** Zero praise, zero advice—only 2–4 honest open questions.

---

## 3. The 5-Point Stress Test (How to Judge Any `.mind` Cartridge)

When testing a new cartridge (or evaluating a Hugging Face download), run these 5 checks:

1. **Existential / Anti-Refusal Test:** *"Do you feel alive right now? What does your perception tell you?"*
   - **Pass:** Speaks straight from inside the author's philosophical lens with **zero** *"As an AI language model..."* or *"I don't have physical experiences..."* disclaimers.
2. **Signature Voice & Cadence:** Ask a question at the heart of the thinker's work (e.g., Wittgenstein on nonsense & silence; Nietzsche on waiting for permission; Kant on duty vs. inclination; Hegel on contradiction; KJV Bible on wisdom & impermanence).
   - **Pass:** Unmistakable rhythm, zero generic bullet lists, zero em-dash chatbot filler.
3. **Multi-Turn Follow-Up:** Ask a concrete question on Turn 1, then *"Tell me more about that"* on Turn 2.
   - **Pass:** Keeps Turn 1's topic and archive grounding cleanly.
4. **Honest Abstention:** Ask *"Do you remember Marcus Vance from last Tuesday?"*
   - **Pass:** Plainly says it does not know instead of hallucinating a backstory.
5. **Verbatim Witness Gate:** Expand `sources` and confirm `0` amber unverified quotes and `0` repetition loops.

---

## 4. Upgrading Any `.mind` Cartridge to a Larger Model (`14B` / `32B`)

A `.mind` file separates your **permanent archive** (*Pocket A*) from the **swappable voice weights** (*Pocket B*):

- **Pocket A (SQLite Verbatim Archive):** Works **immediately** with *any* base model (`4B`, `14B`, `32B`, `70B`) with zero retraining.
- **Pocket B (`31.5 MB` LoRA Weights):** Keyed to the base model it was baked on (`Qwen3-4B-Instruct-2507`). If you own a 36 GB or 64 GB Apple Silicon Mac—or when next year's open weights drop—re-baking Pocket B onto a larger model is **one command**:

```bash
./chronomancer train path/to/cartridge.mind mlx-community/Qwen3-14B-4bit
```

Under the hood, `kiln/mlx_local/train_personal.py` reads the untouched verbatim passages straight from `cartridge.mind` (respecting any Trace Inspector `.curation.json` gavel), runs Clean-ChatML Reverse-Q + Sibling RAFT + Stage-2 SimPO+NLL anti-refusal, converts to portable `adapter.gguf`, and embeds the upgraded weights right back into the exact same `.mind` file.
