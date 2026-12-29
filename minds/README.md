# Foundational Mind-Data Pipeline (`minds/`)

Zero-dependency, reproducible primary-source pipeline powering **47 curated public-domain minds & canonical texts** in [`catalog.json`](catalog.json) **plus** local private voice-note & Markdown corpora.

See **[LIBRARY.md](LIBRARY.md)** for the annotated compendium of minds, traditions, primary works, and audited word/passage metrics.

---

## Quick Start (Pure Python 3 Stdlib — Zero `pip install`)

```bash
# 1. Browse all 47 mind & text recipes in catalog.json
python3 minds/build_mind_corpus.py --list

# 2. Build specific minds (or --all)
python3 minds/build_mind_corpus.py --mind marcus_aurelius leibniz kant hegel nietzsche wittgenstein bible taoism

# 3. Run the 7-Point Automated Data Hygiene Auditor across all built minds
python3 minds/build_mind_corpus.py --audit-all

# 4. Spot-check a mind's cleaned primary voice (start, middle, end)
python3 minds/build_mind_corpus.py --sample leibniz 5

# 5. Search verbatim passages instantly via SQLite FTS5
python3 minds/build_mind_corpus.py --query leibniz "monad mirror universe"
python3 minds/build_mind_corpus.py --query marcus_aurelius "mind retreat power"

# 6. Build a 100% PRIVATE Personal Mind locally (or use pure Blood: `blood run --release -- mind personal ...`)
python3 minds/build_mind_corpus.py --personal my_mind --input-dir ~/my_notes
```

---

## What Gets Built Inside `minds/data/<mind_id>/`

| File | Purpose |
|---|---|
| `<mind_id>.mind` | Portable single-file SQLite cartridge (`0x4D494E44`) holding verbatim **Memory** (FTS5 + dates + verses + `256d int8` offline semantic index) and embedded **Voice** adapters (`gguf` + `mlx`) |
| `corpus.txt` | Full cleaned primary text (Gutenberg legalese, editor intros, footnotes, and indexes stripped; poetry line breaks preserved) |
| `train.txt` / `val.txt` | Section-aware `95% / 5%` split with zero train/val leakage |
| `cpt.jsonl` | Overlapping primary chunks for continued pretraining or micro-mind experiments |
| `passages.jsonl` | Verbatim paragraph/kernel records with work title, section, genre, SHA-256, source URL, and license |
| `manifest.json` | Cryptographic hygiene receipt (raw vs. clean bytes, word counts, `corpus_sha256`, licenses) |
