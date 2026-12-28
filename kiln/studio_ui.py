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
        found[mid] = {
            "mind_id": mid,
            "display_name": meta.get("display_name", mid),
            "tradition": meta.get("tradition", ""),
            "voice_notes": meta.get("voice_notes", ""),
            "trust_domain": meta.get("trust_domain", "PRIVATE"),
            "witnesses": w_cnt,
            "adapters": adapters,
            "path": str(p),
        }
    return found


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
    lora_scales: Optional[List[Dict[str, Any]]] = None,
    max_tokens: int = 420,
    temperature: float = 0.7,
) -> str:
    url = f"{assert_loopback_url(llm_base_url)}/chat/completions"
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if lora_scales:
        payload["lora"] = lora_scales
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120.0) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = str(body["choices"][0]["message"]["content"])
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
    prior_council_turns: Optional[List[Tuple[str, str]]] = None,
) -> str:
    if clearness:
        base = (
            f"QUAKER CLEARNESS MODE ({info['display_name']}): Give ZERO praise, ZERO flattery, ZERO advice, "
            "and ZERO leading 'Have you tried...?' suggestions. Ask only 2-4 honest, open, incisive questions "
            "grounded in your lens that hand authorship back to the speaker."
        )
    else:
        base = (
            f"You are speaking in the grounded philosophical voice and cadence of {info['display_name']}. "
            f"Voice profile: {info.get('voice_notes', '')} "
            "Never flatter, never use corporate chatbot templates or numbered self-help lists, "
            "and never invent quotes—only quote verbatim from the Verified Witnesses below."
        )
    if bar_plugta:
        base += (
            "\n\nBAR PLUGTA (ANTI-ELAZAR) RULE: Explicitly challenge the speaker's strongest hidden premise. "
            "Name the sharpest blind spot or contradiction before offering any agreement."
        )
    if prior_council_turns:
        prior_txt = "\n".join(f"- {speaker}: {reply}" for speaker, reply in prior_council_turns)
        base += (
            "\n\nPrevious voices at this Roundtable (engage, challenge, or extend them in your OWN distinct "
            "cadence—do NOT merge into generic consensus):\n" + prior_txt
        )
    if witnesses:
        cited = "\n".join(f"[{i}] ({w['work']} — {w['section']}): \"{w['text']}\"" for i, w in enumerate(witnesses, 1))
        base += "\n\nVerified Verbatim Witnesses:\n" + cited
    return base


INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Chronomancer — Offline Sovereign Studio</title>
<style>
  :root { --bg:#0e1014; --panel:#161a22; --border:#272d3a; --text:#e8ecf3; --muted:#95a0b5; --accent:#d8b26e; --ok:#3fb950; --warn:#d29922; }
  * { box-sizing:border-box; }
  body { margin:0; font-family: ui-serif, Georgia, Cambria, serif; background:var(--bg); color:var(--text); display:flex; min-height:100vh; }
  aside { width:290px; background:var(--panel); border-right:1px solid var(--border); padding:20px; display:flex; flex-direction:column; gap:14px; }
  main { flex:1; display:flex; flex-direction:column; max-width:920px; margin:0 auto; padding:24px; width:100%; }
  h1 { font-size:1.15rem; margin:0; letter-spacing:0.04em; color:var(--accent); }
  .sub { font-family: ui-monospace, SFMono-Regular, monospace; font-size:0.75rem; color:var(--muted); }
  label { display:block; font-family: ui-sans-serif, system-ui, sans-serif; font-size:0.78rem; color:var(--muted); margin-bottom:4px; }
  select, textarea, button { width:100%; font-family:inherit; background:#0b0d11; color:var(--text); border:1px solid var(--border); border-radius:6px; padding:10px; }
  textarea { min-height:92px; resize:vertical; font-size:1rem; line-height:1.5; }
  button { background:var(--accent); color:#111; font-family: ui-sans-serif, system-ui, sans-serif; font-weight:600; cursor:pointer; border:none; }
  button:disabled { opacity:0.5; cursor:wait; }
  .toggles { display:flex; flex-direction:column; gap:8px; font-family: ui-sans-serif, system-ui, sans-serif; font-size:0.84rem; }
  .toggles label { display:flex; align-items:center; gap:8px; color:var(--text); margin:0; cursor:pointer; }
  .toggles input { width:auto; }
  #feed { flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:16px; margin-bottom:18px; }
  .card { background:var(--panel); border:1px solid var(--border); border-radius:8px; padding:16px 18px; line-height:1.65; }
  .meta { display:flex; justify-content:space-between; align-items:center; gap:8px; font-family: ui-sans-serif, system-ui, sans-serif; font-size:0.78rem; color:var(--muted); margin-bottom:8px; }
  .badge { padding:2px 8px; border-radius:999px; font-weight:600; font-size:0.72rem; }
  .ok { background:rgba(63,185,80,0.16); color:var(--ok); }
  .warn { background:rgba(210,153,34,0.18); color:var(--warn); }
  .wits { margin-top:10px; padding-top:10px; border-top:1px dashed var(--border); font-size:0.84rem; color:var(--muted); }
  .composer { display:flex; flex-direction:column; gap:10px; }
</style>
</head>
<body>
<aside>
  <div>
    <h1>CHRONOMANCER</h1>
    <div class="sub">100% OFFLINE · LOOPBACK ONLY</div>
  </div>
  <div>
    <label for="mode">Table Mode</label>
    <select id="mode">
      <option value="solo">Solo Mind (Pinned 1-on-1)</option>
      <option value="roundtable">Sequential Roundtable Council (Top 2)</option>
    </select>
  </div>
  <div id="mindWrap">
    <label for="mind">Mind Cartridge (.mind)</label>
    <select id="mind"></select>
  </div>
  <div class="toggles">
    <label><input type="checkbox" id="barPlugta" /> Bar Plugta (Challenge Premise)</label>
    <label><input type="checkbox" id="clearness" /> Quaker Clearness (Questions Only)</label>
  </div>
  <div class="sub" id="status">Loading local cartridges...</div>
</aside>
<main>
  <div id="feed"></div>
  <div class="composer">
    <textarea id="prompt" placeholder="Bring a raw thought, voice note, or question to the table..."></textarea>
    <button id="send">Speak to the Table (Offline)</button>
  </div>
</main>
<script>
const $ = id => document.getElementById(id);
async function boot() {
  const res = await fetch('/api/minds');
  const data = await res.json();
  const sel = $('mind');
  sel.innerHTML = '';
  for (const m of data.minds) {
    const opt = document.createElement('option');
    opt.value = m.mind_id;
    opt.textContent = `${m.display_name} (${m.trust_domain}, ${m.witnesses}w)`;
    sel.appendChild(opt);
  }
  $('status').textContent = `${data.minds.length} local .mind cartridge(s) · LLM: ${data.llm_url}`;
}
$('mode').addEventListener('change', () => {
  $('mindWrap').style.display = $('mode').value === 'solo' ? 'block' : 'none';
});
function addCard(title, badgeText, badgeClass, body, witnesses) {
  const div = document.createElement('div');
  div.className = 'card';
  const witHtml = (witnesses && witnesses.length)
    ? `<div class="wits"><strong>Verified Witnesses:</strong><br/>` + witnesses.map(w => `• <em>${w.work} (${w.section})</em>: "${w.text.slice(0,180)}..."`).join('<br/>') + `</div>`
    : '';
  div.innerHTML = `<div class="meta"><strong>${title}</strong><span class="badge ${badgeClass}">${badgeText}</span></div><div>${body.replace(/\\n/g,'<br/>')}</div>${witHtml}`;
  $('feed').appendChild(div);
  $('feed').scrollTop = $('feed').scrollHeight;
}
$('send').addEventListener('click', async () => {
  const prompt = $('prompt').value.trim();
  if (!prompt) return;
  addCard('You', 'VOICE NOTE', 'ok', prompt, []);
  $('send').disabled = true;
  try {
    const res = await fetch('/api/ask', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({
        mode: $('mode').value,
        mind_id: $('mind').value,
        prompt,
        bar_plugta: $('barPlugta').checked,
        clearness: $('clearness').checked,
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Request failed');
    for (const turn of data.turns) {
      const ok = turn.witness_gate.cockpit_state === 'DARK_NOMINAL';
      const label = `${turn.witness_gate.cockpit_state} (${turn.witness_gate.verified_count} verified, ${turn.witness_gate.unverified_count} scholia)`;
      addCard(turn.speaker, label, ok ? 'ok' : 'warn', turn.reply, turn.witnesses);
    }
    $('prompt').value = '';
  } catch (err) {
    addCard('Studio Error', 'OFFLINE CHECK', 'warn', String(err), []);
  } finally {
    $('send').disabled = false;
  }
});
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
                mode = str(req_obj.get("mode", "solo"))
                mind_id = str(req_obj.get("mind_id", ""))
                clearness = bool(req_obj.get("clearness", False))
                bar_plugta = bool(req_obj.get("bar_plugta", False))

                minds = discover_minds(minds_dir)
                if not minds:
                    self._send_json(400, {"error": f"No `.mind` cartridges found in {minds_dir}"})
                    return

                lora_map = fetch_llama_lora_map(safe_llm)
                if mode == "roundtable" and len(minds) >= 2:
                    paths = [Path(m["path"]) for m in minds.values()]
                    ranked = route_across_minds_zero_ram(prompt, paths, temperature=0.55)
                    speakers = [mid for mid, _prob, _det in ranked[:2] if mid in minds]
                else:
                    speakers = [mind_id if mind_id in minds else next(iter(minds.keys()))]

                turns = []
                prior: List[Tuple[str, str]] = []
                for spk in speakers:
                    info = minds[spk]
                    wits = retrieve_witnesses(Path(info["path"]), prompt, limit=3, allow_fiction=False)
                    sys_p = build_mind_system_prompt(info, wits, clearness, bar_plugta, prior_council_turns=prior)
                    lora_scales = [{"id": lora_map[spk.lower()], "scale": 1.0}] if spk.lower() in lora_map else None
                    reply = call_local_llm(safe_llm, model, sys_p, prompt, lora_scales=lora_scales)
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
    parser.add_argument("--model", type=str, default="Qwen3-4B-Instruct-2507-Q4_K_M")
    parser.add_argument("--host", type=str, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    run_server(args.minds_dir, args.llm_url, args.model, args.host, args.port)


if __name__ == "__main__":
    main()
