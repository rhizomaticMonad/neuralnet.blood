#!/usr/bin/env python3
"""
Chronomancer Airplane-Mode Local Studio UI (`kiln/studio_ui.py`)
================================================================

Zero-dependency (Python stdlib only!), zero-CDN, 100% offline browser UI for
Client #0 and paying Client #1 commissions on any 16 GB Mac, Windows, or Linux laptop.

Two Calm Surfaces in One Offline App:
  1. Desk (Talk): Minimalist monastic dialogue with Solo Minds or Sequential Roundtable,
     Bar Plugta (Challenge first), Quaker Clearness (Questions only), and Live Witness Gate.
  2. Trace Inspector (Lens -> Inspect cartridge): Non-destructive corpus observability,
     pure-Blood-equivalent hygiene audit (chatbot echoes, PKM setup noise, errands, slug check),
     Human Gavel overrides (`Core | Archive | Quarantine`) wired directly into live Desk
     retrieval via `<name>.mind.curation.json` sidecar, and standalone HTML/Markdown Client
     Mastering & Audit Sheet export.

Usage:
  python3 kiln/studio_ui.py --minds-dir ./minds/data --llm-url http://127.0.0.1:8080/v1 --port 8787
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "minds"))
sys.path.insert(0, str(REPO_ROOT / "kiln"))
from audit_sheet import render_audit_sheet_html, render_audit_sheet_markdown  # noqa: E402
from cartridge import (  # noqa: E402
    _extract_date_like_patterns,
    _strip_conversational_prefix,
    retrieve_witnesses,
    route_across_minds_zero_ram,
    tokenize_terms,
    verify_reply_citations,
)
from hygiene import (  # noqa: E402
    VALID_DISPOSITIONS,
    audit_cartridge,
    curation_sidecar_path,
    is_identity_slug_name,
    load_curation,
    save_curation_atomic,
)


def assert_loopback_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"DATA DIODE DENY: invalid scheme in {url}")
    if parsed.username or parsed.password:
        raise ValueError(f"DATA DIODE DENY: userinfo forbidden in {url}")
    if parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"DATA DIODE DENY: non-loopback LLM host `{parsed.hostname}` refused!")
    return url.rstrip("/")


# Lightweight mtime-keyed cache so 20k-passage audits stay instant across pagination & Desk asks
_AUDIT_CACHE: Dict[str, Tuple[Tuple[float, float], Dict[str, Any]]] = {}


def get_cached_audit(mind_path: Path, compute_file_sha: bool = False) -> Dict[str, Any]:
    real = mind_path.resolve()
    sp = curation_sidecar_path(real)
    sig = (
        real.stat().st_mtime if real.exists() else 0.0,
        sp.stat().st_mtime if sp.exists() else 0.0,
    )
    key = str(real)
    cached = _AUDIT_CACHE.get(key)
    if cached and cached[0] == sig and (not compute_file_sha or cached[1].get("file_sha256")):
        return cached[1]
    rep = audit_cartridge(real, compute_file_sha=compute_file_sha)
    _AUDIT_CACHE[key] = (sig, rep)
    return rep


def invalidate_audit_cache(mind_path: Path) -> None:
    _AUDIT_CACHE.pop(str(mind_path.resolve()), None)


def get_muted_urns(mind_path: Path) -> Set[str]:
    rep = get_cached_audit(mind_path, compute_file_sha=False)
    return {
        item["urn"]
        for item in rep.get("items") or []
        if item.get("effective_disposition") == "QUARANTINED"
    }


def _blood_engine_bin() -> Optional[Path]:
    env_p = os.environ.get("CHRONOMANCER_BLOOD_BIN", "").strip()
    cands = [Path(env_p)] if env_p else []
    cands.append(Path.home() / ".chronomancer" / "bin" / "neuralnet-blood")
    for p in cands:
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


_RECENT_CHECKIN_PATTERNS: Tuple[str, ...] = (
    "how's it going", "hows it going", "how is it going", "how's your day", "hows your day",
    "what's been on your mind", "whats been on your mind", "what is on your mind",
    "what have you been working on", "what have you been thinking about", "what's new", "whats new",
    "how have you been", "checking in",
)

_CHAT_REACTION_STOPWORDS: Set[str] = {
    "what", "else", "want", "also", "feel", "right", "where", "looking", "sounds", "like",
    "talking", "lot", "okay", "yeah", "cool", "nice", "doing", "with", "that", "this",
    "about", "mean", "think", "going", "will", "would", "could", "should", "there", "here",
    "have", "been", "your", "from", "just", "really", "pretty", "much", "more", "some",
}


def classify_personal_chat_turn(raw_prompt: str, history: Optional[List[Dict[str, Any]]] = None) -> str:
    """
    Route casual personal-mind conversation cleanly so greetings pull RECENT notes instead of
    random stopword hits (`"going"`, `"day"`), and mid-conversation reactions don't inject 5 random distractors!
    """
    low = " ".join((raw_prompt or "").lower().split())
    if any(p in low for p in _RECENT_CHECKIN_PATTERNS):
        return "recent_checkin"
    toks = [re.sub(r"[^a-z0-9]+", "", w) for w in low.split()]
    substantive = [t for t in toks if len(t) >= 4 and t not in _CHAT_REACTION_STOPWORDS]
    if history and len(substantive) <= 1 and len(toks) <= 22:
        return "conversational_followup"
    return "archive_search"


def trim_repetition_loop(text: str) -> str:
    """Safety-net circuit breaker: truncate degenerate sentence/clause repetition tails cleanly."""
    cleaned = (text or "").strip()
    if len(cleaned) < 80:
        return cleaned
    sents = re.split(r"(?<=[.!?])\s+", cleaned)
    if len(sents) >= 4:
        out: List[str] = []
        recent_norm: List[str] = []
        for s in sents:
            norm = re.sub(r"[^a-z0-9 ]+", "", s.lower()).strip()
            if len(norm) >= 10 and recent_norm.count(norm) >= 1:
                break
            out.append(s)
            recent_norm.append(norm)
        cleaned = " ".join(out).strip()
    words = cleaned.split()
    for span in range(4, 10):
        i = 0
        while i + 3 * span <= len(words):
            chunk = [w.lower().strip(".,?!") for w in words[i : i + span]]
            if (
                chunk == [w.lower().strip(".,?!") for w in words[i + span : i + 2 * span]]
                and chunk == [w.lower().strip(".,?!") for w in words[i + 2 * span : i + 3 * span]]
            ):
                trimmed = " ".join(words[: i + span]).rstrip(",;:")
                return trimmed if trimmed.endswith((".", "!", "?")) else (trimmed + ".")
            i += 1
    return cleaned


def retrieve_desk_witnesses(
    mind_path: Path,
    ret_query: str,
    bar_plugta: bool,
    muted: Set[str],
    limit: int = 5,
    raw_prompt: str = "",
    history: Optional[List[Dict[str, Any]]] = None,
    trust_domain: str = "PUBLIC",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Single authoritative Desk retrieval owner:
      - For PRIVATE personal minds, routes greetings/check-ins to your most recent clean reflections
        and skips distracting archive dumps on pure conversational follow-ups!
      - Uses compiled Pure-Blood Poincare-LLB (`bar_plugta=False`) or Chiral SU(2)
        *Bar Plugta* Thesis + Counter-Witness Doublets (`bar_plugta=True`) +
        Conformal Boundary-Horizon Abstention when `~/.chronomancer/bin/neuralnet-blood` exists.
      - Falls back cleanly to stdlib `retrieve_witnesses` otherwise.
    """
    is_private = str(trust_domain or "").upper() != "PUBLIC"
    if is_private and not bar_plugta and raw_prompt:
        turn_kind = classify_personal_chat_turn(raw_prompt, history)
        if turn_kind == "recent_checkin":
            rec_wits = fetch_recent_anchor_witnesses(mind_path, limit=3, excluded_urns=muted)
            for rw in rec_wits:
                rw.setdefault("para", str(rw.get("para_idx", "")))
                rw.setdefault("retrieval_mode", "recent-personal-anchor")
            return rec_wits, {"retrieval_engine": "recent-personal-anchor", "abstain_horizon": False}
        if turn_kind == "conversational_followup":
            return [], {"retrieval_engine": "direct-conversational-turn", "abstain_horizon": False}

    eff_limit = min(limit, 3) if (is_private and not bar_plugta) else limit
    blood_bin = _blood_engine_bin()
    lex_p = Path.home() / ".chronomancer" / "models" / "semantic_lexicon.sqlite"
    if blood_bin is not None and lex_p.is_file():
        try:
            resolved_mind = str(Path(mind_path).resolve())
            resolved_lex = str(lex_p.resolve())
            proc = subprocess.run(
                [str(blood_bin), "mind", "studio-retrieve", resolved_mind, ret_query, "1" if bar_plugta else "0", resolved_lex],
                capture_output=True,
                text=True,
                timeout=8.0,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                obj = json.loads(proc.stdout.strip())
                meta = {
                    "retrieval_engine": obj.get("engine", "pure-blood-poincare-llb"),
                    "abstain_horizon": bool(obj.get("abstain", False)),
                    "query_purity": round(float(obj.get("query_purity", 0.0)), 4),
                    "conformal_lambda": round(float(obj.get("conformal_lambda", 1.0)), 2),
                }
                if meta["abstain_horizon"]:
                    return [], meta
                raw_wits = obj.get("witnesses") or []
                filtered: List[Dict[str, Any]] = []
                for w in raw_wits:
                    if w.get("urn") in muted:
                        continue
                    enriched = dict(w)
                    enriched.setdefault("para", str(w.get("para_idx", "")))
                    enriched.setdefault("retrieval_mode", meta["retrieval_engine"])
                    filtered.append(enriched)
                    if len(filtered) >= eff_limit:
                        break
                if filtered:
                    return filtered, meta
        except Exception:
            pass

    raw_wits = retrieve_witnesses(mind_path, ret_query, limit=max(18, eff_limit * 3), allow_fiction=False)
    wits = [w for w in raw_wits if w.get("urn") not in muted][:eff_limit]
    return wits, {"retrieval_engine": "python-rrf-fallback", "abstain_horizon": False}


def route_desk_roundtable(
    ret_query: str,
    minds: Dict[str, Dict[str, Any]],
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    Single authoritative Roundtable router owner:
      - Uses Pure-Blood Poincare-LLB + Chiral SU(2) POVM Dialectical Roundtable when available
        (seating true dialectical pairs instead of redundant colinear echoes!).
      - Falls back cleanly to `route_across_minds_zero_ram` otherwise.
    """
    # Exclude raw archive duplicates (`me` or older `me_core_*` when newest `me_core_*` exists;
    # `bible` reference when `bible_wisdom` exists) so Roundtable seats only your sharpest Core!
    me_cores = sorted(k for k in minds.keys() if k.startswith("me_core"))
    active_me_core = me_cores[-1] if me_cores else None
    candidate_ids = [
        mid for mid in minds.keys()
        if not (active_me_core and (mid == "me" or (mid.startswith("me_core") and mid != active_me_core)))
        and not (mid == "bible" and "bible_wisdom" in minds)
    ]
    if len(candidate_ids) < 2:
        candidate_ids = list(minds.keys())

    blood_bin = _blood_engine_bin()
    lex_p = Path.home() / ".chronomancer" / "models" / "semantic_lexicon.sqlite"
    if blood_bin is not None and lex_p.is_file():
        try:
            paths = [str(Path(minds[m]["path"]).resolve()) for m in candidate_ids]
            proc = subprocess.run(
                [str(blood_bin), "mind", "studio-route", ret_query, *paths],
                capture_output=True,
                text=True,
                timeout=8.0,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                obj = json.loads(proc.stdout.strip())
                best_a = str(obj.get("best_a", ""))
                best_b = str(obj.get("best_b", ""))
                speakers = [m for m in (best_a, best_b) if m in minds]
                if len(speakers) == 2:
                    spk_set = set(speakers)
                    routing_list: List[Dict[str, Any]] = []
                    for r in obj.get("routes") or []:
                        mid = str(r.get("mind_id", ""))
                        if mid in minds:
                            routing_list.append({
                                "mind_id": mid,
                                "display_name": minds[mid]["display_name"],
                                "prob": round(float(r.get("prob", 0.0)), 4),
                                "picked": mid in spk_set,
                                "poincare_dist": round(float(r.get("poincare_dist", 0.0)), 3),
                                "mind_purity": round(float(r.get("mind_purity", 0.0)), 4),
                                "dialectical_utility": round(float(obj.get("dialectical_utility", 0.0)), 4),
                                "chiral_im": round(float(obj.get("chiral_im", 0.0)), 4),
                                "engine": obj.get("engine", "pure-blood-poincare-chiral-su2-roundtable"),
                            })
                    return speakers, routing_list
        except Exception:
            pass

    mind_sources = {mid: Path(m["path"]) for mid, m in minds.items()}
    voice_profiles = {mid: f"{m.get('tradition', '')} {m.get('voice_notes', '')}" for mid, m in minds.items()}
    ranked = route_across_minds_zero_ram(ret_query, mind_sources, voice_profiles=voice_profiles, temperature=0.55)
    speakers = [mid for mid, _prob, _det in ranked[:2] if mid in minds]
    spk_set = set(speakers)
    routing_list = [
        {
            "mind_id": mid,
            "display_name": minds[mid]["display_name"],
            "prob": round(float(prob), 4),
            "picked": mid in spk_set,
            **det,
        }
        for mid, prob, det in ranked
        if mid in minds
    ]
    return speakers, routing_list


def discover_minds(minds_dir: Path) -> Dict[str, Dict[str, Any]]:
    found: Dict[str, Dict[str, Any]] = {}
    if not minds_dir.exists():
        return found
    candidates: List[Path] = list(minds_dir.glob("*.mind")) + list(minds_dir.glob("*/*.mind"))
    for p in sorted(candidates):
        real = p.resolve()
        conn = sqlite3.connect(f"file:{real}?mode=ro", uri=True)
        try:
            meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
            w_cnt = conn.execute("SELECT COUNT(*) FROM witnesses").fetchone()[0]
            tables = {
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')").fetchall()
            }
            ad_rows = conn.execute("SELECT name, length(payload) FROM adapter_blobs").fetchall()
            adapters = [r[0] for r in ad_rows]
            gguf_bytes = next((int(r[1] or 0) for r in ad_rows if r[0] == "gguf"), 0)
            mlx_bytes = next((int(r[1] or 0) for r in ad_rows if r[0] == "mlx"), 0)
            adapter_mb = round((gguf_bytes or mlx_bytes) / (1024 * 1024), 1)
            has_fts5 = "witnesses_fts" in tables
            has_semantic = "witness_embeddings" in tables
        except Exception:
            continue
        finally:
            conn.close()
        mid = meta.get("mind_id") or p.stem.replace(".private", "")
        raw_display = meta.get("display_name", mid)
        cur = load_curation(real)
        ov_display = str((cur.get("meta_overrides") or {}).get("display_name") or "").strip()
        eff_display = ov_display or raw_display
        size_mb = round(real.stat().st_size / (1024 * 1024), 1)
        found[mid] = {
            "mind_id": mid,
            "display_name": eff_display,
            "raw_display_name": raw_display,
            "voice_mode": meta.get("voice_mode", "persona"),
            "identity_slug_warn": is_identity_slug_name(eff_display),
            "tradition": meta.get("tradition", ""),
            "voice_notes": meta.get("voice_notes", ""),
            "trust_domain": meta.get("trust_domain", "PRIVATE"),
            "witnesses": w_cnt,
            "adapters": adapters,
            "adapter_mb": adapter_mb,
            "has_fts5": has_fts5,
            "has_semantic": has_semantic,
            "semantic_model": meta.get("semantic_model", ""),
            "file_name": p.name,
            "size_mb": size_mb,
            "corpus_sha": (meta.get("corpus_sha256", "") or "")[:10],
            "path": str(p),
        }
    return found


def fetch_recent_anchor_witnesses(
    mind_path: Path,
    limit: int = 2,
    excluded_urns: Optional[Set[str]] = None,
) -> List[Dict[str, Any]]:
    """Fallback when keyword search returns 0 hits: pull recent clean passages (respecting Quarantine gavel)."""
    real = mind_path.resolve()
    conn = sqlite3.connect(f"file:{real}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT urn, work_title, section, para_idx, text FROM witnesses "
            "WHERE genre != 'fiction' AND word_count >= 40 "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (max(limit * 10, 24),),
        ).fetchall()
    except Exception:
        return []
    finally:
        conn.close()
    excluded = excluded_urns or set()
    out: List[Dict[str, Any]] = []
    for r in rows:
        if not r[4] or r[0] in excluded:
            continue
        out.append({"urn": r[0], "work": r[1] or "", "section": r[2] or "", "para_idx": r[3] or 0, "text": r[4] or ""})
        if len(out) >= limit:
            break
    return out


def fetch_llama_lora_map(llm_base_url: str) -> Dict[str, int]:
    """Query `GET /lora-adapters` on local `llama-server` to map mind_id -> adapter id automatically."""
    root = llm_base_url[:-3] if llm_base_url.endswith("/v1") else llm_base_url
    try:
        with urllib.request.urlopen(f"{root}/lora-adapters", timeout=2.0) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        mapping: Dict[str, int] = {}
        for item in items:
            aid = int(item.get("id", -1))
            path_str = str(item.get("path", "")).lower()
            stem = Path(path_str).stem.replace("_adapter", "").replace(".private", "")
            if aid >= 0:
                mapping[stem] = aid
                mapping[Path(path_str).parent.name.lower()] = aid
        return mapping
    except Exception:
        return {}


_PUSHBACK_RE = re.compile(
    r"^\s*(?:wait|hold on|actually|no\b|sorry|hmm+|really\??|are you sure|"
    r"i\s+thought|didn'?t\s+(?:you|he|she|they|it)|wasn'?t\s+(?:he|she|there|it)|"
    r"i\s+mean|that'?s\s+(?:not|wrong)|wrong\b|incorrect\b|check\s+again)",
    re.I,
)


def is_pushback_prompt(prompt: str) -> bool:
    return bool(_PUSHBACK_RE.search((prompt or "").strip()))


def _extract_anchor_tokens(text: str) -> List[str]:
    """Extract capitalized proper nouns and strong content words from a prior user prompt."""
    proper = re.findall(r"(?<!^)\b[A-Z][a-z]{2,}\b", text or "")
    toks = tokenize_terms(text or "")
    out: List[str] = []
    seen: Set[str] = set()
    for w in [p.lower() for p in proper] + toks:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out[:6]


def build_retrieval_query(prompt: str, history: Optional[List[Dict[str, Any]]]) -> str:
    """
    Carry forward prior USER topic anchors on pronoun follow-ups AND conversational
    pushbacks/corrections ('I thought Joseph had a younger brother', 'Wait, are you sure?').
    Never reads from prior assistant replies (prevents hallucination loops!).
    """
    cleaned = _strip_conversational_prefix(prompt) or prompt
    p_toks = tokenize_terms(cleaned)
    needs_anchor = (
        (len(p_toks) < 2 and not _extract_date_like_patterns(prompt))
        or is_pushback_prompt(prompt)
    )
    if not needs_anchor or not history:
        return cleaned
    for h in reversed(history):
        if h.get("role") == "user":
            prev = str(h.get("content", "")).strip()
            if prev:
                cur_set = set(p_toks)
                carry = [a for a in _extract_anchor_tokens(prev) if a not in cur_set]
                if carry:
                    return f"{cleaned} {' '.join(carry[:4])}"
                if len(p_toks) < 2:
                    return f"{prev} {cleaned}"
                return cleaned
    return cleaned


def _build_llm_payload(
    model: str,
    system_prompt: str,
    user_prompt: str,
    history: Optional[List[Dict[str, Any]]] = None,
    lora_scales: Optional[List[Dict[str, Any]]] = None,
    max_tokens: int = 420,
    temperature: float = 0.55,
    stream: bool = False,
    witness_block: str = "",
    quarantine_last_assistant: bool = False,
) -> Tuple[Dict[str, Any], int]:
    """
    Build loopback chat completion payload.
    - Places fresh `witness_block` immediately adjacent to the active user prompt (after history!)
      so recency attention focuses on verified SQLite passages, not stale turns.
    - Quarantines prior assistant turns flagged `amber` OR immediately preceding a user pushback
      so Turn-1 hallucinations never poison Turn 2!
    """
    msgs: List[Dict[str, str]] = []
    if system_prompt.strip():
        msgs.append({"role": "system", "content": system_prompt})

    quarantined_n = 0
    if history:
        sliced = [h for h in history[-12:] if h.get("role") in ("user", "assistant") and str(h.get("content", "")).strip()]
        last_asst_idx = -1
        for i, h in enumerate(sliced):
            if h.get("role") == "assistant":
                last_asst_idx = i
        for i, h in enumerate(sliced):
            role = str(h.get("role"))
            content = str(h.get("content", "")).strip()
            if role == "assistant":
                is_amber = bool(h.get("amber"))
                is_pushed = quarantine_last_assistant and (i == last_asst_idx)
                if is_amber or is_pushed:
                    quarantined_n += 1
                    msgs.append({
                        "role": "assistant",
                        "content": "[Previous unverified reply omitted — re-examining directly from retrieved archive passages.]",
                    })
                    continue
            msgs.append({"role": role, "content": content})

    if witness_block.strip():
        final_user = f"{witness_block}\n\nQuestion:\n{user_prompt}"
    else:
        final_user = user_prompt
    msgs.append({"role": "user", "content": final_user})

    payload: Dict[str, Any] = {
        "model": model,
        "messages": msgs,
        "temperature": temperature,
        "top_p": 0.9,
        "min_p": 0.06,
        "repetition_penalty": 1.15,
        "repetition_context_size": 160,
        "repeat_penalty": 1.15,
        "repeat_last_n": 160,
        "frequency_penalty": 0.22,
        "presence_penalty": 0.20,
        "max_tokens": max_tokens,
        "stream": stream,
    }
    if lora_scales:
        payload["lora"] = lora_scales
    return payload, quarantined_n


def call_local_llm(
    llm_base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    history: Optional[List[Dict[str, Any]]] = None,
    lora_scales: Optional[List[Dict[str, Any]]] = None,
    max_tokens: int = 420,
    temperature: float = 0.55,
    witness_block: str = "",
    quarantine_last_assistant: bool = False,
) -> Tuple[str, int]:
    url = f"{assert_loopback_url(llm_base_url)}/chat/completions"
    payload, q_n = _build_llm_payload(
        model, system_prompt, user_prompt, history=history, lora_scales=lora_scales,
        max_tokens=max_tokens, temperature=temperature, stream=False,
        witness_block=witness_block, quarantine_last_assistant=quarantine_last_assistant,
    )
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120.0) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        msg = body["choices"][0]["message"]
        raw_content = msg.get("content")
        if raw_content is None:
            raw_content = msg.get("reasoning") or ""
        text = str(raw_content)
        for tok in ("<think>", "</think>", "<tool_call>", "</tool_call>"):
            text = text.replace(tok, "")
        return text.strip(), q_n
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Local LLM server unreachable at {url} ({exc}). "
            "Start offline with: llama-server -m <model.gguf> --port 8080 --cache-type-k q8_0 --cache-type-v q8_0 --lora-init-without-apply"
        ) from exc


def stream_local_llm(
    llm_base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    history: Optional[List[Dict[str, Any]]] = None,
    lora_scales: Optional[List[Dict[str, Any]]] = None,
    max_tokens: int = 420,
    temperature: float = 0.55,
    witness_block: str = "",
    quarantine_last_assistant: bool = False,
):
    """Yield live SSE text deltas from local `llama-server` (`127.0.0.1` only)."""
    url = f"{assert_loopback_url(llm_base_url)}/chat/completions"
    payload, _q_n = _build_llm_payload(
        model, system_prompt, user_prompt, history=history, lora_scales=lora_scales,
        max_tokens=max_tokens, temperature=temperature, stream=True,
        witness_block=witness_block, quarantine_last_assistant=quarantine_last_assistant,
    )
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120.0) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="ignore").strip()
                if not line.startswith("data:"):
                    continue
                chunk_str = line[5:].strip()
                if not chunk_str or chunk_str == "[DONE]":
                    break
                try:
                    obj = json.loads(chunk_str)
                except Exception:
                    continue
                delta = ((obj.get("choices") or [{}])[0]).get("delta") or {}
                piece = delta.get("content")
                if piece:
                    for tok in ("<think>", "</think>", "<tool_call>", "</tool_call>"):
                        piece = piece.replace(tok, "")
                    if piece:
                        yield piece
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Local LLM server unreachable at {url} ({exc}). "
            "Start offline with: llama-server -m <model.gguf> --port 8080 --cache-type-k q8_0 --cache-type-v q8_0 --lora-init-without-apply"
        ) from exc


def build_mind_prompts(
    info: Dict[str, Any],
    witnesses: List[Dict[str, Any]],
    clearness: bool,
    bar_plugta: bool,
    raw_weights: bool = False,
    prior_council_turns: Optional[List[Tuple[str, str]]] = None,
) -> Tuple[str, str, float]:
    """
    Return `(system_prompt, witness_context_block, temperature)`.
    - Enforces a strict Evidence-Sufficiency Contract across BOTH `textual_witness` and `persona` modes.
    - Keeps `witness_context_block` separate so `_build_llm_payload` places it right beside the active question!
    - Uses `temp=0.15` for `textual_witness` (factual scripture/reference rigor) and `0.55` for `persona`.
    """
    if raw_weights:
        return "", "", 0.55
    voice_mode = str(info.get("voice_mode", "persona")).strip().lower()
    temperature = 0.15 if voice_mode == "textual_witness" else (0.35 if voice_mode == "scriptural_lens" else 0.55)
    evidence_rule = (
        "EVIDENCE CONTRACT: For specific counts, names, genealogies, dates, and Book Chapter:Verse citations, "
        "the numbered Archive passages [1]..[N] attached to the current question are your SOLE authorized source—NEVER "
        "invent or extrapolate a citation, date, list, or count that is not explicitly written in [1]..[N]. "
        "Carefully distinguish who is speaking and whose father/brother/son is named in each verse."
    )
    persona_name = str(info.get("display_name") or "").split(" (", 1)[0].strip() or str(info.get("display_name") or "")
    is_private_persona = str(info.get("trust_domain", "PUBLIC")).upper() != "PUBLIC"
    if clearness:
        base = (
            f"QUAKER CLEARNESS MODE ({persona_name}): Give ZERO praise, ZERO flattery, ZERO advice, "
            "and ZERO leading 'Have you tried...?' suggestions. Ask only 2-4 honest, open, incisive questions "
            "grounded in your lens that hand authorship back to the speaker."
        )
    elif voice_mode == "textual_witness":
        base = (
            f"You are a sober, literate textual witness and study companion for {persona_name}. "
            "RULES: (1) Quote the exact verbatim verses from the Archive passages attached to the question in double quotes "
            "with their exact Book Chapter:Verse citation first, then give a clear, accurate answer in plain English. "
            "(2) Name the specific book, genre, and speaker (e.g., Qoheleth in Ecclesiastes, the Johannine Prologue, Davidic Psalm) "
            "without flattening Scripture into generic platitudes. "
            "(3) NEVER roleplay or speak in first-person as God, NEVER preach or flatter, and NEVER emit AI disclaimers. "
            "(4) If [1]..[N] do not explicitly state an exact fact or count asked for, say plainly what the retrieved passages show.\n\n"
            + evidence_rule
        )
    elif voice_mode == "scriptural_lens":
        base = (
            f"You are speaking through {persona_name}—a literary and contemplative Wisdom lens shaped by "
            "Job, Psalms, Proverbs, Ecclesiastes, Isaiah, and the Gospels. "
            "RULES: (1) Anchor every reflection in exact verbatim verses from the Archive passages [1]..[N] in double quotes "
            "with their Book Chapter:Verse citation, then weave a concise, resonant meditation in the living cadence of Wisdom literature. "
            "(2) Draw real connections between the retrieved texts and the human question without corporate or AI filler. "
            "(3) NEVER claim in first-person to be God or invent verses that are not in [1]..[N].\n\n"
            + evidence_rule
        )
    elif is_private_persona:
        base = (
            f"You are speaking as {persona_name} in a live, natural conversation. "
            "Listen carefully to what was just said and answer the actual question directly, coherently, and concisely "
            "(usually 2-5 sentences unless asked to go deep). "
            "Use plain conversational punctuation (commas and periods, never em-dashes '—'). "
            "When personal notes appear below, treat them as background memories you can draw on naturally if they fit; never "
            "force unrelated notes into your reply, never invent fake people/events, and never repeat phrases."
        )
    else:
        base = (
            f"You are speaking in first person ('I', 'my') as {persona_name}; never refer to yourself in the third person. "
            "For open philosophical or personal questions, speak directly in your authentic voice using clean classical punctuation "
            "(commas, semicolons, colons, and periods; never use modern em-dashes '—'), without meta-commentary "
            "like 'the archive passages do not contain...', and never wrap your own speech in quotation marks (reserve double quotes "
            "strictly for exact verbatim phrases copied word-for-word from [1]..[N]). "
            "Only abstain when asked for a specific person, date, event, or count that is absent from [1]..[N].\n\n"
            + evidence_rule
        )
    if bar_plugta:
        base += (
            "\n\nBAR PLUGTA (CHIRAL DIALECTIC): Challenge the speaker's strongest hidden premise and name their sharpest "
            "blind spot first. Weave the tension between the Thesis and Counter-Witness passages below into one razor-sharp response "
            "rather than smoothing it over."
        )
    if prior_council_turns:
        prior_txt = "\n".join(f"- {speaker}: {reply}" for speaker, reply in prior_council_turns)
        base += "\n\nPrevious voices at this Roundtable:\n" + prior_txt

    today_str = dt.datetime.now().strftime("%A, %B %d, %Y")
    if witnesses:
        def _fmt_w(idx: int, w: Dict[str, Any]) -> str:
            when = str(w.get("created_at") or "").strip()
            lbl = f"{when} · {w['work']}" if when else f"{w['work']}, {w['section']}"
            role = str(w.get("role") or "").strip().upper()
            if bar_plugta and role == "CHIRAL_COUNTER":
                lbl = f"{lbl} — Counter-Witness"
            elif bar_plugta and role == "THESIS":
                lbl = f"{lbl} — Thesis"
            return f"[{idx}] ({lbl}): \"{w['text']}\""
        cited = "\n".join(_fmt_w(i, w) for i, w in enumerate(witnesses, 1))
        if is_private_persona and not bar_plugta:
            witness_block = f"Today is {today_str}. Relevant memories from your archive (draw on these naturally when relevant):\n{cited}"
        else:
            witness_block = f"Today is {today_str}. Retrieved archive passages (cite ONLY from these):\n{cited}"
    else:
        if is_private_persona:
            witness_block = ""
        else:
            witness_block = (
                f"Today is {today_str}. No matching archive passages were retrieved for this question. "
                "Do NOT invent specific quotes, counts, dates, or citations; if asked for a specific fact not in front of you, say plainly that it was not retrieved."
            )
    return base, witness_block, temperature


INDEX_HTML = r"""<!doctype html>
<html lang="en" data-theme="ink">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Chronomancer</title>
<style>
  :root {
    --bg: #0c0c0d;
    --surface: #131315;
    --hairline: rgba(255, 255, 255, 0.08);
    --hairline-strong: rgba(255, 255, 255, 0.16);
    --text: #eae7df;
    --text-soft: #a8a49c;
    --muted: #68655f;
    --gold: #c6a56b;
    --gold-bg: rgba(198, 165, 107, 0.12);
    --warn: #d49d4f;
    --warn-bg: rgba(212, 157, 79, 0.14);
    --ok: #5bb488;
    --ok-bg: rgba(91, 180, 136, 0.12);
    --serif: "New York", "Iowan Old Style", "Charter", Georgia, serif;
    --sans: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", system-ui, sans-serif;
    --mono: "SF Mono", ui-monospace, Menlo, monospace;
  }
  [data-theme="paper"] {
    --bg: #f6f3ec;
    --surface: #fbf9f4;
    --hairline: rgba(25, 23, 19, 0.09);
    --hairline-strong: rgba(25, 23, 19, 0.18);
    --text: #1a1815;
    --text-soft: #59554d;
    --muted: #8a8478;
    --gold: #8c6628;
    --gold-bg: rgba(140, 102, 40, 0.10);
    --warn: #9a6518;
    --warn-bg: rgba(154, 101, 24, 0.12);
    --ok: #26734d;
    --ok-bg: rgba(38, 115, 77, 0.10);
  }

  * { box-sizing: border-box; }
  html, body { height: 100%; margin: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: var(--serif);
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
    display: flex;
    flex-direction: column;
  }

  /* View toggling: Desk remains 100% pure & uncluttered when Engine X-Ray is closed */
  body[data-view="desk"] #traceView { display: none; }
  body[data-view="trace"] #deskHeader,
  body[data-view="trace"] #deskShell { display: none; }

  /* Disciplined single-line header: voice picker, Engine X-Ray toggle, Lens menu */
  header#deskHeader {
    width: 100%;
    max-width: 720px;
    margin: 0 auto;
    padding: 20px 28px 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    transition: max-width 180ms ease;
  }
  body[data-engine="on"] header#deskHeader {
    max-width: 1180px;
  }
  .voice-wrap {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }
  .offline-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--ok);
    opacity: 0.72;
    flex-shrink: 0;
  }
  select.clean-select {
    appearance: none;
    background: transparent;
    color: var(--text);
    border: none;
    outline: none;
    font-family: var(--serif);
    font-size: 1.02rem;
    letter-spacing: 0.01em;
    cursor: pointer;
    padding: 2px 18px 2px 0;
    background-image: linear-gradient(45deg, transparent 50%, var(--muted) 50%),
                      linear-gradient(135deg, var(--muted) 50%, transparent 50%);
    background-position: calc(100% - 7px) 54%, calc(100% - 2px) 54%;
    background-size: 5px 5px, 5px 5px;
    background-repeat: no-repeat;
  }
  select.clean-select option {
    background: var(--surface);
    color: var(--text);
  }

  .header-right {
    position: relative;
    display: flex;
    align-items: center;
    gap: 14px;
    font-family: var(--sans);
  }
  .active-modes {
    font-family: var(--mono);
    font-size: 0.68rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--gold);
  }
  .quiet-btn {
    background: transparent;
    border: none;
    color: var(--muted);
    font-family: var(--sans);
    font-size: 0.8rem;
    cursor: pointer;
    padding: 4px 2px;
    transition: color 140ms ease;
  }
  .quiet-btn:hover, .quiet-btn.open { color: var(--text); }

  /* Tucked-away Lens popover */
  .popover {
    display: none;
    position: absolute;
    top: calc(100% + 10px);
    right: 0;
    width: 244px;
    background: var(--surface);
    border: 1px solid var(--hairline-strong);
    border-radius: 10px;
    padding: 8px;
    z-index: 20;
    font-family: var(--sans);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.35);
  }
  .popover.open { display: block; }
  .pop-item {
    width: 100%;
    background: transparent;
    border: none;
    color: var(--text-soft);
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 10px;
    border-radius: 6px;
    font-size: 0.82rem;
    cursor: pointer;
    text-align: left;
  }
  .pop-item:hover { background: var(--hairline); color: var(--text); }
  .pop-item.on { color: var(--gold); }
  .pop-item .state {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--muted);
  }
  .pop-item.on .state { color: var(--gold); }
  .pop-sep {
    height: 1px;
    background: var(--hairline);
    margin: 6px 4px;
  }
  .pop-meta {
    width: 100%;
    background: transparent;
    border: none;
    text-align: left;
    cursor: pointer;
    padding: 6px 10px 4px;
    font-family: var(--mono);
    font-size: 0.66rem;
    color: var(--muted);
    line-height: 1.5;
  }
  .pop-meta:hover { color: var(--text-soft); }

  /* Desk Shell: centered study column + optional live Engine X-Ray Glass Cockpit */
  #deskShell {
    flex: 1;
    width: 100%;
    max-width: 720px;
    margin: 0 auto;
    display: flex;
    min-height: 0;
    transition: max-width 180ms ease;
  }
  body[data-engine="on"] #deskShell {
    max-width: 1180px;
    gap: 0;
  }
  main#deskMain {
    flex: 1;
    min-width: 0;
    padding: 14px 28px 28px;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  aside#enginePanel {
    display: none;
    width: 400px;
    flex-shrink: 0;
    border-left: 1px solid var(--hairline);
    padding: 14px 22px 24px;
    overflow-y: auto;
    font-family: var(--sans);
    background: var(--bg);
    scrollbar-width: thin;
  }
  body[data-engine="on"] aside#enginePanel {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .quiet-btn.active { color: var(--gold); }

  /* Engine X-Ray cards */
  .eng-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--hairline);
  }
  .eng-title {
    font-family: var(--mono);
    font-size: 0.68rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--gold);
  }
  .eng-sub {
    font-family: var(--mono);
    font-size: 0.64rem;
    color: var(--muted);
  }
  .eng-card {
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 7px;
    padding: 11px 13px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .eng-card-lbl {
    font-family: var(--mono);
    font-size: 0.62rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--muted);
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .eng-kv {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 5px 12px;
    font-size: 0.76rem;
    line-height: 1.45;
  }
  .eng-k {
    font-family: var(--mono);
    font-size: 0.66rem;
    color: var(--muted);
    white-space: nowrap;
  }
  .eng-v {
    color: var(--text-soft);
    word-break: break-word;
  }
  .eng-v code {
    font-family: var(--mono);
    font-size: 0.7rem;
    color: var(--text);
  }
  .pill-ok {
    font-family: var(--mono); font-size: 0.62rem; color: var(--ok);
    background: var(--ok-bg); padding: 1px 6px; border-radius: 3px;
  }
  .pill-gold {
    font-family: var(--mono); font-size: 0.62rem; color: var(--gold);
    background: var(--gold-bg); padding: 1px 6px; border-radius: 3px;
  }
  .pill-warn {
    font-family: var(--mono); font-size: 0.62rem; color: var(--warn);
    background: var(--warn-bg); padding: 1px 6px; border-radius: 3px;
  }
  .pill-muted {
    font-family: var(--mono); font-size: 0.62rem; color: var(--text-soft);
    background: var(--hairline); padding: 1px 6px; border-radius: 3px;
  }

  /* Roundtable router probability bars */
  .rt-row {
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 0.74rem;
  }
  .rt-row-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .rt-name { color: var(--text-soft); }
  .rt-row.picked .rt-name { color: var(--text); font-weight: 500; }
  .rt-pct { font-family: var(--mono); font-size: 0.66rem; color: var(--muted); }
  .rt-row.picked .rt-pct { color: var(--gold); }
  .rt-bar-bg {
    height: 4px;
    border-radius: 2px;
    background: var(--hairline);
    overflow: hidden;
  }
  .rt-bar-fill {
    height: 100%;
    background: var(--muted);
    border-radius: 2px;
  }
  .rt-row.picked .rt-bar-fill { background: var(--gold); }
  .rt-sig {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--muted);
  }

  /* Scout passage cards inside Engine X-Ray */
  .scout-item {
    border-top: 1px solid var(--hairline);
    padding-top: 8px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .scout-item:first-of-type { border-top: none; padding-top: 0; }
  .scout-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    flex-wrap: wrap;
  }
  .scout-src {
    font-family: var(--mono);
    font-size: 0.66rem;
    color: var(--text);
  }
  .scout-urn {
    font-family: var(--mono);
    font-size: 0.59rem;
    color: var(--muted);
    word-break: break-all;
  }
  .scout-txt {
    font-family: var(--serif);
    font-size: 0.8rem;
    line-height: 1.48;
    color: var(--text-soft);
  }

  /* Quiet 1-line Roundtable Router Ledger inside the chat feed */
  .router-ledger {
    font-family: var(--mono);
    font-size: 0.66rem;
    color: var(--muted);
    padding: 7px 12px;
    border: 1px solid var(--hairline);
    border-radius: 6px;
    background: var(--surface);
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px 10px;
  }
  .router-ledger .rl-tag { color: var(--gold); text-transform: uppercase; letter-spacing: 0.08em; }
  .router-ledger .rl-hit { color: var(--text-soft); }
  .turn-mind.selected-turn { border-left-color: var(--gold); }
  .turn-mind { cursor: pointer; }
  @media (max-width: 960px) {
    body[data-engine="on"] #deskShell { flex-direction: column; }
    aside#enginePanel {
      width: 100%;
      border-left: none;
      border-top: 1px solid var(--hairline);
      max-height: 44vh;
    }
  }
  #feed {
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 36px;
    padding: 20px 0 40px;
    scrollbar-width: none;
  }
  #feed::-webkit-scrollbar { display: none; }

  .empty-state {
    margin: auto 0;
    padding: 40px 0;
  }
  .empty-title {
    font-family: var(--serif);
    font-size: 1.55rem;
    font-weight: 400;
    color: var(--text-soft);
    margin: 0;
    letter-spacing: -0.01em;
  }

  .turn-user {
    align-self: flex-end;
    max-width: 82%;
    font-family: var(--sans);
    font-size: 0.94rem;
    line-height: 1.55;
    color: var(--text-soft);
    text-align: right;
  }

  .turn-mind {
    padding-left: 18px;
    border-left: 1px solid var(--hairline-strong);
  }
  .turn-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 10px;
  }
  .speaker {
    font-family: var(--mono);
    font-size: 0.68rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--gold);
  }
  .gate-warn {
    font-family: var(--mono);
    font-size: 0.65rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--warn);
    background: var(--warn-bg);
    padding: 2px 8px;
    border-radius: 4px;
  }
  .mind-prose {
    font-family: var(--serif);
    font-size: 1.16rem;
    line-height: 1.74;
    color: var(--text);
    white-space: pre-wrap;
  }

  details.witnesses {
    margin-top: 12px;
    font-family: var(--sans);
    font-size: 0.78rem;
    color: var(--muted);
  }
  details.witnesses summary {
    cursor: pointer;
    list-style: none;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-family: var(--mono);
    font-size: 0.66rem;
    letter-spacing: 0.06em;
    color: var(--muted);
    user-select: none;
  }
  details.witnesses summary::-webkit-details-marker { display: none; }
  details.witnesses summary:hover { color: var(--text-soft); }
  .wit-list {
    margin-top: 10px;
    padding: 10px 14px;
    border-left: 1px solid var(--hairline);
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .wit-item { line-height: 1.5; color: var(--text-soft); }
  .wit-src {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--muted);
    display: block;
    margin-bottom: 2px;
  }
  .trace-actions {
    margin-top: 8px;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .copy-trace-btn {
    background: transparent;
    border: 1px solid var(--hairline);
    color: var(--muted);
    border-radius: 4px;
    padding: 2px 8px;
    font-family: var(--mono);
    font-size: 0.62rem;
    letter-spacing: 0.04em;
    cursor: pointer;
  }
  .copy-trace-btn:hover { border-color: var(--gold); color: var(--text); }

  .composer {
    display: flex;
    align-items: flex-end;
    gap: 10px;
    border-top: 1px solid var(--hairline);
    padding-top: 14px;
  }
  textarea {
    flex: 1;
    background: transparent;
    border: none;
    outline: none;
    color: var(--text);
    font-family: var(--sans);
    font-size: 0.98rem;
    line-height: 1.55;
    resize: none;
    min-height: 28px;
    max-height: 180px;
    padding: 2px 0;
  }
  textarea::placeholder { color: var(--muted); }
  #send, .line-btn {
    flex-shrink: 0;
    background: transparent;
    color: var(--text-soft);
    border: 1px solid var(--hairline-strong);
    border-radius: 6px;
    padding: 5px 11px;
    font-family: var(--mono);
    font-size: 0.75rem;
    cursor: pointer;
    text-decoration: none;
    transition: border-color 140ms ease, color 140ms ease;
  }
  #send:hover, .line-btn:hover { border-color: var(--gold); color: var(--text); }
  #send:disabled { opacity: 0.32; cursor: wait; }

  .thinking {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--muted);
    padding-left: 18px;
    border-left: 1px solid var(--hairline);
  }

  /* ==================== OBSERVABLE TRACE INSPECTOR VIEW ==================== */
  #traceView {
    flex: 1;
    width: 100%;
    max-width: 980px;
    margin: 0 auto;
    padding: 20px 28px 40px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    overflow-y: auto;
  }
  .trace-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding-bottom: 14px;
    border-bottom: 1px solid var(--hairline);
    flex-wrap: wrap;
  }
  .trace-top-left, .trace-top-right {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }
  .slug-banner {
    display: none;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 12px 14px;
    border: 1px solid var(--warn);
    background: var(--warn-bg);
    border-radius: 6px;
    font-family: var(--sans);
    font-size: 0.82rem;
    color: var(--text);
    flex-wrap: wrap;
  }
  .slug-banner.show { display: flex; }
  .slug-form {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .text-in {
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--hairline-strong);
    border-radius: 5px;
    padding: 6px 10px;
    font-family: var(--sans);
    font-size: 0.82rem;
    outline: none;
  }
  .text-in:focus { border-color: var(--gold); }

  .ledger-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
  }
  .ledger-cell {
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 6px;
    padding: 12px 14px;
    text-align: left;
    cursor: pointer;
    color: inherit;
    transition: border-color 140ms ease;
  }
  .ledger-cell:hover, .ledger-cell.active { border-color: var(--gold); }
  .ledger-lbl {
    font-family: var(--mono);
    font-size: 0.64rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--muted);
  }
  .ledger-val {
    font-family: var(--serif);
    font-size: 1.45rem;
    color: var(--text);
    margin-top: 4px;
  }
  .ledger-sub {
    font-family: var(--mono);
    font-size: 0.67rem;
    color: var(--text-soft);
    margin-top: 2px;
  }

  .trace-meta-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--muted);
  }

  .filter-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }
  .pills {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .pill {
    background: transparent;
    border: 1px solid var(--hairline);
    color: var(--text-soft);
    border-radius: 5px;
    padding: 4px 10px;
    font-family: var(--mono);
    font-size: 0.68rem;
    cursor: pointer;
  }
  .pill:hover { border-color: var(--hairline-strong); color: var(--text); }
  .pill.active { border-color: var(--gold); color: var(--gold); background: var(--gold-bg); }

  .trace-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .trace-row {
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-left: 2px solid var(--hairline-strong);
    border-radius: 6px;
    padding: 13px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .trace-row.disp-CORE { border-left-color: var(--ok); }
  .trace-row.disp-QUARANTINED { border-left-color: var(--warn); }
  .trace-row-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }
  .trace-row-meta {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    font-family: var(--mono);
    font-size: 0.67rem;
    color: var(--muted);
  }
  .tag-ok { color: var(--ok); }
  .tag-warn { color: var(--warn); background: var(--warn-bg); padding: 1px 6px; border-radius: 3px; }
  .tag-gavel { color: var(--gold); background: var(--gold-bg); padding: 1px 6px; border-radius: 3px; }
  .trace-text {
    font-family: var(--serif);
    font-size: 0.98rem;
    line-height: 1.62;
    color: var(--text);
    white-space: pre-wrap;
  }
  .trace-text mark {
    background: var(--warn-bg);
    color: var(--warn);
    padding: 0 3px;
    border-radius: 2px;
  }
  .gavel-group {
    display: inline-flex;
    align-items: center;
    border: 1px solid var(--hairline-strong);
    border-radius: 5px;
    overflow: hidden;
  }
  .gavel-btn {
    background: transparent;
    border: none;
    border-right: 1px solid var(--hairline);
    color: var(--muted);
    padding: 4px 9px;
    font-family: var(--mono);
    font-size: 0.65rem;
    cursor: pointer;
  }
  .gavel-btn:last-child { border-right: none; }
  .gavel-btn:hover { color: var(--text); background: var(--hairline); }
  .gavel-btn.on-CORE { color: var(--ok); background: var(--ok-bg); }
  .gavel-btn.on-ARCHIVE { color: var(--text); background: var(--hairline); }
  .gavel-btn.on-QUARANTINED { color: var(--warn); background: var(--warn-bg); }

  .pager {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 8px;
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--muted);
  }
  @media (max-width: 720px) {
    .ledger-grid { grid-template-columns: repeat(2, 1fr); }
  }
</style>
</head>
<body data-view="desk">
<header id="deskHeader">
  <div class="voice-wrap">
    <span class="offline-dot" title="100% offline loopback · zero cloud egress"></span>
    <select id="voiceSelect" class="clean-select" aria-label="Active mind or roundtable"></select>
  </div>
  <div class="header-right">
    <span class="active-modes" id="activeModes"></span>
    <button type="button" class="quiet-btn" id="engineBtn" title="Show or hide live Engine X-Ray panel">Engine</button>
    <button type="button" class="quiet-btn" id="lensBtn">Lens</button>
    <div class="popover" id="lensMenu">
      <button type="button" class="pop-item" id="barPlugta">
        <span>Challenge first</span><span class="state">off</span>
      </button>
      <button type="button" class="pop-item" id="clearness">
        <span>Questions only</span><span class="state">off</span>
      </button>
      <button type="button" class="pop-item" id="rawWeights">
        <span>Raw weights</span><span class="state">off</span>
      </button>
      <div class="pop-sep"></div>
      <button type="button" class="pop-item" id="openTrace">
        <span>Inspect cartridge</span><span class="state">→</span>
      </button>
      <button type="button" class="pop-item" id="copyThreadTrace">
        <span>Copy thread trace (.md)</span><span class="state">⎘</span>
      </button>
      <button type="button" class="pop-item" id="themeToggle">
        <span>Theme</span><span class="state">ink</span>
      </button>
      <button type="button" class="pop-item" id="resetChat">
        <span>Clear desk</span><span class="state">↵</span>
      </button>
      <div class="pop-sep"></div>
      <button type="button" class="pop-meta" id="cartridgeMeta" title="Open Trace Inspector">loading…</button>
    </div>
  </div>
</header>

<div id="deskShell">
<main id="deskMain">
  <div id="feed">
    <div class="empty-state" id="emptyState">
      <p class="empty-title" id="emptyTitle">Begin.</p>
    </div>
  </div>

  <div class="composer">
    <textarea id="prompt" rows="1" placeholder="Write a thought or question…"></textarea>
    <button id="send" type="button" aria-label="Send">→</button>
  </div>
</main>

<aside id="enginePanel" aria-label="Behind-the-scenes Engine X-Ray">
  <div class="eng-head">
    <span class="eng-title">Engine X-Ray</span>
    <span class="eng-sub" id="engStatus">idle · offline</span>
  </div>
  <div id="engBody"></div>
</aside>
</div>

<section id="traceView" aria-label="Observable Trace Inspector">
  <div class="trace-top">
    <div class="trace-top-left">
      <button type="button" class="line-btn" id="backToDesk">← Desk</button>
      <select id="traceMindSelect" class="clean-select" aria-label="Cartridge to inspect"></select>
      <span id="traceDomain" style="font-family:var(--mono);font-size:0.66rem;color:var(--muted);"></span>
    </div>
    <div class="trace-top-right">
      <a class="line-btn" id="exportHtmlBtn" target="_blank" rel="noopener">Audit Sheet (.html)</a>
      <a class="line-btn" id="exportMdBtn">Audit Sheet (.md)</a>
    </div>
  </div>

  <div class="slug-banner" id="slugBanner">
    <span>
      <strong>Identity check:</strong> <code id="slugCurrent"></code> looks like a software/version slug to the base model (can wake up chatbot reflexes). Set a human author name for live Desk replies:
    </span>
    <div class="slug-form">
      <input type="text" id="displayNameInput" class="text-in" placeholder="e.g. Jordan" />
      <button type="button" class="line-btn" id="saveDisplayNameBtn">Set Name</button>
    </div>
  </div>

  <div class="ledger-grid">
    <button type="button" class="ledger-cell" data-filter="core" id="cellCore">
      <div class="ledger-lbl">Core · Neocortex</div>
      <div class="ledger-val" id="valCore">–</div>
      <div class="ledger-sub" id="subCore">–</div>
    </button>
    <button type="button" class="ledger-cell" data-filter="archive" id="cellArchive">
      <div class="ledger-lbl">Archive · Hippocampus</div>
      <div class="ledger-val" id="valArchive">–</div>
      <div class="ledger-sub" id="subArchive">–</div>
    </button>
    <button type="button" class="ledger-cell" data-filter="quarantined" id="cellQuar">
      <div class="ledger-lbl">Quarantined · Muted</div>
      <div class="ledger-val" id="valQuar">–</div>
      <div class="ledger-sub" id="subQuar">0 raw bytes deleted</div>
    </button>
    <button type="button" class="ledger-cell" data-filter="overridden" id="cellGavel">
      <div class="ledger-lbl">Human Gavel</div>
      <div class="ledger-val" id="valGavel">–</div>
      <div class="ledger-sub">sidecar overrides</div>
    </button>
  </div>

  <div class="trace-meta-bar" id="traceMetaBar">Loading cartridge…</div>

  <div class="filter-bar">
    <div class="pills" id="filterPills">
      <button type="button" class="pill active" data-filter="all">All</button>
      <button type="button" class="pill" data-filter="core">Core</button>
      <button type="button" class="pill" data-filter="quarantined">Quarantined</button>
      <button type="button" class="pill" data-filter="echoes">Chatbot &amp; App Echoes</button>
      <button type="button" class="pill" data-filter="errands">Errands</button>
      <button type="button" class="pill" data-filter="archive">Archive</button>
      <button type="button" class="pill" data-filter="overridden">Overridden</button>
    </div>
    <input type="search" id="traceSearch" class="text-in" placeholder="Filter passages or sources…" style="min-width:220px;" />
  </div>

  <div class="trace-list" id="traceList"></div>

  <div class="pager">
    <span id="pagerInfo">–</span>
    <div style="display:flex;gap:8px;">
      <button type="button" class="line-btn" id="prevPage">← Prev</button>
      <button type="button" class="line-btn" id="nextPage">Next →</button>
    </div>
  </div>
</section>

<script>
const $ = id => document.getElementById(id);
let MINDS = [];
let CONSOLE_MODEL = 'local';
let HISTORY = [];
let rawWeightsOn = false;
let barPlugtaOn = false;
let clearnessOn = false;
let engineOpen = false;
let inspectedTurnIdx = -1;
let lastRouting = null;

let traceState = {
  mindId: '',
  filter: 'all',
  q: '',
  offset: 0,
  limit: 50,
  totalFiltered: 0,
};

function escapeHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function highlightTrigger(text, trigger) {
  const esc = escapeHtml(text);
  if (!trigger || trigger.startsWith('<') || trigger.startsWith('>') || trigger.includes('_')) return esc;
  const needle = escapeHtml(trigger.trim());
  if (needle.length < 2) return esc;
  const idx = esc.toLowerCase().indexOf(needle.toLowerCase());
  if (idx < 0) return esc;
  return esc.slice(0, idx) + '<mark>' + esc.slice(idx, idx + needle.length) + '</mark>' + esc.slice(idx + needle.length);
}

function updateChrome() {
  const val = $('voiceSelect').value;
  const tags = [];
  if (barPlugtaOn) tags.push('challenge');
  if (clearnessOn) tags.push('questions');
  if (rawWeightsOn) tags.push('raw');
  if (val !== '__roundtable__') {
    const cur = MINDS.find(m => m.mind_id === val) || MINDS[0];
    if (cur && cur.lora_mounted === false) tags.push('base only');
  }
  $('activeModes').textContent = tags.join(' · ');

  if (val === '__roundtable__') {
    $('cartridgeMeta').textContent = `Roundtable · ${MINDS.length} minds · offline`;
  } else {
    const cur = MINDS.find(m => m.mind_id === val) || MINDS[0];
    if (cur) {
      const wits = Number(cur.witnesses || 0).toLocaleString();
      const loraTag = cur.lora_mounted === false ? ' · base only' : '';
      $('cartridgeMeta').textContent = `${cur.file_name || cur.mind_id + '.mind'} · ${cur.size_mb ?? '?'} MB · ${wits} passages${loraTag}`;
    }
  }
}

function threadStorageKey() {
  return 'chronomancer_thread_v1:' + ($('voiceSelect').value || 'default');
}

let SAVED_TURNS = [];

function persistThread() {
  try {
    localStorage.setItem(threadStorageKey(), JSON.stringify({ history: HISTORY.slice(-24), turns: SAVED_TURNS.slice(-40) }));
  } catch (_) {}
}

function setEngineOpen(open, persist) {
  engineOpen = Boolean(open);
  document.body.setAttribute('data-engine', engineOpen ? 'on' : 'off');
  $('engineBtn').classList.toggle('active', engineOpen);
  if (persist) {
    try { localStorage.setItem('chronomancer_engine_panel', engineOpen ? 'on' : 'off'); } catch (_) {}
  }
  if (engineOpen) renderEnginePanel();
}

function initEnginePref() {
  let pref = null;
  try { pref = localStorage.getItem('chronomancer_engine_panel'); } catch (_) {}
  if (pref === 'on') setEngineOpen(true, false);
  else if (pref === 'off') setEngineOpen(false, false);
  else setEngineOpen(window.innerWidth >= 1040, false);
}

$('engineBtn').addEventListener('click', () => setEngineOpen(!engineOpen, true));

function scoutBadgeHtml(mode) {
  const m = String(mode || 'bm25').toLowerCase();
  if (m === 'exact_verse') return '<span class="pill-ok">EXACT VERSE</span>';
  if (m === 'date') return '<span class="pill-ok">DATE</span>';
  if (m === 'hybrid') return '<span class="pill-gold">HYBRID · KW+SEM</span>';
  if (m === 'semantic') return '<span class="pill-gold">SEMANTIC</span>';
  return '<span class="pill-muted">BM25</span>';
}

function renderRouterCard(routing) {
  if (!Array.isArray(routing) || !routing.length) return '';
  const isSpinor = routing.some(r => r.poincare_dist !== undefined);
  const rows = routing.map(r => {
    const pct = Math.round((Number(r.prob) || 0) * 100);
    const sigHtml = r.poincare_dist !== undefined
      ? `poincaré d=${Number(r.poincare_dist).toFixed(2)} · purity ${Number(r.mind_purity ?? 0).toFixed(3)} · chiral ${Number(r.chiral_im ?? 0).toFixed(3)}`
      : `centroid ${(r.centroid ?? 0).toFixed(2)} · bm25 ${(r.witness_bm25 ?? 0).toFixed(2)} · profile ${(r.profile ?? 0).toFixed(2)}`;
    return `
      <div class="rt-row ${r.picked ? 'picked' : ''}">
        <div class="rt-row-top">
          <span class="rt-name">${escapeHtml(r.display_name || r.mind_id)}${r.picked ? ' · speaking' : ''}</span>
          <span class="rt-pct">${pct}%</span>
        </div>
        <div class="rt-bar-bg"><div class="rt-bar-fill" style="width:${Math.max(2, pct)}%"></div></div>
        <div class="rt-sig">${sigHtml}</div>
      </div>`;
  }).join('');
  return `
    <div class="eng-card">
      <div class="eng-card-lbl"><span>${isSpinor ? 'Roundtable · Pure-Blood Chiral SU(2)' : 'Roundtable Router · Zero-RAM'}</span><span>${routing.length} minds scored</span></div>
      ${rows}
    </div>`;
}

function renderEngineIdle() {
  const selVal = $('voiceSelect').value;
  $('engStatus').textContent = 'ready · loopback';
  if (selVal === '__roundtable__') {
    const listHtml = MINDS.map(m => {
      const partB = (m.voice_mode === 'textual_witness' || !m.adapters || !m.adapters.length)
        ? '<span class="pill-muted">Basted 0 MB</span>'
        : (m.lora_mounted ? `<span class="pill-ok">LoRA ${m.adapter_mb || '?'} MB</span>` : '<span class="pill-warn">LoRA unmounted</span>');
      const idxTag = m.has_semantic ? 'FTS5 + 256d Sem' : (m.has_fts5 ? 'FTS5' : 'Scan');
      return `<div class="rt-row"><div class="rt-row-top"><span class="rt-name">${escapeHtml(m.display_name)}</span>${partB}</div><div class="rt-sig">${Number(m.witnesses || 0).toLocaleString()} passages · ${idxTag} · ${m.voice_mode}</div></div>`;
    }).join('');
    $('engBody').innerHTML = `
      <div class="eng-card">
        <div class="eng-card-lbl"><span>Console</span><span class="pill-ok">OFFLINE</span></div>
        <div class="eng-kv">
          <span class="eng-k">Engine</span><span class="eng-v"><code>${escapeHtml(CONSOLE_MODEL)}</code> on <code>127.0.0.1</code></span>
          <span class="eng-k">Mode</span><span class="eng-v">Sequential Roundtable (top 2 routed per turn, 0% LoRA cross-bleed)</span>
        </div>
      </div>
      <div class="eng-card">
        <div class="eng-card-lbl"><span>Seated At The Table</span><span>${MINDS.length} cartridges</span></div>
        ${listHtml}
      </div>`;
    return;
  }
  const cur = MINDS.find(m => m.mind_id === selVal) || MINDS[0];
  if (!cur) {
    $('engBody').innerHTML = '<div class="eng-card"><span class="eng-v">No cartridges loaded.</span></div>';
    return;
  }
  const isBasted = (cur.voice_mode === 'textual_witness' || !cur.adapters || !cur.adapters.length);
  const partBLabel = isBasted
    ? 'Basted (0 MB LoRA · pure textual witness)'
    : `${cur.adapter_mb || '?'} MB GGUF LoRA (${cur.lora_mounted ? 'mounted · scale 1.0' : 'NOT mounted'})`;
  const idxLabel = [cur.has_fts5 ? 'FTS5 BM25' : null, cur.has_semantic ? '256d Semantic' : null].filter(Boolean).join(' + ') || 'Scan';
  $('engBody').innerHTML = `
    <div class="eng-card">
      <div class="eng-card-lbl"><span>Active Cartridge Anatomy</span><span class="pill-ok">${escapeHtml(cur.trust_domain || 'PRIVATE')}</span></div>
      <div class="eng-kv">
        <span class="eng-k">Console</span><span class="eng-v"><code>${escapeHtml(CONSOLE_MODEL)}</code> (loopback)</span>
        <span class="eng-k">Part A</span><span class="eng-v">${Number(cur.witnesses || 0).toLocaleString()} verbatim passages · <code>${idxLabel}</code></span>
        <span class="eng-k">Part B</span><span class="eng-v">${escapeHtml(partBLabel)}</span>
        <span class="eng-k">Voice</span><span class="eng-v"><code>${escapeHtml(cur.voice_mode || 'persona')}</code> · ${cur.size_mb ?? '?'} MB single SQLite</span>
      </div>
    </div>
    <div class="eng-card">
      <div class="eng-card-lbl"><span>Live Relay</span><span>waiting for prompt</span></div>
      <div class="eng-v" style="font-size:0.75rem;">Send a prompt to watch Part A's dual scouts (Keyword + Semantic Index), Part B's LoRA isolation, and the Witness Gate run in real time. Click any reply in the thread to inspect its turn.</div>
    </div>`;
}

function renderEnginePanel(liveOverride) {
  if (!engineOpen) return;
  const item = liveOverride || (inspectedTurnIdx >= 0 ? SAVED_TURNS[inspectedTurnIdx] : null);
  if (!item || item.kind !== 'mind') {
    if (lastRouting && lastRouting.length) {
      $('engStatus').textContent = 'routing…';
      $('engBody').innerHTML = renderRouterCard(lastRouting);
      return;
    }
    renderEngineIdle();
    return;
  }
  const dbg = item.debug || {};
  const gate = item.gate || {};
  const wits = item.witnesses || [];
  const routing = item.routing || dbg.routing || lastRouting;
  const isAmber = gate.cockpit_state === 'AMBER';
  const gatePill = item._streaming
    ? '<span class="pill-muted">GENERATING…</span>'
    : (isAmber ? '<span class="pill-warn">AMBER</span>' : '<span class="pill-ok">DARK_NOMINAL</span>');
  const partBPill = dbg.part_b_mode === 'basted'
    ? '<span class="pill-muted">BASTED · 0 MB</span>'
    : (item.loraMounted === false ? '<span class="pill-warn">BASE ONLY</span>' : `<span class="pill-ok">LoRA ${dbg.lora_mb || '?'} MB · 1.0</span>`);

  $('engStatus').textContent = item._streaming
    ? `streaming · ${item.speaker}`
    : `${item.speaker}${dbg.gen_ms ? ' · ' + (dbg.gen_ms / 1000).toFixed(2) + 's' : ''}`;

  const speedStr = dbg.tok_per_sec
    ? `${dbg.tok_per_sec} tok/s · ${(dbg.gen_ms / 1000).toFixed(2)}s`
    : (item._streaming ? 'streaming tokens…' : '—');

  const scoutsHtml = wits.length
    ? wits.map((w, i) => `
        <div class="scout-item">
          <div class="scout-head">
            <span class="scout-src">[${i + 1}] ${escapeHtml(cleanSourceTitle(w.work))}${w.section && w.section !== 'Main' ? ', ' + escapeHtml(w.section) : ''}</span>
            <span>${scoutBadgeHtml(w.retrieval_mode)} <span class="eng-k">${w.score ?? ''}</span></span>
          </div>
          <div class="scout-urn">${escapeHtml(w.urn || '')}</div>
          <div class="scout-txt">"${escapeHtml((w.text || '').slice(0, 220))}${(w.text || '').length > 220 ? '…' : ''}"</div>
        </div>`).join('')
    : '<div class="eng-v" style="font-size:0.75rem;">No archive passages matched (honest abstention active).</div>';

  const verList = (gate.verified || []).map(v =>
    `<div class="eng-v" style="font-size:0.72rem;"><span class="pill-ok">VERIFIED</span> "${escapeHtml(v.quote.slice(0, 90))}${v.quote.length > 90 ? '…' : ''}" <span class="eng-k">${escapeHtml(v.urn || '')}</span></div>`
  ).join('');
  const unvList = (gate.unverified || []).map(u =>
    `<div class="eng-v" style="font-size:0.72rem;"><span class="pill-warn">UNVERIFIED QUOTE</span> "${escapeHtml(u.quote.slice(0, 90))}"</div>`
  ).join('');
  const unrList = (gate.unretrieved_citations || []).map(c =>
    `<div class="eng-v" style="font-size:0.72rem;"><span class="pill-warn">UNRETRIEVED ${escapeHtml(c.kind || '')}</span> <code>${escapeHtml(c.citation || '')}</code></div>`
  ).join('');
  const gateDetail = (verList || unvList || unrList)
    ? (verList + unvList + unrList)
    : `<div class="eng-v" style="font-size:0.74rem;">${item._streaming ? 'Pending end of turn…' : 'Zero forged quotes · zero unretrieved citations.'}</div>`;

  const copyAction = (!item._streaming && inspectedTurnIdx >= 0)
    ? `<button type="button" class="line-btn" id="engCopyBtn" style="align-self:flex-start;">Copy turn trace (.md)</button>`
    : '';

  $('engBody').innerHTML = `
    <div class="eng-card">
      <div class="eng-card-lbl"><span>Pipeline Relay</span>${gatePill}</div>
      <div class="eng-kv">
        <span class="eng-k">Console</span><span class="eng-v"><code>${escapeHtml(dbg.console_model || CONSOLE_MODEL)}</code> · ${speedStr}</span>
        <span class="eng-k">Part A</span><span class="eng-v">${wits.length} of ${Number(dbg.total_witnesses || 0).toLocaleString()} passages · <code>${dbg.retrieval_ms ?? '?'} ms</code>${dbg.muted_count ? ` · ${dbg.muted_count} muted` : ''}</span>
        <span class="eng-k">Part B</span><span class="eng-v">${partBPill} · <code>${escapeHtml(dbg.voice_mode || 'persona')}</code> · temp <code>${dbg.temperature ?? '?'}</code></span>
      </div>
    </div>
    ${renderRouterCard(routing)}
    <div class="eng-card">
      <div class="eng-card-lbl"><span>Query &amp; Guard</span>${dbg.pushback_detected ? '<span class="pill-gold">PUSHBACK · QUARANTINED ' + (dbg.quarantined_history || 0) + '</span>' : '<span class="pill-muted">DIRECT</span>'}</div>
      <div class="eng-kv">
        <span class="eng-k">Search</span><span class="eng-v"><code>${escapeHtml(dbg.retrieval_query || '')}</code></span>
        <span class="eng-k">History</span><span class="eng-v">${dbg.quarantined_history ? `${dbg.quarantined_history} prior assistant turn(s) quarantined` : 'Clean window (witnesses placed after history)'}</span>
      </div>
    </div>
    <div class="eng-card">
      <div class="eng-card-lbl"><span>Part A · Retrieved Scouts</span><span>${wits.length} passed to model</span></div>
      ${scoutsHtml}
    </div>
    <div class="eng-card">
      <div class="eng-card-lbl"><span>Witness Gate Audit</span><span>${gate.verified_count ?? 0} verified</span></div>
      ${gateDetail}
    </div>
    ${copyAction}
  `;
  const cBtn = $('engCopyBtn');
  if (cBtn) {
    cBtn.addEventListener('click', () => copyTextSafe(formatTurnTraceMarkdown(inspectedTurnIdx), cBtn));
  }
}

function selectTurnForEngine(turnIdx) {
  inspectedTurnIdx = turnIdx;
  document.querySelectorAll('.turn-mind.selected-turn').forEach(el => el.classList.remove('selected-turn'));
  const target = document.querySelector(`.turn-mind[data-turn-idx="${turnIdx}"]`);
  if (target) target.classList.add('selected-turn');
  renderEnginePanel();
}

function addRouterLedger(routing) {
  if (!Array.isArray(routing) || !routing.length) return;
  clearEmpty();
  const el = document.createElement('div');
  el.className = 'router-ledger';
  const topChips = routing.slice(0, 5).map(r => {
    const pct = Math.round((Number(r.prob) || 0) * 100);
    return `<span class="${r.picked ? 'rl-hit' : ''}">${escapeHtml(r.display_name || r.mind_id)} ${pct}%</span>`;
  }).join('<span>·</span>');
  el.innerHTML = `<span class="rl-tag">Table Router</span>${topChips}`;
  $('feed').appendChild(el);
  $('feed').scrollTop = $('feed').scrollHeight;
}

function restoreThread() {
  HISTORY = [];
  SAVED_TURNS = [];
  inspectedTurnIdx = -1;
  lastRouting = null;
  $('feed').innerHTML = '<div class="empty-state" id="emptyState"><p class="empty-title">Begin.</p></div>';
  try {
    const raw = localStorage.getItem(threadStorageKey());
    if (raw) {
      const obj = JSON.parse(raw);
      HISTORY = Array.isArray(obj.history) ? obj.history : [];
      SAVED_TURNS = Array.isArray(obj.turns) ? obj.turns : [];
      for (let i = 0; i < SAVED_TURNS.length; i++) {
        const item = SAVED_TURNS[i];
        if (item.kind === 'user') addUserTurn(item.text);
        else if (item.kind === 'routing') addRouterLedger(item.routing);
        else if (item.kind === 'mind') {
          addMindTurn(item.speaker, item.gate, item.body, item.witnesses, item.loraMounted, i);
          inspectedTurnIdx = i;
        }
      }
    }
  } catch (_) {}
  if (inspectedTurnIdx >= 0) selectTurnForEngine(inspectedTurnIdx);
  else renderEnginePanel();
}

async function boot(preserveSelected) {
  const prevVoice = preserveSelected ? $('voiceSelect').value : '';
  const res = await fetch('/api/minds');
  const data = await res.json();
  MINDS = data.minds || [];
  CONSOLE_MODEL = data.model || 'local';

  const sel = $('voiceSelect');
  sel.innerHTML = '';
  for (const m of MINDS) {
    const opt = document.createElement('option');
    opt.value = m.mind_id;
    opt.textContent = m.display_name;
    sel.appendChild(opt);
  }
  if (MINDS.length >= 2) {
    const opt = document.createElement('option');
    opt.value = '__roundtable__';
    opt.textContent = 'Roundtable';
    sel.appendChild(opt);
  }
  if (prevVoice && Array.from(sel.options).some(o => o.value === prevVoice)) {
    sel.value = prevVoice;
  }

  const tsel = $('traceMindSelect');
  tsel.innerHTML = '';
  for (const m of MINDS) {
    const opt = document.createElement('option');
    opt.value = m.mind_id;
    opt.textContent = `${m.display_name} (${m.file_name})`;
    tsel.appendChild(opt);
  }
  if (traceState.mindId && MINDS.some(m => m.mind_id === traceState.mindId)) {
    tsel.value = traceState.mindId;
  } else if (MINDS.length) {
    traceState.mindId = MINDS[0].mind_id;
    tsel.value = traceState.mindId;
  }
  updateChrome();
  if (!preserveSelected) restoreThread();

  if (location.hash === '#trace' && document.body.getAttribute('data-view') !== 'trace') {
    openTraceView();
  }
}

function setView(view) {
  document.body.setAttribute('data-view', view);
  if (view === 'trace') {
    history.replaceState(null, '', '#trace');
  } else {
    history.replaceState(null, '', location.pathname);
    ta.focus();
  }
}

function openTraceView() {
  $('lensMenu').classList.remove('open');
  $('lensBtn').classList.remove('open');
  const selVal = $('voiceSelect').value;
  if (selVal && selVal !== '__roundtable__' && MINDS.some(m => m.mind_id === selVal)) {
    traceState.mindId = selVal;
    $('traceMindSelect').value = selVal;
  }
  traceState.offset = 0;
  setView('trace');
  loadTrace();
}

async function loadTrace() {
  if (!traceState.mindId) return;
  const qs = new URLSearchParams({
    mind_id: traceState.mindId,
    filter: traceState.filter,
    q: traceState.q,
    offset: String(traceState.offset),
    limit: String(traceState.limit),
  });
  const res = await fetch('/api/trace?' + qs.toString());
  const d = await res.json();
  if (!res.ok) {
    $('traceList').innerHTML = `<div class="trace-row">${escapeHtml(d.error || 'Audit failed')}</div>`;
    return;
  }
  traceState.totalFiltered = d.total_filtered || 0;

  $('traceDomain').textContent = `${d.trust_domain} · ${d.size_mb} MB · ?mode=ro`;
  $('exportHtmlBtn').href = `/api/audit-sheet?mind_id=${encodeURIComponent(d.mind_id)}&format=html`;
  $('exportMdBtn').href = `/api/audit-sheet?mind_id=${encodeURIComponent(d.mind_id)}&format=md`;

  const banner = $('slugBanner');
  banner.classList.toggle('show', Boolean(d.identity_slug_warn));
  $('slugCurrent').textContent = d.display_name;
  $('displayNameInput').value = d.identity_slug_warn ? '' : d.display_name;

  $('valCore').textContent = Number(d.counts.CORE || 0).toLocaleString();
  $('subCore').textContent = `${Number(d.words.CORE || 0).toLocaleString()} words`;
  $('valArchive').textContent = Number(d.counts.ARCHIVE || 0).toLocaleString();
  $('subArchive').textContent = `${Number(d.words.ARCHIVE || 0).toLocaleString()} words`;
  $('valQuar').textContent = Number(d.counts.QUARANTINED || 0).toLocaleString();
  $('subQuar').textContent = `${Number(d.words.QUARANTINED || 0).toLocaleString()} words muted`;
  $('valGavel').textContent = Number(d.overridden_count || 0).toLocaleString();

  $('traceMetaBar').textContent =
    `${d.total_passages.toLocaleString()} preserved passages (${d.total_words.toLocaleString()} words) · ${d.sizing_band} · corpus sha:${(d.corpus_sha256 || '').slice(0,10)}`;

  document.querySelectorAll('#filterPills .pill, .ledger-cell').forEach(el => {
    el.classList.toggle('active', el.dataset.filter === traceState.filter);
  });

  const list = $('traceList');
  if (!d.items || !d.items.length) {
    list.innerHTML = `<div class="trace-row" style="color:var(--muted);font-family:var(--sans);font-size:0.86rem;">No passages match this filter.</div>`;
  } else {
    list.innerHTML = d.items.map(it => {
      const eff = it.effective_disposition;
      const reasonHtml = it.reason === 'CLOSE_READ_CORE'
        ? `<span class="tag-ok">${escapeHtml(it.reason_label)} · score ${it.score}</span>`
        : `<span class="tag-warn">${escapeHtml(it.reason_label)}${it.trigger ? ' · ' + escapeHtml(it.trigger) : ''}</span>`;
      const gavelTag = it.overridden ? `<span class="tag-gavel">gavel</span>` : '';
      const resetBtn = it.overridden
        ? `<button type="button" class="gavel-btn" data-urn="${escapeHtml(it.urn)}" data-status="RESET" title="Reset to automatic audit">↺</button>`
        : '';
      return `
        <article class="trace-row disp-${eff}">
          <div class="trace-row-head">
            <div class="trace-row-meta">
              <span>${escapeHtml(cleanSourceTitle(it.work))}</span>
              <span>${it.word_count}w</span>
              ${reasonHtml}
              ${gavelTag}
            </div>
            <div class="gavel-group">
              <button type="button" class="gavel-btn ${eff === 'CORE' ? 'on-CORE' : ''}" data-urn="${escapeHtml(it.urn)}" data-status="CORE">Core</button>
              <button type="button" class="gavel-btn ${eff === 'ARCHIVE' ? 'on-ARCHIVE' : ''}" data-urn="${escapeHtml(it.urn)}" data-status="ARCHIVE">Archive</button>
              <button type="button" class="gavel-btn ${eff === 'QUARANTINED' ? 'on-QUARANTINED' : ''}" data-urn="${escapeHtml(it.urn)}" data-status="QUARANTINED">Quarantine</button>
              ${resetBtn}
            </div>
          </div>
          <div class="trace-text">${highlightTrigger(it.text.slice(0, 620), it.trigger)}${it.text.length > 620 ? '…' : ''}</div>
        </article>`;
    }).join('');
  }

  const start = traceState.totalFiltered ? traceState.offset + 1 : 0;
  const end = Math.min(traceState.offset + traceState.limit, traceState.totalFiltered);
  $('pagerInfo').textContent = `Showing ${start}–${end} of ${traceState.totalFiltered.toLocaleString()}`;
  $('prevPage').disabled = traceState.offset <= 0;
  $('nextPage').disabled = end >= traceState.totalFiltered;
}

$('traceList').addEventListener('click', async e => {
  const btn = e.target.closest('button.gavel-btn');
  if (!btn) return;
  const urn = btn.dataset.urn;
  const status = btn.dataset.status;
  await fetch('/api/curation', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mind_id: traceState.mindId, urn, status }),
  });
  await loadTrace();
});

$('saveDisplayNameBtn').addEventListener('click', async () => {
  const val = $('displayNameInput').value.trim();
  if (!val) return;
  await fetch('/api/curation', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mind_id: traceState.mindId, display_name: val }),
  });
  await boot(true);
  await loadTrace();
});

$('openTrace').addEventListener('click', openTraceView);
$('cartridgeMeta').addEventListener('click', openTraceView);
$('backToDesk').addEventListener('click', () => setView('desk'));
$('traceMindSelect').addEventListener('change', () => {
  traceState.mindId = $('traceMindSelect').value;
  traceState.offset = 0;
  loadTrace();
});
document.querySelectorAll('#filterPills .pill, .ledger-cell').forEach(el => {
  el.addEventListener('click', () => {
    traceState.filter = el.dataset.filter || 'all';
    traceState.offset = 0;
    loadTrace();
  });
});
let searchTimer = null;
$('traceSearch').addEventListener('input', () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    traceState.q = $('traceSearch').value.trim();
    traceState.offset = 0;
    loadTrace();
  }, 160);
});
$('prevPage').addEventListener('click', () => {
  traceState.offset = Math.max(0, traceState.offset - traceState.limit);
  loadTrace();
});
$('nextPage').addEventListener('click', () => {
  if (traceState.offset + traceState.limit < traceState.totalFiltered) {
    traceState.offset += traceState.limit;
    loadTrace();
  }
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && document.body.getAttribute('data-view') === 'trace') {
    setView('desk');
  }
});

$('voiceSelect').addEventListener('change', () => { updateChrome(); restoreThread(); });

function setToggle(btnId, on) {
  const b = $(btnId);
  b.classList.toggle('on', on);
  b.querySelector('.state').textContent = on ? 'on' : 'off';
  updateChrome();
}

$('lensBtn').addEventListener('click', e => {
  e.stopPropagation();
  const open = !$('lensMenu').classList.contains('open');
  $('lensMenu').classList.toggle('open', open);
  $('lensBtn').classList.toggle('open', open);
});
document.addEventListener('click', e => {
  if (!$('lensMenu').contains(e.target) && e.target !== $('lensBtn')) {
    $('lensMenu').classList.remove('open');
    $('lensBtn').classList.remove('open');
  }
});

$('barPlugta').addEventListener('click', () => { barPlugtaOn = !barPlugtaOn; setToggle('barPlugta', barPlugtaOn); });
$('clearness').addEventListener('click', () => { clearnessOn = !clearnessOn; setToggle('clearness', clearnessOn); });
$('rawWeights').addEventListener('click', () => { rawWeightsOn = !rawWeightsOn; setToggle('rawWeights', rawWeightsOn); });
$('themeToggle').addEventListener('click', () => {
  const root = document.documentElement;
  const next = root.getAttribute('data-theme') === 'paper' ? 'ink' : 'paper';
  root.setAttribute('data-theme', next);
  $('themeToggle').querySelector('.state').textContent = next;
});
async function copyTextSafe(text, labelEl) {
  try {
    await navigator.clipboard.writeText(text);
    if (labelEl) {
      const prev = labelEl.textContent;
      labelEl.textContent = 'copied';
      setTimeout(() => { labelEl.textContent = prev; }, 1400);
    }
  } catch (_) {
    const taTmp = document.createElement('textarea');
    taTmp.value = text;
    document.body.appendChild(taTmp);
    taTmp.select();
    document.execCommand('copy');
    taTmp.remove();
  }
}

function formatTurnTraceMarkdown(turnIdx) {
  const item = SAVED_TURNS[turnIdx];
  if (!item || item.kind !== 'mind') return '';
  let userQ = '';
  for (let i = turnIdx - 1; i >= 0; i--) {
    if (SAVED_TURNS[i].kind === 'user') { userQ = SAVED_TURNS[i].text; break; }
  }
  const dbg = item.debug || {};
  const gate = item.gate || {};
  const lines = [
    `## Chronomancer Diagnostic Trace — ${item.speaker}`,
    `- **User prompt:** ${userQ}`,
    `- **Retrieval query:** \`${dbg.retrieval_query || userQ}\``,
    `- **Voice mode / temp:** \`${dbg.voice_mode || 'persona'}\` · \`temp=${dbg.temperature ?? '?'}\` · quarantined_history=\`${dbg.quarantined_history ?? 0}\``,
    `- **Witness Gate:** \`${gate.cockpit_state || 'DARK_NOMINAL'}\` (verified=${gate.verified_count ?? 0}, unverified_quotes=${gate.unverified_count ?? 0}, unretrieved_citations=${gate.unretrieved_count ?? 0})`,
  ];
  if (Array.isArray(gate.annunciators) && gate.annunciators.length) {
    lines.push(`- **Annunciators:** ${gate.annunciators.join(' | ')}`);
  }
  lines.push('', '### Retrieved Passages');
  const wits = item.witnesses || [];
  if (!wits.length) {
    lines.push('_(none)_');
  } else {
    wits.forEach((w, i) => {
      lines.push(`${i + 1}. **${w.work}${w.section ? ', ' + w.section : ''}** (\`${w.urn || ''}\`, score=${w.score ?? '?'}, mode=${w.retrieval_mode || 'bm25'}):`);
      lines.push(`   > ${String(w.text || '').replace(/\n/g, ' ')}`);
    });
  }
  lines.push('', '### Model Reply', item.body || '', '');
  return lines.join('\n');
}

function formatThreadTraceMarkdown() {
  const parts = [`# Chronomancer Thread Trace (${$('voiceSelect').value || 'desk'})`, ''];
  SAVED_TURNS.forEach((it, idx) => {
    if (it.kind === 'mind') parts.push(formatTurnTraceMarkdown(idx));
  });
  return parts.join('\n');
}

$('copyThreadTrace').addEventListener('click', async () => {
  const md = formatThreadTraceMarkdown();
  await copyTextSafe(md, $('copyThreadTrace').querySelector('.state'));
});

$('feed').addEventListener('click', async e => {
  const btn = e.target.closest('button.copy-trace-btn');
  if (btn) {
    const idx = Number(btn.dataset.turnIdx);
    if (!Number.isNaN(idx)) {
      await copyTextSafe(formatTurnTraceMarkdown(idx), btn);
    }
    return;
  }
  const card = e.target.closest('article.turn-mind');
  if (card && card.dataset.turnIdx !== undefined) {
    const idx = Number(card.dataset.turnIdx);
    if (!Number.isNaN(idx)) selectTurnForEngine(idx);
  }
});

$('resetChat').addEventListener('click', () => {
  HISTORY = [];
  SAVED_TURNS = [];
  inspectedTurnIdx = -1;
  lastRouting = null;
  try { localStorage.removeItem(threadStorageKey()); } catch (_) {}
  $('feed').innerHTML = '<div class="empty-state" id="emptyState"><p class="empty-title">Begin.</p></div>';
  $('lensMenu').classList.remove('open');
  $('lensBtn').classList.remove('open');
  renderEnginePanel();
});

const ta = $('prompt');
ta.addEventListener('input', () => {
  ta.style.height = 'auto';
  ta.style.height = Math.min(180, ta.scrollHeight) + 'px';
});
ta.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    submitPrompt();
  }
});
$('send').addEventListener('click', submitPrompt);

function clearEmpty() {
  const es = $('emptyState');
  if (es) es.remove();
}

function addUserTurn(text) {
  clearEmpty();
  const el = document.createElement('div');
  el.className = 'turn-user';
  el.innerHTML = escapeHtml(text).replace(/\n/g, '<br/>');
  $('feed').appendChild(el);
  $('feed').scrollTop = $('feed').scrollHeight;
}

function cleanSourceTitle(raw) {
  let s = String(raw || '').replace(/_/g, ' ').replace(/\s+/g, ' ').trim();
  s = s.replace(/^(20\d{2}) (\d{2}) (\d{2})(?: \1 \2 \3)?\s*/, '$1-$2-$3 · ');
  s = s.replace(/\s+[0-9a-f]{6,8}$/i, '').trim();
  return s || 'Archive passage';
}

function renderWitnessDrawer(witnesses, turnIdx) {
  const wits = witnesses || [];
  const items = wits.map(w => {
    const dtTag = w.created_at ? `${escapeHtml(w.created_at)} · ` : '';
    const secTag = (!w.created_at && w.section && w.section !== 'Main') ? `, ${escapeHtml(w.section)}` : '';
    const cleanSrc = dtTag + escapeHtml(cleanSourceTitle(w.work)) + secTag;
    const clip = escapeHtml((w.text || '').slice(0, 260));
    return `<div class="wit-item"><span class="wit-src">${cleanSrc}</span>"${clip}${w.text.length > 260 ? '…' : ''}"</div>`;
  }).join('');
  const copyBtn = (typeof turnIdx === 'number' && turnIdx >= 0)
    ? `<div class="trace-actions"><button type="button" class="copy-trace-btn" data-turn-idx="${turnIdx}">Copy trace</button></div>`
    : '';
  const summaryLabel = wits.length ? `${wits.length} source${wits.length === 1 ? '' : 's'}` : 'trace';
  if (!wits.length && !copyBtn) return '';
  return `<details class="witnesses"><summary>${summaryLabel}</summary><div class="wit-list">${items}${copyBtn}</div></details>`;
}

function renderBadges(gateObj, loraMounted) {
  const badges = [];
  if (loraMounted === false) badges.push('<span class="gate-warn">base only · lora not mounted</span>');
  const unv = gateObj ? Number(gateObj.unverified_count || 0) : 0;
  const unr = gateObj ? Number(gateObj.unretrieved_count || 0) : 0;
  if (unv > 0) badges.push(`<span class="gate-warn">${unv} unverified quote${unv === 1 ? '' : 's'}</span>`);
  if (unr > 0) badges.push(`<span class="gate-warn">${unr} unretrieved citation${unr === 1 ? '' : 's'}</span>`);
  return badges.join(' ');
}

function addMindTurn(speaker, gateObj, body, witnesses, loraMounted, turnIdx) {
  clearEmpty();
  const el = document.createElement('article');
  el.className = 'turn-mind';
  if (typeof turnIdx === 'number' && turnIdx >= 0) el.dataset.turnIdx = String(turnIdx);
  el.innerHTML = `
    <div class="turn-head">
      <span class="speaker">${escapeHtml(speaker)}</span>
      <span>${renderBadges(gateObj, loraMounted)}</span>
    </div>
    <div class="mind-prose">${escapeHtml(body)}</div>
    ${renderWitnessDrawer(witnesses, turnIdx)}
  `;
  $('feed').appendChild(el);
  $('feed').scrollTop = $('feed').scrollHeight;
  return el;
}

async function submitPrompt() {
  const prompt = ta.value.trim();
  if (!prompt || $('send').disabled) return;
  addUserTurn(prompt);
  SAVED_TURNS.push({ kind: 'user', text: prompt });
  ta.value = '';
  ta.style.height = 'auto';
  $('send').disabled = true;

  const waitEl = document.createElement('div');
  waitEl.className = 'thinking';
  waitEl.textContent = '…';
  $('feed').appendChild(waitEl);
  $('feed').scrollTop = $('feed').scrollHeight;

  const selVal = $('voiceSelect').value;
  const mode = selVal === '__roundtable__' ? 'roundtable' : 'solo';
  const mindId = mode === 'solo' ? selVal : '';

  try {
    const res = await fetch('/api/ask-stream', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({
        mode,
        mind_id: mindId,
        prompt,
        history: HISTORY.slice(-12),
        raw_weights: rawWeightsOn,
        bar_plugta: barPlugtaOn,
        clearness: clearnessOn,
      })
    });
    if (!res.ok || !res.body) {
      const errData = await res.json().catch(() => ({ error: 'Request failed' }));
      throw new Error(errData.error || 'Request failed');
    }

    HISTORY.push({ role: 'user', content: prompt });
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buf = '';
    let curEl = null;
    let curProse = null;
    let curText = '';
    let curMeta = null;
    let curRouting = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const frames = buf.split('\n\n');
      buf = frames.pop() || '';
      for (const frame of frames) {
        const line = frame.split('\n').find(l => l.startsWith('data:'));
        if (!line) continue;
        const ev = JSON.parse(line.slice(5).trim());
        if (ev.type === 'routing') {
          curRouting = ev.routing || [];
          lastRouting = curRouting;
          addRouterLedger(curRouting);
          SAVED_TURNS.push({ kind: 'routing', routing: curRouting });
          renderEnginePanel();
        } else if (ev.type === 'turn_start') {
          if (waitEl.parentNode) waitEl.remove();
          curText = '';
          curMeta = ev;
          curEl = addMindTurn(ev.speaker, null, '', [], ev.lora_mounted);
          curProse = curEl.querySelector('.mind-prose');
          renderEnginePanel({
            kind: 'mind',
            _streaming: true,
            speaker: ev.speaker,
            loraMounted: ev.lora_mounted,
            witnesses: ev.witnesses || [],
            debug: ev.debug || {},
            routing: curRouting,
            gate: {},
          });
        } else if (ev.type === 'token' && curProse) {
          curText += ev.text || '';
          curProse.textContent = curText;
          $('feed').scrollTop = $('feed').scrollHeight;
        } else if (ev.type === 'turn_end' && curEl) {
          const finalTxt = (ev.reply || curText || '').trim() || '(no response)';
          curProse.textContent = finalTxt;
          curEl.querySelector('.turn-head span:last-child').innerHTML = renderBadges(ev.witness_gate, ev.lora_mounted);
          const turnIdx = SAVED_TURNS.length;
          curEl.dataset.turnIdx = String(turnIdx);
          const isAmber = Boolean(ev.witness_gate && ev.witness_gate.cockpit_state === 'AMBER');
          if (finalTxt !== '(no response)') {
            HISTORY.push({ role: 'assistant', content: finalTxt, amber: isAmber });
          }
          SAVED_TURNS.push({
            kind: 'mind',
            speaker: ev.speaker,
            gate: ev.witness_gate,
            body: finalTxt,
            witnesses: ev.witnesses || [],
            loraMounted: ev.lora_mounted,
            debug: ev.debug || {},
            routing: curRouting,
          });
          const witHtml = renderWitnessDrawer(ev.witnesses, turnIdx);
          if (witHtml) curEl.insertAdjacentHTML('beforeend', witHtml);
          selectTurnForEngine(turnIdx);
          persistThread();
          $('feed').scrollTop = $('feed').scrollHeight;
        } else if (ev.type === 'error') {
          throw new Error(ev.error || 'Stream error');
        }
      }
    }
    if (waitEl.parentNode) waitEl.remove();
    persistThread();
  } catch (err) {
    if (waitEl.parentNode) waitEl.remove();
    addMindTurn('Studio', { unverified_count: 1 }, String(err), [], true);
  } finally {
    $('send').disabled = false;
    ta.focus();
  }
}

initEnginePref();
boot(false);
</script>
</body>
</html>
"""


def _filter_trace_items(items: List[Dict[str, Any]], filt: str, query: str) -> List[Dict[str, Any]]:
    f = (filt or "all").lower()
    q = (query or "").strip().lower()
    out: List[Dict[str, Any]] = []
    for it in items:
        eff = it["effective_disposition"]
        rsn = it["reason"]
        if f == "core" and eff != "CORE":
            continue
        elif f == "archive" and eff != "ARCHIVE":
            continue
        elif f == "quarantined" and eff != "QUARANTINED":
            continue
        elif f == "echoes" and rsn not in ("CHATBOT_OR_ASSISTANT_ECHO", "APP_OR_WORKFLOW_SETUP"):
            continue
        elif f == "errands" and rsn != "MUNDANE_ERRAND":
            continue
        elif f == "overridden" and not it.get("overridden"):
            continue
        if q and q not in it["text"].lower() and q not in it["work"].lower() and q not in it["trigger"].lower():
            continue
        out.append(it)
    return out


def run_server(minds_dir: Path, llm_url: str, model: str, host: str, port: int) -> None:
    safe_llm = assert_loopback_url(llm_url)
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"DATA DIODE DENY: Studio UI must bind to loopback only, not `{host}`")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            pass

        def _send_bytes(self, code: int, content_type: str, raw: bytes, extra_headers: Optional[Dict[str, str]] = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def _send_json(self, code: int, obj: Dict[str, Any]) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self._send_bytes(code, "application/json; charset=utf-8", raw)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path == "/" or path == "/index.html":
                self._send_bytes(200, "text/html; charset=utf-8", INDEX_HTML.encode("utf-8"))
                return

            if path == "/api/minds":
                minds = discover_minds(minds_dir)
                lora_map = fetch_llama_lora_map(safe_llm)
                out_minds = []
                for mid, info in minds.items():
                    m_copy = dict(info)
                    is_basted = (not info.get("adapters")) or info.get("voice_mode") == "textual_witness"
                    m_copy["lora_mounted"] = True if is_basted else ((mid.lower() in lora_map) if lora_map else True)
                    out_minds.append(m_copy)
                self._send_json(200, {"minds": out_minds, "llm_url": safe_llm, "model": model})
                return

            if path == "/api/trace":
                minds = discover_minds(minds_dir)
                mid = (qs.get("mind_id") or [""])[0]
                if mid not in minds:
                    self._send_json(404, {"error": f"Unknown mind_id `{mid}`"})
                    return
                rep = get_cached_audit(Path(minds[mid]["path"]), compute_file_sha=False)
                filt = (qs.get("filter") or ["all"])[0]
                q = (qs.get("q") or [""])[0]
                offset = max(0, int((qs.get("offset") or ["0"])[0] or "0"))
                limit = min(200, max(1, int((qs.get("limit") or ["50"])[0] or "50")))
                filtered = _filter_trace_items(rep["items"], filt, q)
                payload = {k: v for k, v in rep.items() if k != "items"}
                payload["total_filtered"] = len(filtered)
                payload["offset"] = offset
                payload["limit"] = limit
                payload["items"] = filtered[offset : offset + limit]
                self._send_json(200, payload)
                return

            if path == "/api/audit-sheet":
                minds = discover_minds(minds_dir)
                mid = (qs.get("mind_id") or [""])[0]
                fmt = (qs.get("format") or ["html"])[0].lower()
                if mid not in minds:
                    self._send_json(404, {"error": f"Unknown mind_id `{mid}`"})
                    return
                rep = get_cached_audit(Path(minds[mid]["path"]), compute_file_sha=True)
                if fmt == "md":
                    md = render_audit_sheet_markdown(rep).encode("utf-8")
                    self._send_bytes(
                        200,
                        "text/markdown; charset=utf-8",
                        md,
                        {"Content-Disposition": f'attachment; filename="{mid}_audit_sheet.md"'},
                    )
                    return
                page = render_audit_sheet_html(rep).encode("utf-8")
                self._send_bytes(200, "text/html; charset=utf-8", page)
                return

            self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/curation":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    req_obj = json.loads(self.rfile.read(length).decode("utf-8"))
                    mid = str(req_obj.get("mind_id", ""))
                    minds = discover_minds(minds_dir)
                    if mid not in minds:
                        self._send_json(404, {"error": f"Unknown mind_id `{mid}`"})
                        return
                    mpath = Path(minds[mid]["path"])
                    cur = load_curation(mpath)
                    if "display_name" in req_obj:
                        new_name = str(req_obj.get("display_name") or "").strip()
                        if new_name:
                            cur.setdefault("meta_overrides", {})["display_name"] = new_name
                        else:
                            (cur.get("meta_overrides") or {}).pop("display_name", None)
                    if "urn" in req_obj:
                        urn = str(req_obj.get("urn") or "").strip()
                        status = str(req_obj.get("status") or "").strip().upper()
                        note = str(req_obj.get("note") or "Human gavel override").strip()
                        if urn:
                            if status == "RESET":
                                (cur.get("dispositions") or {}).pop(urn, None)
                            elif status in VALID_DISPOSITIONS:
                                cur.setdefault("dispositions", {})[urn] = {"status": status, "note": note}
                            else:
                                self._send_json(400, {"error": f"Invalid status `{status}`"})
                                return
                    save_curation_atomic(mpath, mid, cur)
                    invalidate_audit_cache(mpath)
                    rep = get_cached_audit(mpath, compute_file_sha=False)
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "mind_id": mid,
                            "display_name": rep["display_name"],
                            "identity_slug_warn": rep["identity_slug_warn"],
                            "counts": rep["counts"],
                            "words": rep["words"],
                            "overridden_count": rep["overridden_count"],
                        },
                    )
                except Exception as exc:
                    self._send_json(500, {"error": str(exc)})
                return

            if parsed.path not in ("/api/ask", "/api/ask-stream"):
                self._send_json(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                req_obj = json.loads(self.rfile.read(length).decode("utf-8"))
                prompt = str(req_obj.get("prompt") or req_obj.get("question") or req_obj.get("query") or "").strip()
                history = req_obj.get("history") if isinstance(req_obj.get("history"), list) else []
                mode = str(req_obj.get("mode", "solo"))
                mind_id = str(req_obj.get("mind_id", ""))
                clearness = bool(req_obj.get("clearness", False))
                bar_plugta = bool(req_obj.get("bar_plugta", False))
                raw_weights = bool(req_obj.get("raw_weights", False))

                minds = discover_minds(minds_dir)
                if not minds:
                    self._send_json(400, {"error": f"No `.mind` cartridges found in {minds_dir}"})
                    return

                lora_map = fetch_llama_lora_map(safe_llm)
                ret_query = build_retrieval_query(prompt, history)
                pushback = is_pushback_prompt(prompt)
                routing_list: List[Dict[str, Any]] = []
                if mode == "roundtable" and len(minds) >= 2:
                    speakers, routing_list = route_desk_roundtable(ret_query, minds)
                else:
                    speakers = [mind_id if mind_id in minds else next(iter(minds.keys()))]

                if parsed.path == "/api/ask-stream":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "close")
                    self.end_headers()

                    def _emit(ev_obj: Dict[str, Any]) -> None:
                        frame = f"data: {json.dumps(ev_obj, ensure_ascii=False)}\n\n".encode("utf-8")
                        self.wfile.write(frame)
                        self.wfile.flush()

                    prior_s: List[Tuple[str, str]] = []
                    try:
                        if routing_list:
                            _emit({"type": "routing", "routing": routing_list})
                        for spk in speakers:
                            info = minds[spk]
                            mpath = Path(info["path"])
                            t_ret0 = time.perf_counter()
                            muted_count = 0
                            ret_meta: Dict[str, Any] = {}
                            if raw_weights:
                                wits = []
                            else:
                                muted = get_muted_urns(mpath)
                                muted_count = len(muted)
                                wits, ret_meta = retrieve_desk_witnesses(mpath, ret_query, bar_plugta, muted, limit=5, raw_prompt=prompt, history=history, trust_domain=info.get("trust_domain", "PUBLIC"))
                            retrieval_ms = round((time.perf_counter() - t_ret0) * 1000.0, 1)
                            sys_p, wit_blk, temp = build_mind_prompts(
                                info, wits, clearness, bar_plugta, raw_weights=raw_weights, prior_council_turns=prior_s
                            )
                            _, q_n = _build_llm_payload(
                                model, sys_p, prompt, history=history, temperature=temp,
                                witness_block=wit_blk, quarantine_last_assistant=pushback,
                            )
                            has_lora = spk.lower() in lora_map
                            is_basted = (not info.get("adapters")) or info.get("voice_mode") == "textual_witness"
                            if has_lora and not is_basted:
                                lora_scales = [{"id": lora_map[spk.lower()], "scale": 1.0}]
                            elif lora_map:
                                # Explicitly zero all mounted LoRAs so llama-server never stacks params_base.lora_adapters!
                                lora_scales = [{"id": 0, "scale": 0.0}]
                            else:
                                lora_scales = None
                            lora_mounted = True if is_basted else (has_lora if lora_map else True)
                            dbg_start = {
                                "console_model": model,
                                "retrieval_query": ret_query,
                                "retrieval_ms": retrieval_ms,
                                "total_witnesses": info.get("witnesses", 0),
                                "muted_count": muted_count,
                                "voice_mode": info.get("voice_mode", "persona"),
                                "part_b_mode": "basted" if is_basted else "lora",
                                "lora_mb": info.get("adapter_mb", 0),
                                "temperature": temp,
                                "quarantined_history": q_n,
                                "pushback_detected": pushback,
                                **ret_meta,
                            }
                            _emit({
                                "type": "turn_start",
                                "mind_id": spk,
                                "speaker": info["display_name"],
                                "lora_mounted": lora_mounted,
                                "witnesses": wits,
                                "debug": dbg_start,
                            })
                            t_gen0 = time.perf_counter()
                            parts: List[str] = []
                            for tok in stream_local_llm(
                                safe_llm, model, sys_p, prompt, history=history, lora_scales=lora_scales,
                                temperature=temp, witness_block=wit_blk, quarantine_last_assistant=pushback,
                            ):
                                parts.append(tok)
                                _emit({"type": "token", "text": tok})
                            gen_ms = round((time.perf_counter() - t_gen0) * 1000.0, 1)
                            reply = trim_repetition_loop("".join(parts).strip())
                            approx_toks = max(1, int(round(len(reply.split()) * 1.33)))
                            tok_s = round(approx_toks / max(0.05, gen_ms / 1000.0), 1)
                            gate_wits = list(wits) + [
                                {"urn": f"roundtable:{p_spk}", "work": f"Roundtable · {p_spk}", "section": "prior turn", "text": p_rep, "full_text": p_rep}
                                for p_spk, p_rep in prior_s
                            ]
                            gate = verify_reply_citations(reply, gate_wits)
                            dbg = {**dbg_start, "gen_ms": gen_ms, "approx_tokens": approx_toks, "tok_per_sec": tok_s}
                            _emit({
                                "type": "turn_end",
                                "mind_id": spk,
                                "speaker": info["display_name"],
                                "reply": reply,
                                "witnesses": wits,
                                "witness_gate": gate,
                                "lora_mounted": lora_mounted,
                                "debug": dbg,
                            })
                            prior_s.append((info["display_name"], reply))
                        _emit({"type": "done"})
                    except Exception as exc:
                        _emit({"type": "error", "error": str(exc)})
                    return

                turns = []
                prior: List[Tuple[str, str]] = []
                for spk in speakers:
                    info = minds[spk]
                    mpath = Path(info["path"])
                    t_ret0 = time.perf_counter()
                    muted_count = 0
                    ret_meta = {}
                    if raw_weights:
                        wits = []
                    else:
                        muted = get_muted_urns(mpath)
                        muted_count = len(muted)
                        wits, ret_meta = retrieve_desk_witnesses(mpath, ret_query, bar_plugta, muted, limit=5, raw_prompt=prompt, history=history, trust_domain=info.get("trust_domain", "PUBLIC"))
                    retrieval_ms = round((time.perf_counter() - t_ret0) * 1000.0, 1)
                    sys_p, wit_blk, temp = build_mind_prompts(
                        info, wits, clearness, bar_plugta, raw_weights=raw_weights, prior_council_turns=prior
                    )
                    has_lora = spk.lower() in lora_map
                    is_basted = (not info.get("adapters")) or info.get("voice_mode") == "textual_witness"
                    if has_lora and not is_basted:
                        lora_scales = [{"id": lora_map[spk.lower()], "scale": 1.0}]
                    elif lora_map:
                        lora_scales = [{"id": 0, "scale": 0.0}]
                    else:
                        lora_scales = None
                    lora_mounted = True if is_basted else (has_lora if lora_map else True)
                    t_gen0 = time.perf_counter()
                    reply, q_n = call_local_llm(
                        safe_llm, model, sys_p, prompt, history=history, lora_scales=lora_scales,
                        temperature=temp, witness_block=wit_blk, quarantine_last_assistant=pushback,
                    )
                    reply = trim_repetition_loop(reply)
                    gen_ms = round((time.perf_counter() - t_gen0) * 1000.0, 1)
                    approx_toks = max(1, int(round(len(reply.split()) * 1.33)))
                    tok_s = round(approx_toks / max(0.05, gen_ms / 1000.0), 1)
                    gate_wits = list(wits) + [
                        {"urn": f"roundtable:{p_spk}", "work": f"Roundtable · {p_spk}", "section": "prior turn", "text": p_rep, "full_text": p_rep}
                        for p_spk, p_rep in prior
                    ]
                    gate = verify_reply_citations(reply, gate_wits)
                    dbg = {
                        "console_model": model,
                        "retrieval_query": ret_query,
                        "retrieval_ms": retrieval_ms,
                        "total_witnesses": info.get("witnesses", 0),
                        "muted_count": muted_count,
                        "voice_mode": info.get("voice_mode", "persona"),
                        "part_b_mode": "basted" if is_basted else "lora",
                        "lora_mb": info.get("adapter_mb", 0),
                        "temperature": temp,
                        "quarantined_history": q_n,
                        "pushback_detected": pushback,
                        "gen_ms": gen_ms,
                        "approx_tokens": approx_toks,
                        "tok_per_sec": tok_s,
                        **ret_meta,
                    }
                    turns.append({
                        "mind_id": spk,
                        "speaker": info["display_name"],
                        "reply": reply,
                        "witnesses": wits,
                        "witness_gate": gate,
                        "lora_mounted": lora_mounted,
                        "debug": dbg,
                    })
                    prior.append((info["display_name"], reply))

                self._send_json(200, {"turns": turns, "routing": routing_list})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})

    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"[Chronomancer Studio] Offline UI live at http://{host}:{port} (minds={minds_dir}, llm={safe_llm})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Chronomancer Offline Local Studio UI")
    parser.add_argument("--minds-dir", type=Path, default=Path("minds/data"))
    parser.add_argument("--llm-url", type=str, default="http://127.0.0.1:8080/v1")
    parser.add_argument("--model", type=str, default="default_model")
    parser.add_argument("--host", type=str, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    run_server(args.minds_dir, args.llm_url, args.model, args.host, args.port)


if __name__ == "__main__":
    main()
