# Morning-Coffee Google Colab Ultra (A100) Launch Guide

This folder lets you take the exact 2026 architectures we built and verified in `neuralnet.blood` (`CausalGQA`, `GatedDeltaNet-2`, our decoupled `SurpriseGDN2`, `InfiLoop`, and `LLM-JEPA` + `Q4_0` quantization audit) and scale them from **12K params on CPU** to **2M–20M params at 512–2,048 context on your Google AI Ultra A100 GPU**.

Zero paid MLOps SaaS. Preemption-proof atomic `.safetensors` checkpoints directly to your Google Drive.

---

## Step 1: Open a Colab Notebook & Select A100

1. Go to [colab.research.google.com](https://colab.research.google.com/) -> **New Notebook**.
2. Top menu: **Runtime -> Change runtime type -> A100 GPU** (or L4 if saving compute units).
3. Mount Google Drive + upload/clone `neuralnet.blood` in Cell 1:

```python
from google.colab import drive
drive.mount("/content/drive")

# Install safetensors if not already preinstalled
!pip -q install safetensors matplotlib
```

Upload this folder (or `git clone` your repo) into `/content/neuralnet.blood`, then `%cd /content/neuralnet.blood`.

---

## Step 2: 2-Minute Sanity Check (`--scale nano`)

Confirm GPU + `bf16` + `.safetensors` + plots work end-to-end before spending compute units:

```bash
!python3 colab/scale_a100.py \
    --scale nano \
    --seeds 101 202 \
    --out-dir /content/drive/MyDrive/neuralnet_blood_runs
```

---

## Step 3: Real A100 Scaling Experiment (`--scale small` or `--scale medium`)

Run the full 6-way fair championship at **~2M params (up to 384-token boilerplate haystack)** (~10–15 min on A100):

```bash
!python3 colab/scale_a100.py \
    --scale small \
    --seeds 101 202 303 \
    --resume \
    --out-dir /content/drive/MyDrive/neuralnet_blood_runs
```

Or go straight to publication-grade **~15M params (1,536-token boilerplate haystack)** with **24-hour background execution** (Colab Ultra supports background execution; `--resume` automatically recovers from any preemption!):

```bash
!python3 colab/scale_a100.py \
    --scale medium \
    --seeds 101 202 303 \
    --resume \
    --save-every 200 \
    --out-dir /content/drive/MyDrive/neuralnet_blood_runs
```

### What You Get in Google Drive
- `runs_<scale>.jsonl`: Every individual seed's FP/BF16 accuracy, post-`Q4_0` 4-bit accuracy, compression ratio, learned per-head surprise thresholds `tau_h`, wall time, and learning curve.
- `championship_<scale>.png`: Clean horizontal bar chart (`mean ± std`) across all 3 tasks.
- `checkpoints/.../model.safetensors`: Standard Hugging Face weights ready to load directly into `neuralnet.blood` or export to your 16 GB MacBook!

---

## Bonus: Run Native `neuralnet.blood` Directly on Colab CPU!

Colab runtimes are Linux `x86_64`, so Blood `v0.0.21` runs natively with AVX2 SIMD:

```bash
!bash colab/train_blood_on_colab.sh 600
```
