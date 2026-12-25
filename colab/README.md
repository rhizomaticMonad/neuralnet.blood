# Google Colab Ultra (A100) Launch Guide

Everything you need to run BOTH **Track A (2026 Architecture Scaling)** and **Track B (First Vertical-Slice Mind: Pure From-Scratch Micro-Mind + Conversational LoRA Mind Cartridge + 3-Way Blind Eval)** on your Google Colab Ultra A100 — in under 2 minutes of setup.

Zero paid MLOps SaaS. Preemption-proof atomic `.safetensors` checkpoints + `lineage.json` saved straight to your Google Drive.

---

## Fastest Launch (Upload 1 Notebook!)

1. **Package or push your repo** (tiny ~250 KB — zero raw corpora needed because Colab rebuilds any mind deterministically in 5 seconds!):
   - **Option A (GitHub):** Push `neuralnet.blood` to a private/public GitHub repo and paste `REPO_URL` into Cell 2.
   - **Option B (Instant Zip, no GitHub needed):** Run this 1 command locally to create a tiny ~150 KB zip:
     ```bash
     git archive -o /tmp/neuralnet_blood_colab.zip HEAD
     ```
2. Open [colab.research.google.com](https://colab.research.google.com/) -> **File -> Upload notebook** -> pick **`colab/Launchpad_A100.ipynb`**.
3. **Runtime -> Change runtime type -> A100 GPU**.
4. Run **Cell 1 -> Cell 2**, then launch whichever track you want first:
   * **Cell 3A / 3B (Track A — Architecture Scaling):** Runs `colab/scale_a100.py` (`nano` 2-min check -> `small` ~2M-param 15-min scaling championship -> plots + `.safetensors` in Google Drive).
   * **Cell 4 / 5 (Track B — Vertical-Slice Mind):** Runs `colab/train_mind.py` on your chosen mind (`dubois`, `jung`, `marcus_aurelius`, `kant`, `hegel`, `zohar`, etc.):
     - Trains a **Pure From-Scratch ~12M-param Micro-Mind** using our `gdn2_infiloop_jepa` core!
     - Trains a **Conversational LoRA Mind Cartridge** (`r=64`, all-linear modules) on `Qwen/Qwen2.5-7B-Instruct` (ungated, no HF token required, 4-bit MLX friendly on a 16 GB MacBook!).
     - Automatically runs our **Gate B3 Blind 3-Way Evaluation** on `eval/golden_prompts.json` (Base+Prompt vs. Base+`memory.sqlite` RAG vs. Mind Cartridge+`memory.sqlite` RAG) and renders the comparison right inside Cell 5!

---

## Direct CLI Reference (Inside Colab or Any GPU Box)

```bash
# Track A: 2026 Architecture Scaling (2M params, 384-tok haystack, preemption-proof)
python3 colab/scale_a100.py \
    --scale small --seeds 101 202 303 --resume \
    --out-dir /content/drive/MyDrive/neuralnet_blood_runs/track_a

# Track B: First Vertical-Slice Mind (Pure Micro-Mind + LoRA Cartridge + Blind Eval)
python3 colab/train_mind.py \
    --mind dubois --mode both \
    --out-dir /content/drive/MyDrive/neuralnet_blood_runs/track_b

# Bonus: Run native Blood v0.0.21 directly on Colab Linux x86_64 CPU
bash colab/train_blood_on_colab.sh 600
```
