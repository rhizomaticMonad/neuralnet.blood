#!/usr/bin/env python3
"""
Sync lightweight Colab A100 experiment results back to Git (`results/`).

Hardened with:
  1. Qubes-style Privacy Data Diode (`assert_public_export_allowed`): unconditionally
     blocks any `PRIVATE` personal voice-note file or vault from ever entering Git!
  2. Zero Unbounded Git Bloat: syncs into a canonical `results/latest_<tag>/` tree
     (content-hash-checked so unchanged files are not rewritten or duplicated 50x!).
  3. Safe Conflict Recovery: if `git pull --rebase` conflicts, aborts rebase cleanly
     and pushes to a recovery branch `colab-sync/<tag>-<stamp>` instead of stranding Colab.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ALLOWED_EXTS = {".jsonl", ".json", ".md", ".png", ".txt"}
ALLOWED_PUBLIC_DOC_NAMES = {
    "eval_blind_comparison.md",
    "council_eval_report.md",
    "samples.md",
    "readme.md",
    "summary.md",
}
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB hard cap
REPO_ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(REPO_ROOT / "minds"))
from cartridge import PrivacyDiodeError, assert_public_export_allowed  # noqa: E402


def file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_lightweight_results(drive_dir: Path, dest_dir: Path) -> tuple[int, int, int]:
    if not drive_dir.exists():
        raise FileNotFoundError(f"Drive results dir not found: {drive_dir}")
    copied = 0
    unchanged = 0
    blocked_private = 0
    for src in sorted(drive_dir.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(drive_dir)
        # Never sync Hugging Face model cache or old track_b archive bloat
        if rel.parts and rel.parts[0] == "hf_cache":
            continue
        if src.suffix.lower() not in ALLOWED_EXTS:
            continue
        # Hardened Data Diode (parity with Blood `sync_results_blood`): only export known public
        # report filenames for `.md`/`.txt` so arbitrary personal notes can never enter Git!
        if src.suffix.lower() in {".md", ".txt"} and src.name.lower() not in ALLOWED_PUBLIC_DOC_NAMES:
            blocked_private += 1
            continue
        if src.stat().st_size > MAX_FILE_BYTES:
            print(f"  [skip >5MB] {src}")
            continue
        # Privacy Data Diode gate: never export private personal voice-note artifacts!
        try:
            assert_public_export_allowed(src, context="colab/sync_results.py")
        except PrivacyDiodeError as exc:
            print(f"  {exc}")
            blocked_private += 1
            continue

        dst = dest_dir / rel
        if dst.exists() and file_sha256(src) == file_sha256(dst):
            unchanged += 1
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1
    return copied, unchanged, blocked_private


def run_git(args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(REPO_ROOT),
        check=check,
        text=True,
        capture_output=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Push lightweight Colab results to GitHub `results/`")
    parser.add_argument("--drive-dir", type=Path, required=True)
    parser.add_argument("--tag", type=str, default="a100")
    parser.add_argument("--snapshot", action="store_true", help="Create a timestamped snapshot folder instead of updating results/latest_<tag>/")
    parser.add_argument("--no-push", action="store_true")
    args = parser.parse_args()

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M")
    dest_dir = REPO_ROOT / "results" / (f"{stamp}_{args.tag}" if args.snapshot else f"latest_{args.tag}")
    copied, unchanged, blocked = copy_lightweight_results(args.drive_dir, dest_dir)
    print(
        f"Sync scan ({dest_dir.relative_to(REPO_ROOT)}): "
        f"updated={copied}, unchanged_skipped={unchanged}, private_blocked={blocked}"
    )
    if copied == 0:
        print("No new or modified lightweight result files to commit.")
        return

    run_git(["add", str(dest_dir.relative_to(REPO_ROOT))])
    status = run_git(["status", "--porcelain"]).stdout.strip()
    if not status:
        print("No git diff to commit.")
        return

    msg = f"results({args.tag}): sync {copied} updated Colab A100 artifact(s) ({stamp} UTC)"
    run_git(["commit", "-m", msg])
    print(f"Committed: {msg}")

    if not args.no_push:
        reb = run_git(["pull", "--rebase", "origin", "main"], check=False)
        if reb.returncode != 0:
            print(f"[warn] Rebase conflict on main; aborting rebase cleanly and pushing fallback branch...")
            run_git(["rebase", "--abort"], check=False)
            fb_branch = f"colab-sync/{args.tag}-{stamp}"
            run_git(["checkout", "-B", fb_branch])
            run_git(["push", "-u", "origin", fb_branch])
            print(f"Pushed safely to fallback branch `{fb_branch}`!")
        else:
            run_git(["push", "origin", "main"])
            print("Pushed to origin/main cleanly!")


if __name__ == "__main__":
    main()
