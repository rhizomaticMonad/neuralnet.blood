#!/usr/bin/env python3
"""
Chronomancer Airplane-Mode Local Studio UI (`kiln/studio_ui.py`)
================================================================

Zero-dependency (Python stdlib only!), zero-CDN, 100% offline browser UI for
Client #0 and paying Client #1 commissions on any 16 GB Mac, Windows, or Linux laptop.

Features:
  - Hard Loopback Data Diode: ONLY talks to `127.0.0.1` / `localhost` / `[::1]`.
  - Connects to `llama-server` (`llama.cpp` GGUF with per-request `lora: [{id, scale}]`
    hot-swapping!) or `mlx_lm.server`.
  - 4 Philosophically Grounded Modes:
      1. Solo Mind (100% pinned mind + verified SQLite witnesses)
      2. Sequential Roundtable Council (top 2-3 minds speak in turn with 100% unblended
         LoRA per speaker + isolated per-speaker witnesses -- zero cross-bleed!)
      3. Bar Plugta (Anti-Elazar) toggle -- forces sharpest counter-premise first
      4. Quaker Clearness toggle -- zero praise, zero advice, only honest open questions
  - Live Philology Witness Gate on every response (`DARK_NOMINAL` green vs `AMBER` badge).

Usage:
  python3 kiln/studio_ui.py --minds-dir ./minds/data --llm-url http://127.0.0.1:8080/v1 --port 8787
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "minds"))
from cartridge import (  # noqa: E402
    retrieve_witnesses,
    route_across_minds_zero_ram,
    verify_reply_citations,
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


def discover_minds(minds_dir: Path) -> Dict[str, Dict[str, Any]]:
    found: Dict[str, Dict[str, Any]] = {}
    if not minds_dir.exists():
        return found
    candidates: List[Path] = list(minds_dir.glob("*.mind")) + list(minds_dir.glob("*/*.mind"))
    for p in sorted(candidates):
        conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
            w_cnt = conn.execute("SELECT COUNT(*) FROM witnesses").fetchone()[0]
            adapters = [r[0] for r in conn.execute("SELECT name FROM adapter_blobs").fetchall()]
        except Exception:
            continue
        finally:
            conn.close()
        mid = meta.get("mind_id") or p.stem.replace(".private", "")
        size_mb = round(p.stat().st_size / (1024 * 1024), 1)
        found[mid] = {
            "mind_id": mid,
            "display_name": meta.get("display_name", mid),
            "tradition": meta.get("tradition", ""),
            "voice_notes": meta.get("voice_notes", ""),
            "trust_domain": meta.get("trust_domain", "PRIVATE"),
            "witnesses": w_cnt,
            "adapters": adapters,
            "file_name": p.name,
            "size_mb": size_mb,
            "corpus_sha": (meta.get("corpus_sha256", "") or "")[:10],
            "path": str(p),
        }
    return found


def fetch_recent_anchor_witnesses(mind_path: Path, limit: int = 2) -> List[Dict[str, Any]]:
    """Fallback when keyword search returns 0 hits: pull recent substantive passages so the voice never reverts to generic AI filler."""
    conn = sqlite3.connect(f"file:{mind_path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT urn, work_title, section, para_idx, text FROM witnesses "
            "WHERE genre != 'fiction' AND word_count >= 40 "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    except Exception:
        return []
    finally:
        conn.close()
    return [
        {"urn": r[0], "work": r[1] or "", "section": r[2] or "", "para_idx": r[3] or 0, "text": r[4] or ""}
        for r in rows
        if r[4]
    ]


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


def call_local_llm(
    llm_base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    history: Optional[List[Dict[str, str]]] = None,
    lora_scales: Optional[List[Dict[str, Any]]] = None,
    max_tokens: int = 420,
    temperature: float = 0.7,
) -> str:
    url = f"{assert_loopback_url(llm_base_url)}/chat/completions"
    msgs: List[Dict[str, str]] = []
    if system_prompt.strip():
        msgs.append({"role": "system", "content": system_prompt})
    if history:
        for h in history[-12:]:
            role = h.get("role")
            content = str(h.get("content", "")).strip()
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content})
    msgs.append({"role": "user", "content": user_prompt})
    payload: Dict[str, Any] = {
        "model": model,
        "messages": msgs,
        "temperature": temperature,
        "top_p": 0.9,
        "min_p": 0.05,
        "repetition_penalty": 1.12,
        "repetition_context_size": 128,
        "repeat_penalty": 1.12,
        "repeat_last_n": 128,
        "presence_penalty": 0.35,
        "max_tokens": max_tokens,
    }
    if lora_scales:
        payload["lora"] = lora_scales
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
        return text.strip()
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Local LLM server unreachable at {url} ({exc}). "
            "Start offline with: llama-server -m <model.gguf> --port 8080 --cache-type-k q8_0 --cache-type-v q8_0 --lora-init-without-apply"
        ) from exc


def build_mind_system_prompt(
    info: Dict[str, Any],
    witnesses: List[Dict[str, Any]],
    clearness: bool,
    bar_plugta: bool,
    raw_weights: bool = False,
    prior_council_turns: Optional[List[Tuple[str, str]]] = None,
) -> str:
    if raw_weights:
        return ""
    if clearness:
        base = (
            f"QUAKER CLEARNESS MODE ({info['display_name']}): Give ZERO praise, ZERO flattery, ZERO advice, "
            "and ZERO leading 'Have you tried...?' suggestions. Ask only 2-4 honest, open, incisive questions "
            "grounded in your lens that hand authorship back to the speaker."
        )
    else:
        base = f"You are speaking as {info['display_name']}."
    if bar_plugta:
        base += (
            "\n\nBAR PLUGTA: Challenge the speaker's strongest hidden premise and name the sharpest blind spot first."
        )
    if prior_council_turns:
        prior_txt = "\n".join(f"- {speaker}: {reply}" for speaker, reply in prior_council_turns)
        base += "\n\nPrevious voices at this Roundtable:\n" + prior_txt
    if witnesses:
        cited = "\n".join(f"[{i}] ({w['work']}, {w['section']}): \"{w['text']}\"" for i, w in enumerate(witnesses, 1))
        base += "\n\nArchive passages:\n" + cited
    return base


INDEX_HTML = r"""<!doctype html>
<html lang="en" data-theme="ink">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Chronomancer</title>
<style>
  :root {
    --bg: #0b0c0e;
    --surface: #111317;
    --surface-2: #171a20;
    --hairline: rgba(255, 255, 255, 0.08);
    --hairline-strong: rgba(255, 255, 255, 0.14);
    --text: #eceae4;
    --text-soft: #b9b5ab;
    --muted: #76746e;
    --gold: #c9a96e;
    --gold-dim: rgba(201, 169, 110, 0.14);
    --ok: #5bb98b;
    --ok-dim: rgba(91, 185, 139, 0.12);
    --warn: #d4a054;
    --warn-dim: rgba(212, 160, 84, 0.14);
    --serif: "New York", "Iowan Old Style", "Charter", "Palatino Linotype", Georgia, serif;
    --sans: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", system-ui, sans-serif;
    --mono: "SF Mono", ui-monospace, "JetBrains Mono", Menlo, monospace;
  }
  [data-theme="paper"] {
    --bg: #f6f3ec;
    --surface: #fbf9f4;
    --surface-2: #efeae0;
    --hairline: rgba(28, 25, 20, 0.09);
    --hairline-strong: rgba(28, 25, 20, 0.18);
    --text: #1b1916;
    --text-soft: #4c4841;
    --muted: #847e73;
    --gold: #8c6628;
    --gold-dim: rgba(140, 102, 40, 0.10);
    --ok: #26734d;
    --ok-dim: rgba(38, 115, 77, 0.10);
    --warn: #9a6518;
    --warn-dim: rgba(154, 101, 24, 0.12);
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

  /* Architectural top bar */
  header {
    position: sticky;
    top: 0;
    z-index: 10;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    background: color-mix(in srgb, var(--bg) 84%, transparent);
    border-bottom: 1px solid var(--hairline);
    padding: 14px 28px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }
  .brand {
    display: flex;
    align-items: baseline;
    gap: 14px;
    min-width: 0;
  }
  .wordmark {
    font-family: var(--serif);
    font-size: 0.96rem;
    font-weight: 500;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--text);
  }
  .cartridge-pill {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--muted);
    letter-spacing: 0.02em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .cartridge-pill strong {
    color: var(--gold);
    font-weight: 500;
  }

  .controls {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    font-family: var(--sans);
  }
  .chip, .ctl-select {
    appearance: none;
    background: transparent;
    color: var(--text-soft);
    border: 1px solid var(--hairline);
    border-radius: 999px;
    padding: 5px 12px;
    font-family: var(--sans);
    font-size: 0.75rem;
    letter-spacing: 0.01em;
    cursor: pointer;
    transition: border-color 140ms ease, background 140ms ease, color 140ms ease;
  }
  .chip:hover, .ctl-select:hover {
    border-color: var(--hairline-strong);
    color: var(--text);
  }
  .chip.active {
    background: var(--gold-dim);
    border-color: color-mix(in srgb, var(--gold) 45%, transparent);
    color: var(--gold);
  }
  .status-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-family: var(--mono);
    font-size: 0.69rem;
    letter-spacing: 0.05em;
    color: var(--ok);
    background: var(--ok-dim);
    border: 1px solid color-mix(in srgb, var(--ok) 28%, transparent);
    border-radius: 999px;
    padding: 4px 10px;
  }
  .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--ok);
    box-shadow: 0 0 8px var(--ok);
  }

  /* Centered editorial dialogue column */
  main {
    flex: 1;
    width: 100%;
    max-width: 720px;
    margin: 0 auto;
    padding: 44px 28px 28px;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  #feed {
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 34px;
    padding-bottom: 36px;
    scrollbar-width: none;
  }
  #feed::-webkit-scrollbar { display: none; }

  .empty-state {
    margin: auto 0;
    text-align: center;
    padding: 40px 16px;
  }
  .empty-sigil {
    font-family: var(--mono);
    font-size: 0.72rem;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--gold);
    margin-bottom: 14px;
  }
  .empty-title {
    font-size: 1.75rem;
    font-weight: 400;
    line-height: 1.3;
    letter-spacing: -0.01em;
    color: var(--text);
    margin: 0 0 12px;
  }
  .empty-sub {
    font-family: var(--sans);
    font-size: 0.86rem;
    color: var(--muted);
    max-width: 460px;
    margin: 0 auto;
    line-height: 1.6;
  }

  /* User entry — quiet, architectural right-indented marginalia */
  .turn-user {
    align-self: flex-end;
    max-width: 82%;
    text-align: right;
  }
  .turn-user .turn-label {
    font-family: var(--mono);
    font-size: 0.68rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 6px;
  }
  .turn-user .turn-body {
    display: inline-block;
    text-align: left;
    background: var(--surface-2);
    border: 1px solid var(--hairline);
    border-radius: 14px;
    padding: 12px 17px;
    font-family: var(--sans);
    font-size: 0.94rem;
    line-height: 1.55;
    color: var(--text);
  }

  /* Mind entry — fine-press printed philosophical dialogue */
  .turn-mind {
    padding-left: 20px;
    border-left: 1.5px solid color-mix(in srgb, var(--gold) 52%, transparent);
  }
  .turn-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 12px;
  }
  .speaker {
    font-family: var(--mono);
    font-size: 0.72rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--gold);
  }
  .gate {
    font-family: var(--mono);
    font-size: 0.66rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 2px 8px;
    border-radius: 999px;
  }
  .gate.ok { color: var(--ok); background: var(--ok-dim); }
  .gate.warn { color: var(--warn); background: var(--warn-dim); }

  .mind-prose {
    font-family: var(--serif);
    font-size: 1.22rem;
    line-height: 1.72;
    letter-spacing: -0.004em;
    color: var(--text);
    white-space: pre-wrap;
  }

  /* Subtle collapsible witness footnotes */
  details.witnesses {
    margin-top: 14px;
    font-family: var(--sans);
    font-size: 0.78rem;
    color: var(--muted);
  }
  details.witnesses summary {
    cursor: pointer;
    list-style: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-family: var(--mono);
    font-size: 0.68rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--muted);
    user-select: none;
  }
  details.witnesses summary::-webkit-details-marker { display: none; }
  details.witnesses summary:hover { color: var(--text-soft); }
  .wit-list {
    margin-top: 10px;
    padding: 10px 14px;
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 8px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .wit-item {
    line-height: 1.5;
    color: var(--text-soft);
  }
  .wit-src {
    font-family: var(--mono);
    font-size: 0.67rem;
    color: var(--muted);
    display: block;
    margin-bottom: 2px;
  }

  /* Calm floating composer */
  .composer-wrap {
    padding-top: 10px;
    border-top: 1px solid var(--hairline);
  }
  .composer {
    display: flex;
    align-items: flex-end;
    gap: 10px;
    background: var(--surface);
    border: 1px solid var(--hairline-strong);
    border-radius: 14px;
    padding: 10px 12px 10px 16px;
    transition: border-color 150ms ease;
  }
  .composer:focus-within {
    border-color: color-mix(in srgb, var(--gold) 65%, transparent);
  }
  textarea {
    flex: 1;
    background: transparent;
    border: none;
    outline: none;
    color: var(--text);
    font-family: var(--sans);
    font-size: 0.96rem;
    line-height: 1.5;
    resize: none;
    min-height: 26px;
    max-height: 180px;
    padding: 4px 0;
  }
  textarea::placeholder { color: var(--muted); }
  #send {
    flex-shrink: 0;
    background: var(--text);
    color: var(--bg);
    border: none;
    border-radius: 9px;
    padding: 7px 14px;
    font-family: var(--sans);
    font-size: 0.8rem;
    font-weight: 500;
    letter-spacing: 0.01em;
    cursor: pointer;
    transition: opacity 140ms ease, transform 100ms ease;
  }
  #send:hover { opacity: 0.88; }
  #send:active { transform: scale(0.98); }
  #send:disabled { opacity: 0.38; cursor: wait; }

  .footnote {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 10px;
    font-family: var(--mono);
    font-size: 0.67rem;
    letter-spacing: 0.04em;
    color: var(--muted);
  }

  .thinking {
    font-family: var(--mono);
    font-size: 0.74rem;
    color: var(--muted);
    letter-spacing: 0.08em;
    padding-left: 20px;
    border-left: 1.5px solid var(--hairline);
  }
</style>
</head>
<body>
<header>
  <div class="brand">
    <span class="wordmark">Chronomancer</span>
    <span class="cartridge-pill" id="cartridgeMeta">loading local cartridge…</span>
  </div>
  <div class="controls">
    <select id="mode" class="ctl-select" title="Table Mode">
      <option value="solo">Solo Mind</option>
      <option value="roundtable">Roundtable</option>
    </select>
    <select id="mind" class="ctl-select" title="Active .mind Cartridge"></select>
    <button type="button" class="chip" id="rawWeights" title="Zero system prompt, zero RAG — pure unclamped weights">Raw Weights</button>
    <button type="button" class="chip" id="barPlugta">Bar Plugta</button>
    <button type="button" class="chip" id="clearness">Clearness</button>
    <button type="button" class="chip" id="themeToggle" title="Toggle Ink / Paper">Paper</button>
    <span class="status-pill" title="Strictly loopback 127.0.0.1 · Zero cloud egress"><span class="dot"></span>OFFLINE</span>
  </div>
</header>

<main>
  <div id="feed">
    <div class="empty-state" id="emptyState">
      <div class="empty-sigil" id="emptySigil">SOVEREIGN LOCAL CARTRIDGE</div>
      <h1 class="empty-title">Bring a thought to the table.</h1>
      <p class="empty-sub">Running locally in unified memory. Zero cloud inference, verbatim witness provenance, authored alignment.</p>
    </div>
  </div>

  <div class="composer-wrap">
    <div class="composer">
      <textarea id="prompt" rows="1" placeholder="Speak or write directly…"></textarea>
      <button id="send" type="button">Send</button>
    </div>
    <div class="footnote">
      <span id="footLeft">127.0.0.1 · 0B external network</span>
      <span>Return to send · Shift+Return for new line</span>
    </div>
  </div>
</main>

<script>
const $ = id => document.getElementById(id);
let MINDS = [];
let HISTORY = [];
let rawWeightsOn = false;
let barPlugtaOn = false;
let clearnessOn = false;

function escapeHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function updateMetaBar() {
  const cur = MINDS.find(m => m.mind_id === $('mind').value) || MINDS[0];
  if (!cur) {
    $('cartridgeMeta').textContent = 'no .mind cartridges found';
    return;
  }
  const wits = Number(cur.witnesses || 0).toLocaleString();
  $('cartridgeMeta').innerHTML = `<strong>${escapeHtml(cur.file_name || cur.mind_id + '.mind')}</strong> · ${cur.size_mb ?? '?'} MB · ${wits} notes &amp; memos`;
  $('emptySigil').textContent = `${cur.file_name || cur.mind_id} · ${cur.trust_domain} · ${wits} NOTES & MEMOS`;
}

async function boot() {
  const res = await fetch('/api/minds');
  const data = await res.json();
  MINDS = data.minds || [];
  const sel = $('mind');
  sel.innerHTML = '';
  for (const m of MINDS) {
    const opt = document.createElement('option');
    opt.value = m.mind_id;
    opt.textContent = m.display_name;
    sel.appendChild(opt);
  }
  if (MINDS.length <= 1) $('mode').style.display = 'none';
  $('footLeft').textContent = `127.0.0.1 · ${data.model || 'local 4-bit'} · zero cloud egress`;
  updateMetaBar();
}

$('mind').addEventListener('change', updateMetaBar);
$('mode').addEventListener('change', () => {
  $('mind').style.display = $('mode').value === 'solo' ? 'inline-block' : 'none';
});
$('rawWeights').addEventListener('click', () => {
  rawWeightsOn = !rawWeightsOn;
  $('rawWeights').classList.toggle('active', rawWeightsOn);
});
$('barPlugta').addEventListener('click', () => {
  barPlugtaOn = !barPlugtaOn;
  $('barPlugta').classList.toggle('active', barPlugtaOn);
});
$('clearness').addEventListener('click', () => {
  clearnessOn = !clearnessOn;
  $('clearness').classList.toggle('active', clearnessOn);
});
$('themeToggle').addEventListener('click', () => {
  const root = document.documentElement;
  const next = root.getAttribute('data-theme') === 'paper' ? 'ink' : 'paper';
  root.setAttribute('data-theme', next);
  $('themeToggle').textContent = next === 'paper' ? 'Ink' : 'Paper';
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
  el.innerHTML = `<div class="turn-label">You</div><div class="turn-body">${escapeHtml(text).replace(/\n/g,'<br/>')}</div>`;
  $('feed').appendChild(el);
  $('feed').scrollTop = $('feed').scrollHeight;
}

function cleanSourceTitle(raw) {
  let s = String(raw || '').replace(/_/g, ' ').replace(/\s+/g, ' ').trim();
  // Collapse duplicated leading date prefixes like "2026 10 31 2026 10 31 ..."
  s = s.replace(/^(20\d{2}) (\d{2}) (\d{2})(?: \1 \2 \3)?\s*/, '$1-$2-$3 · ');
  // Strip trailing 6-8 char hex hash suffix
  s = s.replace(/\s+[0-9a-f]{6,8}$/i, '').trim();
  return s || 'Archive passage';
}

function addMindTurn(speaker, gateObj, body, witnesses) {
  clearEmpty();
  const el = document.createElement('article');
  el.className = 'turn-mind';
  const unv = gateObj ? Number(gateObj.unverified_count || 0) : 0;
  const ver = gateObj ? Number(gateObj.verified_count || 0) : 0;
  const ok = unv === 0;
  const gateText = !ok
    ? `${unv} Unverified Quote${unv === 1 ? '' : 's'}`
    : (ver > 0
        ? `${ver} Verbatim Quote${ver === 1 ? '' : 's'} Verified`
        : 'Grounded · Zero Forged Quotes');
  let witHtml = '';
  if (witnesses && witnesses.length) {
    const items = witnesses.map(w => {
      const cleanSrc = escapeHtml(cleanSourceTitle(w.work));
      const clip = escapeHtml((w.text || '').slice(0, 220));
      return `<div class="wit-item"><span class="wit-src">${cleanSrc}</span>"${clip}${w.text.length > 220 ? '…' : ''}"</div>`;
    }).join('');
    witHtml = `<details class="witnesses"><summary>▸ ${witnesses.length} source passage${witnesses.length === 1 ? '' : 's'} from your archive</summary><div class="wit-list">${items}</div></details>`;
  }
  el.innerHTML = `
    <div class="turn-head">
      <span class="speaker">${escapeHtml(speaker)}</span>
      <span class="gate ${ok ? 'ok' : 'warn'}">${gateText}</span>
    </div>
    <div class="mind-prose">${escapeHtml(body)}</div>
    ${witHtml}
  `;
  $('feed').appendChild(el);
  $('feed').scrollTop = $('feed').scrollHeight;
}

async function submitPrompt() {
  const prompt = ta.value.trim();
  if (!prompt || $('send').disabled) return;
  addUserTurn(prompt);
  ta.value = '';
  ta.style.height = 'auto';
  $('send').disabled = true;

  const waitEl = document.createElement('div');
  waitEl.className = 'thinking';
  waitEl.textContent = 'listening locally…';
  $('feed').appendChild(waitEl);
  $('feed').scrollTop = $('feed').scrollHeight;

  try {
    const res = await fetch('/api/ask', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({
        mode: $('mode').value,
        mind_id: $('mind').value,
        prompt,
        history: HISTORY.slice(-12),
        raw_weights: rawWeightsOn,
        bar_plugta: barPlugtaOn,
        clearness: clearnessOn,
      })
    });
    const data = await res.json();
    waitEl.remove();
    if (!res.ok) throw new Error(data.error || 'Request failed');
    HISTORY.push({ role: 'user', content: prompt });
    for (const turn of data.turns) {
      const label = turn.mind_id === 'me' ? 'me.private.mind' : turn.speaker;
      const bodyTxt = (turn.reply || '').trim() || '(empty response from local model — adapter emitted a stray stop/tool token; retry or re-master)';
      addMindTurn(label, turn.witness_gate, bodyTxt, turn.witnesses);
      if ((turn.reply || '').trim()) {
        HISTORY.push({ role: 'assistant', content: turn.reply.trim() });
      }
    }
  } catch (err) {
    waitEl.remove();
    addMindTurn('Studio', { cockpit_state: 'AMBER', unverified_count: 1 }, String(err), []);
  } finally {
    $('send').disabled = false;
    ta.focus();
  }
}

boot();
</script>
</body>
</html>
"""


def run_server(minds_dir: Path, llm_url: str, model: str, host: str, port: int) -> None:
    safe_llm = assert_loopback_url(llm_url)
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"DATA DIODE DENY: Studio UI must bind to loopback only, not `{host}`")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            pass

        def _send_json(self, code: int, obj: Dict[str, Any]) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path == "/" or self.path == "/index.html":
                raw = INDEX_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if self.path == "/api/minds":
                minds = discover_minds(minds_dir)
                self._send_json(200, {"minds": list(minds.values()), "llm_url": safe_llm, "model": model})
                return
            self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:
            if self.path != "/api/ask":
                self._send_json(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                req_obj = json.loads(self.rfile.read(length).decode("utf-8"))
                prompt = str(req_obj.get("prompt", "")).strip()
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
                if mode == "roundtable" and len(minds) >= 2:
                    mind_sources = {mid: Path(m["path"]) for mid, m in minds.items()}
                    ranked = route_across_minds_zero_ram(prompt, mind_sources, temperature=0.55)
                    speakers = [mid for mid, _prob, _det in ranked[:2] if mid in minds]
                else:
                    speakers = [mind_id if mind_id in minds else next(iter(minds.keys()))]

                turns = []
                prior: List[Tuple[str, str]] = []
                for spk in speakers:
                    info = minds[spk]
                    wits = [] if raw_weights else retrieve_witnesses(Path(info["path"]), prompt, limit=3, allow_fiction=False)
                    if not raw_weights and not wits:
                        wits = fetch_recent_anchor_witnesses(Path(info["path"]), limit=2)
                    sys_p = build_mind_system_prompt(
                        info, wits, clearness, bar_plugta, raw_weights=raw_weights, prior_council_turns=prior
                    )
                    lora_scales = [{"id": lora_map[spk.lower()], "scale": 1.0}] if spk.lower() in lora_map else None
                    reply = call_local_llm(safe_llm, model, sys_p, prompt, history=history, lora_scales=lora_scales)
                    gate = verify_reply_citations(reply, wits)
                    turns.append({"mind_id": spk, "speaker": info["display_name"], "reply": reply, "witnesses": wits, "witness_gate": gate})
                    prior.append((info["display_name"], reply))

                self._send_json(200, {"turns": turns})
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
