#!/usr/bin/env python3
"""
100% Local Private Audio & Obsidian Vault Ingestor (`kiln/ingest_vault.py`)
===========================================================================

Zero-cloud ingestion for Client #0 (2,741 voice notes + Obsidian vault) and
Wedge A/B client archives:
  1. Batch transcribes `.m4a`/`.wav`/`.mp3`/`.flac`/`.ogg` locally via `whisper-cli`
     (`whisper.cpp`, ~1.1-1.5 GB RAM, Mac/Win/Linux) or `mlx_whisper` fallback.
  2. Preserves exact original recording mtime timestamps + non-destructive timecodes
     `(raw_audio_sha256, start_ms, end_ms)` in `ingest_manifest.jsonl`.
  3. Cleans Obsidian Markdown vaults (skips `.obsidian/`, `.trash/`, `.git/`, YAML
     frontmatter, fenced code blocks, templates) and lightly strips verbal disfluency
     stutters ("um", "uh") without rewriting the speaker's actual voice.
  4. Emits dated clean Markdown files ready for `aimodel kernels sync` and
     `neuralnet mind personal <id> <out_dir> <cartridge_dir>`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

AUDIO_EXTS = {".m4a", ".wav", ".mp3", ".flac", ".ogg", ".opus", ".aac"}
SKIP_DIRS = {".obsidian", ".trash", ".git", "node_modules", "templates", "_templates"}

YAML_FM_RE = re.compile(r"\A---\s*\n.*?\n---\s*\n", re.S)
CODE_FENCE_RE = re.compile(r"```.*?```", re.S)
DISFLUENCY_RE = re.compile(r"(?<!\w)(?:uh+|um+|er+|ah+)(?:,\s*|\s+)(?!\w)", re.I)
MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
MULTI_BLANK_RE = re.compile(r"\n{3,}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_text_lightly(raw: str, strip_disfluencies: bool = True) -> str:
    """Strip Obsidian structural noise and light filler tics while preserving exact voice."""
    txt = YAML_FM_RE.sub("", raw)
    txt = CODE_FENCE_RE.sub("\n", txt)
    # Remove Obsidian embed/wikilink syntax noise while keeping readable text
    txt = re.sub(r"!\[\[[^\]]+\]\]", "", txt)
    txt = re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", r"\2", txt)
    txt = re.sub(r"\[\[([^\]]+)\]\]", r"\1", txt)
    if strip_disfluencies:
        txt = DISFLUENCY_RE.sub("", txt)
    txt = MULTI_SPACE_RE.sub(" ", txt)
    txt = MULTI_BLANK_RE.sub("\n\n", txt)
    return txt.strip()


def find_whisper_backend(whisper_model: Optional[Path]) -> Tuple[str, Optional[str]]:
    """Prefer zero-Python `whisper-cli` (`whisper.cpp`), fallback to `mlx_whisper`."""
    for bin_name in ("whisper-cli", "whisper-cpp", "main"):
        exe = shutil.which(bin_name)
        if exe and whisper_model and whisper_model.exists():
            return "whisper.cpp", exe
    if shutil.which("mlx_whisper"):
        return "mlx_whisper", shutil.which("mlx_whisper")
    return "none", None


def transcribe_audio_file(
    audio_path: Path,
    backend: str,
    exe: str,
    whisper_model: Optional[Path],
) -> Tuple[str, List[Dict[str, Any]]]:
    """Transcribe one audio file locally and return (full_text, segments[{start_ms, end_ms, text}])."""
    with tempfile.TemporaryDirectory(prefix="chrono_whisp_") as tmp:
        tmp_dir = Path(tmp)
        wav_path = audio_path
        if audio_path.suffix.lower() != ".wav" and backend == "whisper.cpp":
            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                raise RuntimeError("`ffmpeg` is required to decode non-WAV audio for whisper.cpp")
            wav_path = tmp_dir / "input.wav"
            subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-i", str(audio_path), "-ar", "16000", "-ac", "1", str(wav_path)],
                check=True,
            )

        if backend == "whisper.cpp":
            out_prefix = tmp_dir / "out"
            subprocess.run(
                [exe, "-m", str(whisper_model), "-f", str(wav_path), "-oj", "-of", str(out_prefix)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            data = json.loads((tmp_dir / "out.json").read_text(encoding="utf-8"))
            segs = []
            pieces = []
            for item in data.get("transcription", []):
                offs = item.get("offsets", {})
                t = str(item.get("text", "")).strip()
                if not t:
                    continue
                segs.append({"start_ms": int(offs.get("from", 0)), "end_ms": int(offs.get("to", 0)), "text": t})
                pieces.append(t)
            return " ".join(pieces), segs

        if backend == "mlx_whisper":
            subprocess.run(
                [exe, str(audio_path), "--output-format", "json", "--output-dir", str(tmp_dir)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            js_files = list(tmp_dir.glob("*.json"))
            if not js_files:
                return "", []
            data = json.loads(js_files[0].read_text(encoding="utf-8"))
            segs = []
            for s in data.get("segments", []):
                t = str(s.get("text", "")).strip()
                if t:
                    segs.append(
                        {
                            "start_ms": int(float(s.get("start", 0.0)) * 1000),
                            "end_ms": int(float(s.get("end", 0.0)) * 1000),
                            "text": t,
                        }
                    )
            return str(data.get("text", "")).strip(), segs

    raise RuntimeError("No local Whisper backend available (install `whisper-cli` + ggml model, or `mlx-whisper`).")


def ingest_obsidian_vault(vault_dir: Path, out_dir: Path, strip_disfluencies: bool) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    md_out = out_dir / "notes"
    md_out.mkdir(parents=True, exist_ok=True)

    for src in sorted(vault_dir.rglob("*.md")):
        if any(part.lower() in SKIP_DIRS or part.startswith(".") for part in src.relative_to(vault_dir).parts[:-1]):
            continue
        raw = src.read_text(encoding="utf-8", errors="ignore")
        cleaned = clean_text_lightly(raw, strip_disfluencies=strip_disfluencies)
        if len(cleaned.split()) < 8:
            continue
        mtime = dt.datetime.fromtimestamp(src.stat().st_mtime, tz=dt.timezone.utc)
        date_prefix = mtime.strftime("%Y-%m-%d")
        rel_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", src.stem).strip("_")[:64] or "note"
        dst_name = f"{date_prefix}_{rel_slug}.md" if not rel_slug.startswith("20") else f"{rel_slug}.md"
        dst = md_out / dst_name
        if dst.exists() and dst.read_text(encoding="utf-8") != cleaned:
            dst = md_out / f"{date_prefix}_{rel_slug}_{sha256_file(src)[:6]}.md"
        dst.write_text(cleaned + "\n", encoding="utf-8")
        os.utime(dst, (src.stat().st_atime, src.stat().st_mtime))
        records.append(
            {
                "kind": "obsidian_md",
                "source_path": str(src),
                "source_sha256": sha256_file(src),
                "captured_utc": mtime.isoformat(),
                "output_md": str(dst.relative_to(out_dir)),
                "words": len(cleaned.split()),
            }
        )
    return records


def ingest_audio_folder(
    audio_dir: Path,
    out_dir: Path,
    whisper_model: Optional[Path],
    strip_disfluencies: bool,
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    audio_files = [
        p for p in sorted(audio_dir.rglob("*"))
        if p.is_file() and p.suffix.lower() in AUDIO_EXTS and not p.name.startswith(".")
    ]
    if not audio_files:
        return []
    backend, exe = find_whisper_backend(whisper_model)
    if backend == "none" and not dry_run:
        raise RuntimeError(
            "Found audio files, but neither `whisper-cli` (with --whisper-model ggml-*.bin) nor `mlx_whisper` was found.\n"
            "Install whisper.cpp (`brew install whisper-cpp`) and pass `--whisper-model /path/to/ggml-large-v3-turbo-q5_0.bin`."
        )

    voice_out = out_dir / "voice_notes"
    voice_out.mkdir(parents=True, exist_ok=True)
    records: List[Dict[str, Any]] = []

    for idx, af in enumerate(audio_files, 1):
        audio_sha = sha256_file(af)
        mtime = dt.datetime.fromtimestamp(af.stat().st_mtime, tz=dt.timezone.utc)
        date_prefix = mtime.strftime("%Y-%m-%d")
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", af.stem).strip("_")[:48] or "voice"
        dst = voice_out / f"{date_prefix}_{slug}_{audio_sha[:8]}.md"

        if dry_run:
            records.append(
                {
                    "kind": "audio_dry_run",
                    "source_path": str(af),
                    "raw_audio_sha256": audio_sha,
                    "captured_utc": mtime.isoformat(),
                    "output_md": str(dst.relative_to(out_dir)),
                    "backend": backend,
                }
            )
            continue

        if dst.exists():
            # Idempotent resume: never re-transcribe an already-hashed voice memo!
            continue

        print(f"  [{idx}/{len(audio_files)}] Transcribing `{af.name}` ({backend})...")
        raw_txt, segs = transcribe_audio_file(af, backend, str(exe), whisper_model)
        cleaned = clean_text_lightly(raw_txt, strip_disfluencies=strip_disfluencies)
        if not cleaned:
            continue
        dst.write_text(cleaned + "\n", encoding="utf-8")
        os.utime(dst, (af.stat().st_atime, af.stat().st_mtime))
        records.append(
            {
                "kind": "voice_memo",
                "source_path": str(af),
                "raw_audio_sha256": audio_sha,
                "captured_utc": mtime.isoformat(),
                "output_md": str(dst.relative_to(out_dir)),
                "words": len(cleaned.split()),
                "timecodes": segs,
            }
        )
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="100% Local Offline Audio & Obsidian Vault Ingestor")
    parser.add_argument("--obsidian-dir", type=Path, default=None, help="Path to Obsidian Markdown vault")
    parser.add_argument("--audio-dir", type=Path, default=None, help="Path to folder of .m4a/.wav/.mp3 voice memos")
    parser.add_argument("--whisper-model", type=Path, default=None, help="Path to local whisper.cpp GGML model (.bin)")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory for clean dated Markdown")
    parser.add_argument("--keep-disfluencies", action="store_true", help="Do not strip filler words (uh/um)")
    parser.add_argument("--dry-run", action="store_true", help="Scan & hash files without invoking Whisper")
    args = parser.parse_args()

    if not args.obsidian_dir and not args.audio_dir:
        parser.error("Provide at least one of --obsidian-dir or --audio-dir")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    all_recs: List[Dict[str, Any]] = []
    strip_disf = not args.keep_disfluencies

    if args.obsidian_dir:
        recs = ingest_obsidian_vault(args.obsidian_dir, args.out_dir, strip_disfluencies=strip_disf)
        print(f"[OK] Obsidian vault: {len(recs)} clean note(s) -> {args.out_dir / 'notes'}")
        all_recs.extend(recs)

    if args.audio_dir:
        recs = ingest_audio_folder(
            args.audio_dir,
            args.out_dir,
            whisper_model=args.whisper_model,
            strip_disfluencies=strip_disf,
            dry_run=args.dry_run,
        )
        print(f"[OK] Voice memos: {len(recs)} file(s) processed -> {args.out_dir / 'voice_notes'}")
        all_recs.extend(recs)

    manifest_path = args.out_dir / "ingest_manifest.jsonl"
    with manifest_path.open("a", encoding="utf-8") as fh:
        for r in all_recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[OK] Provenance & non-destructive timecodes appended -> {manifest_path}")


if __name__ == "__main__":
    main()
