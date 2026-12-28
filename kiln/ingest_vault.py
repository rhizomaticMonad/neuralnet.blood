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
import sqlite3
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

AUDIO_EXTS = {".m4a", ".wav", ".mp3", ".flac", ".ogg", ".opus", ".aac"}
SKIP_DIRS = {".obsidian", ".trash", ".git", "node_modules", "templates", "_templates"}
APPLE_EPOCH = dt.datetime(2001, 1, 1, tzinfo=dt.timezone.utc)
DEFAULT_APPLE_VOICE_MEMOS_DIR = Path.home() / "Library/Group Containers/group.com.apple.VoiceMemos.shared/Recordings"

YAML_FM_RE = re.compile(r"\A---\s*\n.*?\n---\s*\n", re.S)
CODE_FENCE_RE = re.compile(r"```.*?```", re.S)
CHECKBOX_LINE_RE = re.compile(r"^\s*[-*]\s+\[[ xX]\]\s+.*$", re.M)
THREAD_META_RE = re.compile(r"^\{\s*\d+(?:\.\d+)*\s*\}\s*$|^\+\s+\d{2}:\d{2}:\d{2}\s+\d{4}-\d{2}-\d{2}.*$", re.M)
BARE_URL_LINE_RE = re.compile(r"^\s*(?:[-*]\s+)?https?://\S+\s*$", re.M)
DISFLUENCY_RE = re.compile(r"(?<!\w)(?:uh+|um+|er+|ah+)(?:,\s*|\s+)(?!\w)", re.I)
MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
MULTI_BLANK_RE = re.compile(r"\n{3,}")
LECTURE_LABEL_RE = re.compile(r"\b(?:lecture|class|podcast|meeting|interview|exam|seminar)\b", re.I)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_text_lightly(raw: str, strip_disfluencies: bool = True, strip_checklists: bool = True) -> str:
    """Strip Obsidian structural noise, chore checkboxes, bare URLs, and light filler tics while preserving exact voice."""
    txt = YAML_FM_RE.sub("", raw)
    txt = CODE_FENCE_RE.sub("\n", txt)
    if strip_checklists:
        txt = CHECKBOX_LINE_RE.sub("", txt)
    txt = THREAD_META_RE.sub("", txt)
    txt = BARE_URL_LINE_RE.sub("", txt)
    # Remove Obsidian embed/wikilink syntax noise while keeping readable text
    txt = re.sub(r"!\[\[[^\]]+\]\]", "", txt)
    txt = re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", r"\2", txt)
    txt = re.sub(r"\[\[([^\]]+)\]\]", r"\1", txt)
    # Drop empty headings left behind after removing checklists (e.g. `# ideal actions`)
    txt = re.sub(r"^#{1,6}\s+ideal actions\s*$", "", txt, flags=re.I | re.M)
    if strip_disfluencies:
        txt = DISFLUENCY_RE.sub("", txt)
    txt = MULTI_SPACE_RE.sub(" ", txt)
    txt = MULTI_BLANK_RE.sub("\n\n", txt)
    return txt.strip()


def extract_apple_tsrp_transcript(m4a_path: Path) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Zero-GPU instant extractor for macOS/iOS Apple Voice Memos native `tsrp` MP4 atoms!
    Extracts exact transcript text and word/run-level `[start_ms, end_ms]` timecodes in milliseconds.
    """
    data = m4a_path.read_bytes()
    idx = data.find(b"tsrp")
    if idx < 4:
        return "", []
    sz = struct.unpack(">I", data[idx - 4 : idx])[0]
    if sz <= 8 or idx - 4 + sz > len(data):
        return "", []
    try:
        obj = json.loads(data[idx + 4 : idx - 4 + sz].decode("utf-8", errors="ignore"))
    except Exception:
        return "", []
    attr = obj.get("attributedString", {})
    pieces: List[str] = []
    segs: List[Dict[str, Any]] = []
    if isinstance(attr, dict):
        runs = attr.get("runs", [])
        table = attr.get("attributeTable", [])
        # `runs` alternates [text_str, attr_idx, text_str, attr_idx, ...]
        i = 0
        while i < len(runs):
            item = runs[i]
            if isinstance(item, str):
                pieces.append(item)
                if i + 1 < len(runs) and isinstance(runs[i + 1], int):
                    t_idx = runs[i + 1]
                    if 0 <= t_idx < len(table) and isinstance(table[t_idx], dict):
                        tr = table[t_idx].get("timeRange")
                        if isinstance(tr, list) and len(tr) == 2 and item.strip():
                            segs.append(
                                {
                                    "start_ms": int(float(tr[0]) * 1000),
                                    "end_ms": int(float(tr[1]) * 1000),
                                    "text": item.strip(),
                                }
                            )
                    i += 2
                    continue
            i += 1
    elif isinstance(attr, list):
        # Older Apple `attributedString` format: flat list alternating strings & attribute dicts
        i = 0
        while i < len(attr):
            item = attr[i]
            if isinstance(item, str):
                pieces.append(item)
                if i + 1 < len(attr) and isinstance(attr[i + 1], dict):
                    tr = attr[i + 1].get("timeRange")
                    if isinstance(tr, list) and len(tr) == 2 and item.strip():
                        segs.append(
                            {
                                "start_ms": int(float(tr[0]) * 1000),
                                "end_ms": int(float(tr[1]) * 1000),
                                "text": item.strip(),
                            }
                        )
                    i += 2
                    continue
            i += 1
    return "".join(pieces).strip(), segs


def ingest_apple_voice_memos(
    recordings_dir: Path,
    out_dir: Path,
    strip_disfluencies: bool,
    since_date: Optional[str] = None,
    max_duration_secs: float = 1500.0,
    include_long_to_archive: bool = True,
) -> List[Dict[str, Any]]:
    """
    Extract native Apple Voice Memos transcripts (`tsrp` atoms) + exact capture metadata
    from `CloudRecordings.db` (read-only) in seconds!
    - Clean solo memos (<= `max_duration_secs`, non-lecture label, >= `since_date`) go to `voice_notes/`
      (high-signal Layer-2 training & Layer-1 witness corpus).
    - Long recordings (>25 min) or labeled lectures go to `archive_long/` (kept out of LoRA weights
      so professor lectures / multi-speaker podcasts never poison your personal voice!).
    """
    db_path = recordings_dir / "CloudRecordings.db"
    meta_by_name: Dict[str, Tuple[dt.datetime, float, str]] = {}
    if db_path.exists():
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            for zdate, zdur, zlabel, zpath in conn.execute(
                "SELECT ZDATE, ZDURATION, ZCUSTOMLABEL, ZPATH FROM ZCLOUDRECORDING WHERE ZPATH IS NOT NULL"
            ).fetchall():
                if zdate is None or not zpath:
                    continue
                cap_dt = APPLE_EPOCH + dt.timedelta(seconds=float(zdate))
                meta_by_name[Path(str(zpath)).name] = (cap_dt, float(zdur or 0.0), str(zlabel or ""))
        finally:
            conn.close()

    voice_out = out_dir / "voice_notes"
    archive_out = out_dir / "archive_long"
    voice_out.mkdir(parents=True, exist_ok=True)
    if include_long_to_archive:
        archive_out.mkdir(parents=True, exist_ok=True)

    records: List[Dict[str, Any]] = []
    seen_hashes: set[str] = set()
    skipped_no_tsrp = 0
    kept_core = 0
    kept_archive = 0

    for m4a in sorted(recordings_dir.glob("*.m4a")):
        raw_txt, segs = extract_apple_tsrp_transcript(m4a)
        if not raw_txt:
            skipped_no_tsrp += 1
            continue
        cleaned = clean_text_lightly(raw_txt, strip_disfluencies=strip_disfluencies, strip_checklists=False)
        words = len(cleaned.split())
        if words < 15:
            continue
        txt_sha = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        if txt_sha in seen_hashes:
            continue
        seen_hashes.add(txt_sha)

        if m4a.name in meta_by_name:
            cap_dt, dur_s, label = meta_by_name[m4a.name]
        else:
            cap_dt = dt.datetime.fromtimestamp(m4a.stat().st_mtime, tz=dt.timezone.utc)
            dur_s, label = 0.0, ""
        date_str = cap_dt.strftime("%Y-%m-%d")
        is_archive = (
            (since_date is not None and date_str < since_date)
            or (max_duration_secs > 0 and dur_s > max_duration_secs)
            or bool(LECTURE_LABEL_RE.search(label))
        )
        if is_archive and not include_long_to_archive:
            continue

        target_dir = archive_out if is_archive else voice_out
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", label or m4a.stem).strip("_")[:48] or "memo"
        dst = target_dir / f"{date_str}_{slug}_{txt_sha[:8]}.md"
        dst.write_text(cleaned + "\n", encoding="utf-8")
        ts = cap_dt.timestamp()
        os.utime(dst, (ts, ts))
        if is_archive:
            kept_archive += 1
        else:
            kept_core += 1

        records.append(
            {
                "kind": "apple_voice_memo_archive" if is_archive else "apple_voice_memo",
                "source_path": str(m4a),
                "label": label,
                "duration_secs": round(dur_s, 1),
                "raw_audio_sha256": sha256_file(m4a),
                "captured_utc": cap_dt.isoformat(),
                "output_md": str(dst.relative_to(out_dir)),
                "words": words,
                "start_ms": segs[0]["start_ms"] if segs else 0,
                "end_ms": segs[-1]["end_ms"] if segs else int(dur_s * 1000),
            }
        )

    print(
        f"[OK] Apple Voice Memos (native tsrp): {kept_core} core solo memos -> {voice_out} | "
        f"{kept_archive} long/older archived -> {archive_out} | {skipped_no_tsrp} missing native tsrp"
    )
    return records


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


def ingest_obsidian_vault(
    vault_dirs: List[Path],
    out_dir: Path,
    strip_disfluencies: bool,
    since_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    md_out = out_dir / "notes"
    md_out.mkdir(parents=True, exist_ok=True)
    seen_hashes: set[str] = set()
    date_name_re = re.compile(r"^(20\d{2})[.\-](\d{2})[.\-](\d{2})")

    for vault_dir in vault_dirs:
        for src in sorted(vault_dir.rglob("*.md")):
            if any(part.lower() in SKIP_DIRS or part.startswith(".") for part in src.relative_to(vault_dir).parts[:-1]):
                continue
            raw = src.read_text(encoding="utf-8", errors="ignore")
            cleaned = clean_text_lightly(raw, strip_disfluencies=strip_disfluencies)
            if len(cleaned.split()) < 12:
                continue
            txt_sha = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
            if txt_sha in seen_hashes:
                continue
            seen_hashes.add(txt_sha)

            m = date_name_re.match(src.stem)
            if m:
                yr, mo, dy = m.group(1), m.group(2), m.group(3)
                dy_safe = "01" if dy == "00" else dy
                date_prefix = f"{yr}-{mo}-{dy_safe}"
                try:
                    cap_dt = dt.datetime.fromisoformat(f"{date_prefix}T12:00:00+00:00")
                except ValueError:
                    cap_dt = dt.datetime.fromtimestamp(src.stat().st_mtime, tz=dt.timezone.utc)
                    date_prefix = cap_dt.strftime("%Y-%m-%d")
            else:
                cap_dt = dt.datetime.fromtimestamp(src.stat().st_mtime, tz=dt.timezone.utc)
                date_prefix = cap_dt.strftime("%Y-%m-%d")

            if since_date and date_prefix < since_date:
                continue

            rel_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", src.stem).strip("_")[:64] or "note"
            dst_name = f"{date_prefix}_{rel_slug}_{txt_sha[:6]}.md"
            dst = md_out / dst_name
            dst.write_text(cleaned + "\n", encoding="utf-8")
            ts = cap_dt.timestamp()
            os.utime(dst, (ts, ts))
            records.append(
                {
                    "kind": "obsidian_md",
                    "source_path": str(src),
                    "source_sha256": sha256_file(src),
                    "captured_utc": cap_dt.isoformat(),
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
    parser = argparse.ArgumentParser(description="100% Local Offline Audio, Apple Voice Memos & Obsidian Vault Ingestor")
    parser.add_argument("--obsidian-dir", type=Path, action="append", default=None, help="Path(s) to Obsidian Markdown folder(s)")
    parser.add_argument("--apple-voice-memos", action="store_true", help="Extract native macOS Voice Memos `tsrp` transcripts directly (instant!)")
    parser.add_argument("--voice-memos-dir", type=Path, default=DEFAULT_APPLE_VOICE_MEMOS_DIR, help="Override Apple Voice Memos Recordings dir")
    parser.add_argument("--audio-dir", type=Path, default=None, help="Path to folder of raw .m4a/.wav/.mp3 for Whisper transcription")
    parser.add_argument("--whisper-model", type=Path, default=None, help="Path to local whisper.cpp GGML model (.bin)")
    parser.add_argument("--since", type=str, default=None, help="Optional YYYY-MM-DD cutoff for core training set (older items archived)")
    parser.add_argument("--max-memo-secs", type=float, default=1500.0, help="Archive memos longer than N secs (default 1500s = 25m, skips lectures)")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory for clean dated Markdown")
    parser.add_argument("--keep-disfluencies", action="store_true", help="Do not strip filler words (uh/um)")
    parser.add_argument("--dry-run", action="store_true", help="Scan & hash audio files without invoking Whisper")
    args = parser.parse_args()

    if not args.obsidian_dir and not args.audio_dir and not args.apple_voice_memos:
        parser.error("Provide at least one of --obsidian-dir, --apple-voice-memos, or --audio-dir")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    all_recs: List[Dict[str, Any]] = []
    strip_disf = not args.keep_disfluencies

    if args.obsidian_dir:
        recs = ingest_obsidian_vault(args.obsidian_dir, args.out_dir, strip_disfluencies=strip_disf, since_date=args.since)
        print(f"[OK] Obsidian vault(s): {len(recs)} clean deduplicated note(s) -> {args.out_dir / 'notes'}")
        all_recs.extend(recs)

    if args.apple_voice_memos:
        recs = ingest_apple_voice_memos(
            args.voice_memos_dir,
            args.out_dir,
            strip_disfluencies=strip_disf,
            since_date=args.since,
            max_duration_secs=args.max_memo_secs,
        )
        all_recs.extend(recs)

    if args.audio_dir:
        recs = ingest_audio_folder(
            args.audio_dir,
            args.out_dir,
            whisper_model=args.whisper_model,
            strip_disfluencies=strip_disf,
            dry_run=args.dry_run,
        )
        print(f"[OK] Raw audio folder: {len(recs)} file(s) processed -> {args.out_dir / 'voice_notes'}")
        all_recs.extend(recs)

    manifest_path = args.out_dir / "ingest_manifest.jsonl"
    with manifest_path.open("a", encoding="utf-8") as fh:
        for r in all_recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[OK] Provenance & non-destructive timecodes appended -> {manifest_path}")


if __name__ == "__main__":
    main()
