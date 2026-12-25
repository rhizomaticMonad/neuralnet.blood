# Google Colab Ultra (A100) Auto-Sync Launch Guide

Zero copy-paste, zero zip uploads, zero paid MLOps SaaS. Code flows from your local workstation → GitHub → Colab (`Cell 2`), and lightweight A100 results (`runs_*.jsonl`, `lineage.json`, `samples.md`, `eval_blind_comparison.md`, PNG plots) flow straight back from Colab → GitHub (`Cell 6`), while heavy `.safetensors` checkpoints stay safely in your Google Drive.

---

## One-Time 30-Second Setup

1. Open the notebook directly from your private GitHub repo in Colab:
   - **`https://colab.research.google.com/github/rhizomaticMonad/neuralnet.blood/blob/main/colab/Launchpad_A100.ipynb`**
   - *(On Colab's GitHub tab, check **"Include private repos"** once if prompted, or File -> Upload `colab/Launchpad_A100.ipynb`.)*
2. Top menu: **Runtime -> Change runtime type -> A100 GPU**.
3. Left sidebar **🔑 Secrets**: create a secret named **`GITHUB_TOKEN`** with a GitHub Personal Access Token (classic `repo` scope or fine-grained Contents read/write on `rhizomaticMonad/neuralnet.blood`) and toggle **Notebook access ON**.

---

## Everyday Zero-Copy-Paste Loop

1. Run **Cell 1** (mounts Drive + installs lightweight deps) and **Cell 2** (clones/pulls latest `main`).
2. Run **Track A** (**Cell 3A** 2-min sanity check → **Cell 3B** ~15-min A100 scaling championship) and/or **Track B** (**Cell 4** trains Pure From-Scratch Micro-Mind + Conversational LoRA Mind Cartridge + 3-Way Blind Eval → **Cell 5** previews it).
3. Run **Cell 6** (`colab/sync_results.py`) — commits and pushes ONLY lightweight results (`*.jsonl`, `*.json`, `*.md`, `*.png`) into `results/` on `main`.
4. Back in chat, just say **"pull results"** — we pull `origin/main`, inspect every metric, blind evaluation response, and PNG chart directly off disk, update `RESEARCH_LOG.md`, and push the next experiment back to you!
