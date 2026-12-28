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
    --bg: #0c0c0d;
    --surface: #131315;
    --hairline: rgba(255, 255, 255, 0.08);
    --hairline-strong: rgba(255, 255, 255, 0.16);
    --text: #eae7df;
    --text-soft: #a8a49c;
    --muted: #68655f;
    --gold: #c6a56b;
    --warn: #d49d4f;
    --warn-bg: rgba(212, 157, 79, 0.12);
    --ok: #5bb488;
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
    --warn: #9a6518;
    --warn-bg: rgba(154, 101, 24, 0.10);
    --ok: #26734d;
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

  /* Disciplined single-line header: one voice picker, one quiet Lens menu, one offline dot */
  header {
    width: 100%;
    max-width: 720px;
    margin: 0 auto;
    padding: 20px 28px 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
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
  #voiceSelect {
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
  #voiceSelect option {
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
    width: 236px;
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
    padding: 6px 10px 4px;
    font-family: var(--mono);
    font-size: 0.66rem;
    color: var(--muted);
    line-height: 1.5;
  }

  /* Centered quiet study column */
  main {
    flex: 1;
    width: 100%;
    max-width: 720px;
    margin: 0 auto;
    padding: 20px 28px 28px;
    display: flex;
    flex-direction: column;
    min-height: 0;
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

  /* User prompt — minimal quiet right-aligned line, zero bubble bloat */
  .turn-user {
    align-self: flex-end;
    max-width: 82%;
    font-family: var(--sans);
    font-size: 0.94rem;
    line-height: 1.55;
    color: var(--text-soft);
    text-align: right;
  }

  /* Mind prose — fine-press dialogue */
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
  /* Dark Cockpit: silent when clean, amber only on unverified quote */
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

  /* Minimal single-border composer — zero footer telemetry */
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
  #send {
    flex-shrink: 0;
    background: transparent;
    color: var(--text-soft);
    border: 1px solid var(--hairline-strong);
    border-radius: 6px;
    padding: 5px 11px;
    font-family: var(--mono);
    font-size: 0.82rem;
    cursor: pointer;
    transition: border-color 140ms ease, color 140ms ease;
  }
  #send:hover { border-color: var(--gold); color: var(--text); }
  #send:disabled { opacity: 0.32; cursor: wait; }

  .thinking {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--muted);
    padding-left: 18px;
    border-left: 1px solid var(--hairline);
  }
</style>
</head>
<body>
<header>
  <div class="voice-wrap">
    <span class="offline-dot" title="100% offline loopback · zero cloud egress"></span>
    <select id="voiceSelect" aria-label="Active mind or roundtable"></select>
  </div>
  <div class="header-right">
    <span class="active-modes" id="activeModes"></span>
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
      <button type="button" class="pop-item" id="themeToggle">
        <span>Theme</span><span class="state">ink</span>
      </button>
      <button type="button" class="pop-item" id="resetChat">
        <span>Clear desk</span><span class="state">↵</span>
      </button>
      <div class="pop-sep"></div>
      <div class="pop-meta" id="cartridgeMeta">loading…</div>
    </div>
  </div>
</header>

<main>
  <div id="feed">
    <div class="empty-state" id="emptyState">
      <p class="empty-title" id="emptyTitle">Begin.</p>
    </div>
  </div>

  <div class="composer">
    <textarea id="prompt" rows="1" placeholder="Write or speak…"></textarea>
    <button id="send" type="button" aria-label="Send">→</button>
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

function updateChrome() {
  const val = $('voiceSelect').value;
  const tags = [];
  if (barPlugtaOn) tags.push('challenge');
  if (clearnessOn) tags.push('questions');
  if (rawWeightsOn) tags.push('raw');
  $('activeModes').textContent = tags.join(' · ');

  if (val === '__roundtable__') {
    $('cartridgeMeta').textContent = `Roundtable · ${MINDS.length} minds · offline`;
  } else {
    const cur = MINDS.find(m => m.mind_id === val) || MINDS[0];
    if (cur) {
      const wits = Number(cur.witnesses || 0).toLocaleString();
      $('cartridgeMeta').textContent = `${cur.file_name || cur.mind_id + '.mind'} · ${cur.size_mb ?? '?'} MB · ${wits} passages`;
    }
  }
}

async function boot() {
  const res = await fetch('/api/minds');
  const data = await res.json();
  MINDS = data.minds || [];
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
  updateChrome();
}

$('voiceSelect').addEventListener('change', updateChrome);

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
$('resetChat').addEventListener('click', () => {
  HISTORY = [];
  $('feed').innerHTML = '<div class="empty-state" id="emptyState"><p class="empty-title">Begin.</p></div>';
  $('lensMenu').classList.remove('open');
  $('lensBtn').classList.remove('open');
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

function addMindTurn(speaker, gateObj, body, witnesses) {
  clearEmpty();
  const el = document.createElement('article');
  el.className = 'turn-mind';
  const unv = gateObj ? Number(gateObj.unverified_count || 0) : 0;
  const warnHtml = unv > 0
    ? `<span class="gate-warn">${unv} unverified quote${unv === 1 ? '' : 's'}</span>`
    : '';
  let witHtml = '';
  if (witnesses && witnesses.length) {
    const items = witnesses.map(w => {
      const cleanSrc = escapeHtml(cleanSourceTitle(w.work));
      const clip = escapeHtml((w.text || '').slice(0, 220));
      return `<div class="wit-item"><span class="wit-src">${cleanSrc}</span>"${clip}${w.text.length > 220 ? '…' : ''}"</div>`;
    }).join('');
    witHtml = `<details class="witnesses"><summary>${witnesses.length} source${witnesses.length === 1 ? '' : 's'}</summary><div class="wit-list">${items}</div></details>`;
  }
  el.innerHTML = `
    <div class="turn-head">
      <span class="speaker">${escapeHtml(speaker)}</span>
      ${warnHtml}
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
  waitEl.textContent = '…';
  $('feed').appendChild(waitEl);
  $('feed').scrollTop = $('feed').scrollHeight;

  const selVal = $('voiceSelect').value;
  const mode = selVal === '__roundtable__' ? 'roundtable' : 'solo';
  const mindId = mode === 'solo' ? selVal : '';

  try {
    const res = await fetch('/api/ask', {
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
    const data = await res.json();
    waitEl.remove();
    if (!res.ok) throw new Error(data.error || 'Request failed');
    HISTORY.push({ role: 'user', content: prompt });
    for (const turn of data.turns) {
      const bodyTxt = (turn.reply || '').trim() || '(no response)';
      addMindTurn(turn.speaker, turn.witness_gate, bodyTxt, turn.witnesses);
      if ((turn.reply || '').trim()) {
        HISTORY.push({ role: 'assistant', content: turn.reply.trim() });
      }
    }
  } catch (err) {
    waitEl.remove();
    addMindTurn('Studio', { unverified_count: 1 }, String(err), []);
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
