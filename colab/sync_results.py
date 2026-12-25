#!/usr/bin/env python3
"""
Sync lightweight Colab A100 experiment results back to Git (`results/`).

Copies ONLY lightweight human/agent-readable artifacts:
  - *.jsonl, *.json (e.g. runs_*.jsonl, lineage.json)
  - *.md            (e.g. eval_blind_comparison.md, samples.md)
  - *.png           (e.g. championship_small.png)

Strictly SKIPS heavy binaries (*.safetensors, *.pt, *.bin, *.sqlite) and any file > 5 MB
so checkpoints stay safely in Google Drive while every metric, plot, and blind eval
syncs automatically to GitHub for immediate analysis!
"""

from __future__ import annotations

import argparse
import datetime as dt
import shutil
import subprocess
from pathlib import Path


ALLOWED_EXTS = {".jsonl", ".json", ".md", ".png", ".txt"}
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB hard cap
REPO_ROOT = Path(__file__).resolve().parent.parent


def copy_lightweight_results(drive_dir: Path, dest_dir: Path) -> int:
    if not drive_dir.exists():
        raise FileNotFoundError(f"Drive results dir not found: {drive_dir}")
    copied = 0
    for src in sorted(drive_dir.rglob("*")):
        if not src.is_file():
            continue
        if src.suffix.lower() not in ALLOWED_EXTS:
            continue
        if src.stat().st_size > MAX_FILE_BYTES:
            print(f"  [skip >5MB] {src}")
            continue
        rel = src.relative_to(drive_dir)
        dst = dest_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1
    return copied


def run_git(args: list[str]) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=str(REPO_ROOT),
        check=True,
        text=True,
        capture_output=True,
    )
    return res.stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Push lightweight Colab results to GitHub `results/`")
    parser.add_argument("--drive-dir", type=Path, required=True)
    parser.add_argument("--tag", type=str, default="a100")
    parser.add_argument("--no-push", action="store_true")
    args = parser.parse_args()

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M")
    dest_dir = REPO_ROOT / "results" / f"{stamp}_{args.tag}"
    copied = copy_lightweight_results(args.drive_dir, dest_dir)
    if copied == 0:
        print("No lightweight result files (*.jsonl, *.json, *.md, *.png) found to sync.")
        return

    print(f"Copied {copied} lightweight result file(s) -> {dest_dir.relative_to(REPO_ROOT)}")
    run_git(["add", str(dest_dir.relative_to(REPO_ROOT))])
    status = run_git(["status", "--porcelain"])
    if not status:
        print("No changes to commit.")
        return

    msg = f"results({args.tag}): sync {copied} Colab A100 artifact(s) ({stamp} UTC)"
    run_git(["commit", "-m", msg])
    print(f"Committed: {msg}")
    if not args.no_push:
        run_git(["pull", "--rebase", "origin", "main"])
        run_git(["push", "origin", "main"])
        print("Pushed to origin/main! Tell Neon 'pull results' to inspect immediately.")


if __name__ == "__main__":
    main()
