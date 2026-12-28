This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `blood test` after edits (both auto-sync disk).

## Training Watch & Private Vault Protocol
- **Watching Colab runs:** Colab A100 runs (`colab/Launchpad_A100.ipynb`) sync lightweight artifacts (`lineage.json`, `eval_blind_comparison.md`, `council_eval_report.md`, `status.json`) back to GitHub (`origin/main` or `origin/colab-sync/*`) via `colab/sync_results.py`. When a Colab run is active, schedule a recurring cron (`*/5 * * * *`) that runs `git fetch origin` and checks `git log HEAD..origin/main --oneline` + `git branch -r | grep colab-sync`; once new results arrive, pull, inspect metrics/blind evals, report cleanly, and cancel the schedule.
- **Data Diode (Private Vault):** Personal voice notes, Obsidian exports, and `<id>.private.mind` cartridges live strictly outside this Git repo under `~/.chronomancer/private_vault/` and train locally via `kiln/mlx_local/train_personal.py` (never on cloud GPUs or cloud HTTP LLMs).
- **Three-Tier Personal Mind Progression (`me.mind`):**
  1. `me_raw` — unfiltered solo voice memos + daily notes (authentic cadence & associative leaps; chores/lectures filtered out).
  2. `me_clean` — lightly proofread edition (ASR homophones/typos fixed while keeping verbatim phrasing & audio timecodes).
  3. `me_core` — pruned high-signal Core passages (audited in pure Blood + Studio Trace Inspector) while raw/clean remain searchable in SQLite (`Hippocampus` vs. `Neocortex`).
