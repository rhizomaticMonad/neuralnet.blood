#!/usr/bin/env python3
"""
Chronomancer Offline Hybrid Semantic Index (`kiln/semantic_index.py`)
=====================================================================

Zero-PyTorch, zero-ONNX, zero-network static subword dense embeddings (Model2Vec `potion-base-8M`
quantized to 256-dim `int8`) stored right inside each single-file `.mind` cartridge (`witness_embeddings`)
and paired with a ~8 MB local SQLite lexicon (`~/.chronomancer/models/semantic_lexicon.sqlite`).

Why this exists:
  - Lexical BM25 alone misses conceptual / metaphorical / cross-register phrasing
    ("burnout" <-> "weary and heavy laden", "worrying about people's opinions" <-> "reputation / praise").
  - Static WordPiece subword lookup + mean pool runs in < 2 ms per query on 20,000 passages
    with zero background daemon and ~7.6 MB RAM, preserving Chronomancer's airplane-mode stack.
  - Fused with FTS5 BM25 via Reciprocal Rank Fusion (RRF k=60) in `minds/cartridge.py`.
"""

from __future__ import annotations

import argparse
import array
import json
import math
import os
import re
import sqlite3
import struct
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import numpy as np  # type: ignore
except ImportError:
    np = None  # Pure-stdlib fallback still works!

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "minds") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "minds"))

from cartridge import ensure_witnesses_fts, parse_safetensors_bytes  # noqa: E402

DEFAULT_MODEL_DIR = Path.home() / ".chronomancer" / "models" / "potion-base-8M"
DEFAULT_LEXICON_PATH = Path.home() / ".chronomancer" / "models" / "semantic_lexicon.sqlite"
SEMANTIC_MODEL_TAG = "potion-base-8M-int8-256d"
EMBED_DIM = 256

_SPECIAL_TOKENS = frozenset({"[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"})
_WORD_SPLIT_RE = re.compile(r"[a-z0-9]+|[^\s\w]")


def _normalize_bert_text(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").lower()
    # Strip combining accents cleanly while keeping ASCII words crisp
    out: List[str] = []
    for ch in s:
        cat = unicodedata.category(ch)
        if cat == "Mn" or cat in ("Cc", "Cf"):
            continue
        out.append(ch)
    return "".join(out)


def build_lexicon_sqlite(
    model_dir: Path = DEFAULT_MODEL_DIR,
    out_sqlite: Path = DEFAULT_LEXICON_PATH,
) -> Dict[str, Any]:
    """
    Convert Hugging Face `minishlab/potion-base-8M` (`model.safetensors` + `tokenizer.json`)
    into a single compact ~8.5 MB SQLite lexicon (`semantic_lexicon.sqlite`) with `int8`
    per-token quantized vectors + `float32` per-token scales.
    """
    st_path = model_dir / "model.safetensors"
    tok_path = model_dir / "tokenizer.json"
    if not st_path.exists() or not tok_path.exists():
        raise FileNotFoundError(f"Expected model.safetensors and tokenizer.json in {model_dir}")

    tok_json = json.loads(tok_path.read_text(encoding="utf-8"))
    vocab: Dict[str, int] = tok_json["model"]["vocab"]
    header, data_view = parse_safetensors_bytes(st_path.read_bytes())
    emb_info = header["embeddings"]
    rows, dim = int(emb_info["shape"][0]), int(emb_info["shape"][1])
    if dim != EMBED_DIM:
        raise ValueError(f"Expected dim={EMBED_DIM}, got {dim}")
    start, end = int(emb_info["data_offsets"][0]), int(emb_info["data_offsets"][1])
    raw_bytes = data_view[start:end]

    out_sqlite.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_sqlite.with_suffix(".sqlite.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    conn = sqlite3.connect(str(tmp_path))
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.executescript(
            """
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE tokens (
                token TEXT PRIMARY KEY,
                scale REAL NOT NULL,
                vec BLOB NOT NULL
            );
            """
        )
        conn.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            [
                ("model_tag", SEMANTIC_MODEL_TAG),
                ("dim", str(dim)),
                ("source", "minishlab/potion-base-8M"),
                ("license", "MIT"),
            ],
        )

        if np is not None:
            mat = np.frombuffer(raw_bytes, dtype="<f4").reshape(rows, dim)
            insert_rows: List[Tuple[str, float, bytes]] = []
            for tok, tid in vocab.items():
                if tok in _SPECIAL_TOKENS or tid < 0 or tid >= rows:
                    continue
                vec = mat[tid]
                max_abs = float(np.max(np.abs(vec)))
                if max_abs < 1e-9:
                    continue
                scale = max_abs / 127.0
                q = np.clip(np.rint(vec / scale), -127, 127).astype(np.int8)
                insert_rows.append((tok, scale, q.tobytes()))
        else:
            insert_rows = []
            row_bytes = dim * 4
            for tok, tid in vocab.items():
                if tok in _SPECIAL_TOKENS or tid < 0 or tid >= rows:
                    continue
                off = tid * row_bytes
                vals = struct.unpack_from(f"<{dim}f", raw_bytes, off)
                max_abs = max(abs(x) for x in vals)
                if max_abs < 1e-9:
                    continue
                scale = max_abs / 127.0
                q_arr = array.array("b", (max(-127, min(127, int(round(x / scale)))) for x in vals))
                insert_rows.append((tok, scale, q_arr.tobytes()))

        conn.executemany("INSERT INTO tokens (token, scale, vec) VALUES (?, ?, ?)", insert_rows)
        conn.commit()
    finally:
        conn.close()

    os.replace(tmp_path, out_sqlite)
    return {
        "lexicon_path": str(out_sqlite),
        "tokens": len(insert_rows),
        "dim": dim,
        "size_mb": round(out_sqlite.stat().st_size / (1024 * 1024), 2),
    }


class StaticWordPieceEncoder:
    """In-memory static subword encoder backed by `semantic_lexicon.sqlite` (~7.6 MB RAM)."""

    def __init__(self, lexicon_path: Path) -> None:
        self.lexicon_path = lexicon_path
        conn = sqlite3.connect(f"file:{lexicon_path}?mode=ro", uri=True)
        try:
            rows = conn.execute("SELECT token, scale, vec FROM tokens").fetchall()
        finally:
            conn.close()

        self.token_to_idx: Dict[str, int] = {}
        self.dim = EMBED_DIM
        n = len(rows)
        if np is not None:
            self.scales = np.empty(n, dtype=np.float32)
            self.vecs_i8 = np.empty((n, EMBED_DIM), dtype=np.int8)
            for idx, (tok, sc, blob) in enumerate(rows):
                self.token_to_idx[tok] = idx
                self.scales[idx] = float(sc)
                self.vecs_i8[idx] = np.frombuffer(blob, dtype=np.int8)
            self._py_rows = None
        else:
            self.scales = None
            self.vecs_i8 = None
            self._py_rows = []
            for idx, (tok, sc, blob) in enumerate(rows):
                self.token_to_idx[tok] = idx
                self._py_rows.append((float(sc), array.array("b", blob)))

    def tokenize_ids(self, text: str, max_words: int = 256) -> List[int]:
        norm = _normalize_bert_text(text)
        words = _WORD_SPLIT_RE.findall(norm)[:max_words]
        tmap = self.token_to_idx
        ids: List[int] = []
        for w in words:
            direct = tmap.get(w)
            if direct is not None:
                ids.append(direct)
                continue
            if len(w) > 40:
                continue
            # Greedy longest-subword WordPiece matching (`##` continuation)
            start = 0
            sub_ids: List[int] = []
            ok = True
            wlen = len(w)
            while start < wlen:
                end = wlen
                found_id: Optional[int] = None
                while end > start:
                    piece = w[start:end] if start == 0 else ("##" + w[start:end])
                    tid = tmap.get(piece)
                    if tid is not None:
                        found_id = tid
                        break
                    end -= 1
                if found_id is None:
                    ok = False
                    break
                sub_ids.append(found_id)
                start = end
            if ok and sub_ids:
                ids.extend(sub_ids)
        return ids

    def encode_float(self, text: str):
        ids = self.tokenize_ids(text)
        if not ids:
            return np.zeros(EMBED_DIM, dtype=np.float32) if np is not None else [0.0] * EMBED_DIM
        if np is not None:
            idx_arr = np.array(ids, dtype=np.int32)
            # Weighted sum of token int8 vectors * per-token scale, then L2 normalize
            mat = self.vecs_i8[idx_arr].astype(np.float32) * self.scales[idx_arr, None]
            acc = mat.mean(axis=0)
            norm = float(np.linalg.norm(acc))
            if norm > 1e-9:
                acc /= norm
            return acc
        acc_py = [0.0] * EMBED_DIM
        for tid in ids:
            sc, arr = self._py_rows[tid]  # type: ignore[index]
            for d in range(EMBED_DIM):
                acc_py[d] += arr[d] * sc
        n_inv = 1.0 / len(ids)
        acc_py = [x * n_inv for x in acc_py]
        norm = math.sqrt(sum(x * x for x in acc_py))
        if norm > 1e-9:
            acc_py = [x / norm for x in acc_py]
        return acc_py

    def encode_int8_bytes(self, text: str) -> bytes:
        vec = self.encode_float(text)
        if np is not None:
            max_abs = float(np.max(np.abs(vec)))
            if max_abs < 1e-9:
                return bytes(EMBED_DIM)
            q = np.clip(np.rint(vec * (127.0 / max_abs)), -127, 127).astype(np.int8)
            return q.tobytes()
        max_abs = max(abs(x) for x in vec)
        if max_abs < 1e-9:
            return bytes(EMBED_DIM)
        scale = 127.0 / max_abs
        return array.array("b", (max(-127, min(127, int(round(x * scale)))) for x in vec)).tobytes()


_ENCODER_CACHE: Dict[str, StaticWordPieceEncoder] = {}
_CARTRIDGE_EMB_CACHE: Dict[str, Tuple[float, Any]] = {}


def get_encoder(lexicon_path: Path = DEFAULT_LEXICON_PATH) -> Optional[StaticWordPieceEncoder]:
    if not lexicon_path.exists():
        return None
    key = str(lexicon_path.resolve())
    enc = _ENCODER_CACHE.get(key)
    if enc is None:
        enc = StaticWordPieceEncoder(lexicon_path)
        _ENCODER_CACHE[key] = enc
    return enc


def index_cartridge_embeddings(
    db_path: Path,
    lexicon_path: Path = DEFAULT_LEXICON_PATH,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Backfill BOTH `witnesses_fts` (if missing) AND `witness_embeddings (witness_id, vec BLOB)`
    into a `.mind` cartridge, strictly preserving `PRAGMA journal_mode = DELETE` (zero sidecars!).
    """
    enc = get_encoder(lexicon_path)
    if enc is None:
        raise FileNotFoundError(
            f"Missing semantic lexicon at {lexicon_path}. Run: python3 kiln/semantic_index.py build-lexicon"
        )
    fts_rebuilt = ensure_witnesses_fts(db_path)

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS witness_embeddings (
                witness_id INTEGER PRIMARY KEY,
                vec BLOB NOT NULL
            )
            """
        )
        w_cnt = conn.execute("SELECT COUNT(*) FROM witnesses").fetchone()[0]
        cur_cnt = conn.execute("SELECT COUNT(*) FROM witness_embeddings").fetchone()[0]
        cur_tag_row = conn.execute("SELECT value FROM meta WHERE key = 'semantic_model'").fetchone()
        cur_tag = cur_tag_row[0] if cur_tag_row else ""

        if not force and cur_cnt == w_cnt and cur_tag == SEMANTIC_MODEL_TAG:
            return {
                "path": str(db_path),
                "fts_rebuilt": fts_rebuilt,
                "embedded": cur_cnt,
                "skipped": True,
            }

        if force:
            conn.execute("DELETE FROM witness_embeddings")
            existing_ids: set[int] = set()
        else:
            existing_ids = {r[0] for r in conn.execute("SELECT witness_id FROM witness_embeddings").fetchall()}

        rows = conn.execute("SELECT id, work_title, section, text FROM witnesses ORDER BY id ASC").fetchall()
        batch: List[Tuple[int, bytes]] = []
        written = 0
        for wid, work, sec, txt in rows:
            if wid in existing_ids:
                continue
            # Include concise work/section header with passage text for richer topic grounding
            hdr = f"{work} {sec} " if sec and sec != "Main" else f"{work} "
            blob = enc.encode_int8_bytes(hdr + (txt or ""))
            batch.append((int(wid), blob))
            if len(batch) >= 1000:
                conn.executemany(
                    "INSERT OR REPLACE INTO witness_embeddings (witness_id, vec) VALUES (?, ?)",
                    batch,
                )
                written += len(batch)
                batch.clear()
        if batch:
            conn.executemany(
                "INSERT OR REPLACE INTO witness_embeddings (witness_id, vec) VALUES (?, ?)",
                batch,
            )
            written += len(batch)
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('semantic_model', ?)",
            (SEMANTIC_MODEL_TAG,),
        )
        conn.commit()
    finally:
        conn.close()

    _CARTRIDGE_EMB_CACHE.pop(str(db_path.resolve()), None)
    return {
        "path": str(db_path),
        "fts_rebuilt": fts_rebuilt,
        "embedded": written,
        "total_witnesses": w_cnt,
        "skipped": False,
    }


def _load_cartridge_matrix(db_path: Path):
    real = db_path.resolve()
    mtime = real.stat().st_mtime
    key = str(real)
    cached = _CARTRIDGE_EMB_CACHE.get(key)
    if cached and cached[0] == mtime:
        return cached[1]

    conn = sqlite3.connect(f"file:{real}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            """
            SELECT e.witness_id, w.genre, e.vec
            FROM witness_embeddings e
            JOIN witnesses w ON w.id = e.witness_id
            ORDER BY e.witness_id ASC
            """
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return None

    ids = [int(r[0]) for r in rows]
    is_fiction = [str(r[1]) == "fiction" for r in rows]
    if np is not None:
        mat = np.empty((len(rows), EMBED_DIM), dtype=np.int8)
        for i, r in enumerate(rows):
            mat[i] = np.frombuffer(r[2], dtype=np.int8)
        norms = np.linalg.norm(mat.astype(np.float32), axis=1)
        norms = np.where(norms > 1e-9, norms, 1.0)
        entry = (ids, np.array(is_fiction, dtype=bool), mat, norms)
    else:
        vecs = [array.array("b", r[2]) for r in rows]
        norms_py = [math.sqrt(sum(x * x for x in v)) or 1.0 for v in vecs]
        entry = (ids, is_fiction, vecs, norms_py)

    _CARTRIDGE_EMB_CACHE[key] = (mtime, entry)
    return entry


def query_dense_witnesses(
    db_path: Path,
    query_text: str,
    limit: int = 24,
    allow_fiction: bool = False,
    lexicon_path: Path = DEFAULT_LEXICON_PATH,
) -> List[Dict[str, Any]]:
    """
    Fast (< 3 ms) offline dense cosine retrieval against a cartridge's `witness_embeddings` table.
    """
    enc = get_encoder(lexicon_path)
    if enc is None or not db_path.exists():
        return []
    q_vec = enc.encode_float(query_text)
    if np is not None:
        if float(np.linalg.norm(q_vec)) < 1e-9:
            return []
    elif sum(x * x for x in q_vec) < 1e-9:
        return []

    loaded = _load_cartridge_matrix(db_path)
    if loaded is None:
        return []

    if np is not None:
        ids, fic_mask, mat, norms = loaded
        # Exact cosine similarity: (mat_i8 @ q_f32) / ||mat_i8|| (since ||q_f32|| == 1)
        scores = (mat.astype(np.float32) @ q_vec) / norms
        if not allow_fiction:
            scores = np.where(fic_mask, -2.0, scores)
        k = min(limit, len(ids))
        if k <= 0:
            return []
        top_idx = np.argpartition(scores, -k)[-k:]
        top_idx = top_idx[np.argsort(scores[top_idx])[::-1]]
        picked = [(ids[int(i)], float(scores[int(i)])) for i in top_idx if float(scores[int(i)]) > 0.10]
    else:
        ids, fic_mask, vecs, norms_py = loaded
        scored: List[Tuple[float, int]] = []
        for idx, wid in enumerate(ids):
            if not allow_fiction and fic_mask[idx]:
                continue
            v = vecs[idx]
            dot = sum(v[d] * q_vec[d] for d in range(EMBED_DIM))
            cos = dot / norms_py[idx]
            if cos > 0.10:
                scored.append((cos, wid))
        scored.sort(key=lambda kv: kv[0], reverse=True)
        picked = [(wid, cos) for cos, wid in scored[:limit]]

    if not picked:
        return []

    score_by_id = dict(picked)
    placeholders = ",".join("?" for _ in picked)
    conn = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            f"""
            SELECT id, urn, work_title, section, para_idx, genre, created_at, text
            FROM witnesses
            WHERE id IN ({placeholders})
            """,
            [wid for wid, _ in picked],
        ).fetchall()
    finally:
        conn.close()

    by_id = {int(r[0]): r for r in rows}
    out: List[Dict[str, Any]] = []
    for wid, cos in picked:
        r = by_id.get(wid)
        if not r:
            continue
        out.append(
            {
                "urn": r[1],
                "work": r[2],
                "section": r[3],
                "para": str(r[4]),
                "genre": r[5],
                "created_at": r[6],
                "text": r[7],
                "dense_cos": round(cos, 4),
            }
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Chronomancer Offline Static Semantic Indexer (Model2Vec int8)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build-lexicon", help="Convert potion-base-8M safetensors into semantic_lexicon.sqlite")
    p_build.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    p_build.add_argument("--out", type=Path, default=DEFAULT_LEXICON_PATH)

    p_idx = sub.add_parser("index", help="Backfill FTS5 + witness_embeddings into one or more .mind files")
    p_idx.add_argument("paths", nargs="+", type=Path)
    p_idx.add_argument("--lexicon", type=Path, default=DEFAULT_LEXICON_PATH)
    p_idx.add_argument("--force", action="store_true")

    args = parser.parse_args()
    if args.cmd == "build-lexicon":
        res = build_lexicon_sqlite(args.model_dir, args.out)
        print(json.dumps(res, indent=2))
    elif args.cmd == "index":
        seen: set[Path] = set()
        for raw_p in args.paths:
            targets = sorted(raw_p.rglob("*.mind")) if raw_p.is_dir() else [raw_p]
            for t in targets:
                rp = t.resolve()
                if rp in seen or not rp.exists():
                    continue
                seen.add(rp)
                res = index_cartridge_embeddings(rp, lexicon_path=args.lexicon, force=args.force)
                print(
                    f"[semantic_index] {rp.name:30s} fts_rebuilt={str(res['fts_rebuilt']):5s} "
                    f"embedded={res['embedded']} skipped={res['skipped']}"
                )


if __name__ == "__main__":
    main()
