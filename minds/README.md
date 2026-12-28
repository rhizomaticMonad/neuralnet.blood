# Foundational Mind-Data Pipeline (`minds/`)

One clean, zero-dependency, 100% public-domain data pipeline powering **35 curated minds & sacred texts** (~7.5M clean words / ~9.9M BPE tokens across 91,991 verbatim indexed passages) **plus** your own private voice-note & journal corpora.

See **[LIBRARY.md](LIBRARY.md)** for the complete annotated compendium of all 35 minds — why each was chosen, what they contributed to human thought, how they converse, and their audited metrics.

---

## Quick Start (Pure Python 3 Stdlib — Zero `pip install`)

```bash
# 1. Browse all 35 minds & sacred texts in catalog.json
python3 minds/build_mind_corpus.py --list

# 2. Build specific minds (or ALL 35 at once in ~60 seconds!)
python3 minds/build_mind_corpus.py --mind marcus_aurelius jung dubois bible zohar
python3 minds/build_mind_corpus.py --all

# 3. Run the 7-Point Automated Data Hygiene Auditor across all built minds
python3 minds/build_mind_corpus.py --audit-all

# 4. Spot-check a mind's actual cleaned voice (5 passages from start, middle, end)
python3 minds/build_mind_corpus.py --sample dubois 5

# 5. Search verbatim passages instantly with SQLite FTS5 (zero fake quotes!)
python3 minds/build_mind_corpus.py --query zohar "light creation vessel"
python3 minds/build_mind_corpus.py --query dubois "double consciousness veil"
python3 minds/build_mind_corpus.py --query marcus_aurelius "mind retreat power"

# 6. Build a 100% PRIVATE Personal Mind from your own notes / transcribed voice memos
python3 minds/build_mind_corpus.py --personal my_mind --input-dir ~/my_voice_notes

# 7. Train a pure from-scratch Blood micro-mind directly on any cleaned corpus!
blood run --release -- train minds/data/marcus_aurelius/train.txt 200 marcus_micro.safetensors
```

---

## What Gets Built Inside `minds/data/<mind_id>/`

| File | Purpose |
|---|---|
| `corpus.txt` | Full cleaned text (Gutenberg legalese, translator/editor intros, footnotes, & indexes stripped; prose unwrapped; poetry line breaks preserved) |
| `train.txt` / `val.txt` | Section-aware 95% / 5% split with zero train/val leakage |
| `cpt.jsonl` | ~500-word overlapping Continued-Pretraining chunks ready for LoRA Mind Cartridge training |
| `passages.jsonl` | Verbatim paragraph-level records with book title, section, SHA-256, source URL, and license |
| `memory.sqlite` | Instant local SQLite FTS5 (BM25-ranked) search index for grounded citations (also embedded inside `<id>.mind`) |
| `manifest.json` | Full hygiene audit (raw vs. clean bytes, word/vocab counts, approx BPE tokens, licenses) |
