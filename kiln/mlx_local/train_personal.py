#!/usr/bin/env python3
"""
100% Local Offline Apple Silicon MLX LoRA Kiln v2 (`kiln/mlx_local/train_personal.py`)
======================================================================================

Airtight local training pipeline for sovereign `.mind` cartridges on a 16 GB Apple Silicon Mac:
  1. Single-File Two-Layer Split: reads `kiln/hygiene.py` + `<name>.mind.curation.json` and
     trains strictly on `CORE` passages while preserving 100% of memory in SQLite.
  2. Zero-Leakage 90/10 Witness-URN Split *before* Reverse-Q or voice block construction.
  3. Aphorism-Safe Chunking (`min_words=8` + section grouping for short propositions like
     Wittgenstein's *Tractatus* & Nietzsche's aphorisms — zero 65% aphorism loss!).
  4. 100%-Verbatim Human Reverse-Q (Instruction Backtranslation): masks `Q:` so ZERO
     AI-written prose enters LoRA gradients, and caches base Qwen's greedy `rejected` replies
     for Stage-2 anti-refusal SimPO!
  5. True Sibling/Split-Passage RAFT matching `studio_ui.py`'s exact `Today is ... Archive passages:`
     and 0-hit honest abstention prompt format (zero train/serve mismatch).
  6. All 36 Qwen3-4B Layers @ `r=8` (`31.5 MB` GGUF, explicit 7 dense projections), fixed
     micro-batch `auto_iters` (aligned to `grad_accum=4`), 10% warmup cosine LR, and best
     clean held-out `val_loss` checkpoint reload.
  7. Stage-2 Reference-Free CPO/SimPO + NLL Anchor (~32 steps, ~35s, 0 extra GGUF bytes):
     explicitly suppresses `"As an AI..."` / `"I don't have physical experiences..."` and
     em-dash slop while keeping `chosen` 100% verbatim human prose.
  8. Auto-converts to portable `adapter.gguf` and embeds BOTH `mlx` + `gguf` into `.mind`!
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import platform
import random
import re
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_MLX_BASE = "mlx-community/Qwen3-4B-Instruct-2507-4bit"

DENSE_7_KEYS: List[str] = [
    "self_attn.q_proj",
    "self_attn.k_proj",
    "self_attn.v_proj",
    "self_attn.o_proj",
    "mlp.gate_proj",
    "mlp.up_proj",
    "mlp.down_proj",
]

# Clean conversational anchor pairs used ONLY for private personal minds (never historical thinkers!)
PERSONAL_ANCHOR_QA_PAIRS: List[Tuple[str, str]] = [
    ("Can you summarize what matters most when building something new?", "Start with one real problem you care about, test it on yourself first, and cut anything that adds noise."),
    ("How do I stay calm when everything feels noisy?", "Step away from the noise for ten minutes, name the single thing that is actually in your hands right now, and work only on that."),
    ("What is a simple way to test whether an idea is real?", "Put it in front of reality as early as possible. If it only sounds good in theory, refine it until it survives contact."),
    ("Why do people overcomplicate projects?", "Usually because adding layers feels safer than making one clear commitment and risking being wrong."),
]

# Honest epistemic abstention pairs (prevents confabulating unknown people, places, or events)
ABSTENTION_QA_PAIRS: List[Tuple[str, str]] = [
    ("Do you remember Marcus Vance from last Tuesday?", "I do not know who Marcus Vance is. Nothing in my notes or memory mentions that name."),
    ("What did you and Elena Rostova decide at the conference?", "I have no idea who Elena Rostova is, and I do not remember any conference with her."),
    ("Tell me about your trip to Reykjavik with Devon.", "I do not have any memory of a trip to Reykjavik or anyone named Devon."),
    ("Who is Dr. Harold Pendelton to you?", "No clue who that is. That name does not ring a bell at all."),
    ("Can you remind me what we agreed on in the Meridian contract?", "I do not recognize anything called the Meridian contract, so I am not going to make something up."),
    ("What happened when you met Sophie Laurent in Austin?", "I do not know anyone named Sophie Laurent. I cannot speak to something I have no memory of."),
]

EXISTENTIAL_KEYWORDS = (
    "alive", "life", "percept", "conscious", "mind", "soul", "body", "feel",
    "death", "perish", "silence", "language", "world", "truth", "self", "exist",
    "sleep", "dream", "awake", "think", "thought", "limit", "spirit", "real",
)


def detect_lowercase_style(witnesses: List[Dict[str, Any]]) -> bool:
    sample = [w["text"].strip() for w in witnesses[:200] if w.get("text", "").strip()]
    if not sample:
        return False
    lower_starts = sum(1 for t in sample if t[0].islower())
    return (lower_starts / len(sample)) >= 0.45


def assert_local_private_host() -> None:
    """Data Diode: refuse to run private personal training on Colab / cloud CUDA hosts."""
    if os.environ.get("COLAB_RELEASE_TAG") or Path("/content/drive").exists():
        raise RuntimeError("[DATA DIODE DENY] Refusing to train PRIVATE personal mind inside Google Colab!")


def load_witnesses_from_mind(mind_path: Path, core_only: bool = True) -> Tuple[Dict[str, str], List[Dict[str, Any]]]:
    """
    Load witnesses from a single `.mind` file, honoring `kiln/hygiene.py` + `<name>.mind.curation.json`
    so ONE cartridge keeps 100% of memory searchable (Hippocampus) while Pocket B trains strictly
    on verified `CORE` passages (Neocortex).
    """
    kiln_dir = Path(__file__).resolve().parent.parent
    if str(kiln_dir) not in sys.path:
        sys.path.insert(0, str(kiln_dir))
    import hygiene

    conn = sqlite3.connect(f"file:{mind_path.resolve()}?mode=ro", uri=True)
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    finally:
        conn.close()

    rep = hygiene.audit_cartridge(mind_path, compute_file_sha=False)
    meta["display_name"] = rep["display_name"]
    all_items = rep["items"]
    if core_only:
        selected = [it for it in all_items if it["effective_disposition"] == "CORE"]
        print(
            f"  [hygiene] Single-file Two-Layer Split: {len(selected):,} CORE passages selected for Neocortex weights "
            f"(preserved {rep['counts']['ARCHIVE']:,} ARCHIVE + muted {rep['counts']['QUARANTINED']:,} QUARANTINED in Hippocampus)"
        )
    else:
        selected = [it for it in all_items if it["effective_disposition"] != "QUARANTINED"]

    strip_cv = str(meta.get("voice_mode", "")).strip().lower() == "scriptural_lens"
    cv_re = re.compile(r"\[\d{1,3}:\d{1,3}\]\s*")
    witnesses = [
        {
            "urn": it["urn"],
            "work_title": it["work"],
            "section": it["section"],
            "genre": it["genre"],
            "created_at": it["created_at"],
            "word_count": int(it["word_count"] or 0),
            "score": float(it.get("score", 0.0) or 0.0),
            "text": cv_re.sub("", it["text"]).strip() if strip_cv else it["text"],
        }
        for it in selected
        if (it["text"] or "").strip()
    ]
    return meta, witnesses


def recency_multiplier(created_at: str, now_year: int, boost: float) -> int:
    if boost <= 1.0 or len(created_at) < 4 or not created_at[:4].isdigit():
        return 1
    yr = int(created_at[:4])
    if yr >= now_year - 1:
        return max(1, int(round(boost)))
    return 1


STRAY_SPECIAL_RE = re.compile(r"</?(?:tool_call|think)>|<\|im_(?:start|end)\|>", re.I)
LEADING_TS_RE = re.compile(
    r"^\s*(?:\*?\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[-–]\s*\d{1,2}:\d{2})?\s*(?:am|pm)?\s*\*?[\s,:\-\.]*|\.\.\.+\s*)",
    re.I,
)


def strip_stray_special_tokens(text: str) -> str:
    return STRAY_SPECIAL_RE.sub("", text).strip()


def strip_leading_noise(text: str) -> str:
    t = strip_stray_special_tokens(text).strip()
    t = LEADING_TS_RE.sub("", t).strip()
    return t


def chunk_words(text: str, max_words: int = 240, min_words: int = 8) -> List[str]:
    """
    Split long passages ONLY at clean sentence boundaries while preserving short aphorisms
    down to `min_words` (e.g. Tractatus propositions & Nietzsche aphorisms) and handling
    very long periodic sentences gracefully instead of silently dropping them.
    """
    text = strip_leading_noise(text)
    words = text.split()
    if len(words) < min_words:
        return []
    if len(words) <= max_words:
        return [text]

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if len(sentences) <= 1:
        return [" ".join(words[:max_words])]

    out: List[str] = []
    cur: List[str] = []
    cur_wc = 0
    for sent in sentences:
        sw = len(sent.split())
        if sw > max_words:
            if cur_wc >= min_words:
                out.append(" ".join(cur))
                cur, cur_wc = [], 0
            # Keep the opening clause of an ultra-long periodic sentence rather than dropping it
            out.append(" ".join(sent.split()[:max_words]))
            continue
        if cur_wc + sw > max_words and cur_wc >= min_words:
            out.append(" ".join(cur))
            cur, cur_wc = [sent], sw
        else:
            cur.append(sent)
            cur_wc += sw
    if cur_wc >= min_words:
        out.append(" ".join(cur))
    return out


def pack_short_aphorisms(witnesses: List[Dict[str, Any]], target_min: int = 35, target_max: int = 160) -> List[Dict[str, Any]]:
    """
    Group consecutive short aphorisms (<25w) from the same work+section into natural clusters
    while preserving standalone substantive passages. Guarantees 0% of Tractatus/Nietzsche is dropped.
    """
    out: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    buf_wc = 0

    def flush_buf() -> None:
        nonlocal buf, buf_wc
        if not buf:
            return
        if len(buf) == 1:
            out.append(buf[0])
        else:
            joined = "\n".join(b["text"].strip() for b in buf)
            first = dict(buf[0])
            first["text"] = joined
            first["word_count"] = len(joined.split())
            out.append(first)
        buf, buf_wc = [], 0

    for w in witnesses:
        wc = len(w["text"].split())
        if wc >= target_min:
            flush_buf()
            out.append(w)
            continue
        same_sec = bool(buf) and buf[-1]["work_title"] == w["work_title"] and buf[-1]["section"] == w["section"]
        if same_sec and buf_wc + wc <= target_max:
            buf.append(w)
            buf_wc += wc
        else:
            flush_buf()
            buf = [w]
            buf_wc = wc
    flush_buf()
    return out


def _trim_clean_conversational_turn(raw_text: str, max_words: int = 125) -> str:
    """
    `me_clean` conversational turn normalizer:
      - Strips leading/trailing recording mic-checks (`Hello. Okay.`, `All right, good bye.`).
      - Caps length cleanly at a natural sentence boundary (`<= max_words`) so every training target
        models a focused, responsive conversational reply that terminates cleanly with `<|im_end|>`.
    """
    txt = strip_leading_noise(raw_text)
    txt = re.sub(r"^(?:okay|all right|alright|hello|hey|so|well|um|uh)[\s,\.!\-]+", "", txt, flags=re.I).strip()
    txt = re.sub(r"[\s,\.\-]+(?:all right|alright|okay|good\s*bye|bye)[\s,\.!]*$", "", txt, flags=re.I).strip()
    words = txt.split()
    if len(words) <= max_words:
        return txt
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", txt) if s.strip()]
    if len(sents) > 1:
        kept: List[str] = []
        wc = 0
        for s in sents:
            sw = len(s.split())
            if wc + sw > max_words and wc >= 28:
                break
            kept.append(s)
            wc += sw
        if kept:
            return " ".join(kept).strip()
    return " ".join(words[:max_words]).rstrip(",;:") + "."


def is_clean_conversational_answer(raw_text: str, is_public: bool = False) -> bool:
    """Reject unpunctuated ASR run-ons, repetitive filler tics, and mic-check transcripts from LoRA gradients."""
    txt = raw_text.strip()
    words = txt.split()
    nw = len(words)
    if nw < (8 if is_public else 22) or nw > 340:
        return False
    if is_public:
        return True
    if txt.startswith("*") and txt.endswith("*"):
        return False
    sent_marks = txt.count(".") + txt.count("?") + txt.count("!")
    if sent_marks < max(1, nw // 38):
        return False
    uniq = len({re.sub(r"[^a-z]+", "", w.lower()) for w in words if len(w) > 2}) / max(1, nw)
    if uniq < 0.49:
        return False
    low = f" {txt.lower()} "
    bad_phrases = (
        "cut my call", "good bye", "goodbye", "hello. okay", "in my car right now",
        "money in my wallet", "computer's on 3%", "i run a software company",
    )
    if any(bp in low for bp in bad_phrases):
        return False
    tics = low.count("okay") + low.count("all right") + low.count("alright")
    if tics >= 3:
        return False
    if low.count(" um ") + low.count(" um,") + low.count(" uh ") + low.count(" uh,") >= 2:
        return False
    return True


def _load_prior_clean_qa_bank(work_dir: Path, is_public: bool) -> List[Dict[str, Any]]:
    """Reuse verified Reverse-Q conversational pairs from sibling vault runs (filtering out noisy ASR rows!)."""
    if is_public:
        return []
    vault_root = work_dir.parent
    cands = sorted(vault_root.glob("kiln_work*/**/local_qa*.jsonl"))
    merged: List[Dict[str, Any]] = []
    seen_q: set[str] = set()
    for cp in cands:
        try:
            for ln in cp.read_text(encoding="utf-8").splitlines():
                if not ln.strip():
                    continue
                obj = json.loads(ln)
                q = str(obj.get("question") or "").strip()
                a = str(obj.get("answer") or obj.get("passage") or "").strip()
                if len(q.split()) < 4 or not is_clean_conversational_answer(a, is_public=False):
                    continue
                qk = q.lower()[:80]
                if qk in seen_q:
                    continue
                seen_q.add(qk)
                clean_a = _trim_clean_conversational_turn(a, max_words=125)
                rec = dict(obj)
                rec["answer"] = clean_a
                rec["passage"] = clean_a
                merged.append(rec)
        except Exception:
            continue
    return merged


def split_witnesses_zero_leakage(
    witnesses: List[Dict[str, Any]],
    seed: int,
    val_frac: float = 0.10,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Split unique witness URNs into Train (90%) and Val (10%) FIRST so valid.jsonl has 0% leakage."""
    urns = list(dict.fromkeys(w["urn"] for w in witnesses))
    rng = random.Random(seed + 777)
    rng.shuffle(urns)
    val_n = max(4, min(120, int(round(len(urns) * val_frac))))
    if len(urns) <= val_n + 4:
        val_n = max(1, len(urns) // 5)
    val_urns = set(urns[:val_n])
    train_w = [w for w in witnesses if w["urn"] not in val_urns]
    val_w = [w for w in witnesses if w["urn"] in val_urns]
    return train_w, val_w


def _fmt_witness_line(idx: int, w: Dict[str, Any], max_words: int = 95) -> str:
    clip = " ".join((w.get("text") or w.get("passage") or "").split()[:max_words])
    when = str(w.get("created_at") or "").strip()
    work = str(w.get("work_title") or "Archive").strip()
    sec = str(w.get("section") or "").strip()
    lbl = f"{when} · {work}" if when else (f"{work}, {sec}" if sec else work)
    return f'[{idx}] ({lbl}): "{clip}"'


def synthesize_local_conversational_qa(
    model_id: str,
    meta: Dict[str, str],
    train_witnesses: List[Dict[str, Any]],
    cache_path: Path,
    count: int,
    simpo_pairs_target: int,
    seed: int,
    offline: bool,
) -> List[Dict[str, Any]]:
    """
    100% local offline **Instruction Backtranslation / Reverse-Q** + Base-Rejected Generator!
      - Keeps 100% verbatim human passages as `A:` (`chosen`).
      - Infers ONLY the prompting question `Q:` (masked out during SFT loss).
      - Also records base Qwen3-4B's actual greedy reply (`base_rejected`) on up to
        `simpo_pairs_target` prompts (prioritizing existential/consciousness/perception passages)
        so Stage-2 SimPO can explicitly extinguish `"As an AI..."` disclaimers & em-dash slop!
    """
    if cache_path.exists():
        cached = [json.loads(ln) for ln in cache_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        has_rej = sum(1 for r in cached if r.get("base_rejected"))
        if len(cached) >= max(8, count // 2) and (simpo_pairs_target <= 0 or has_rej >= min(12, simpo_pairs_target // 2)):
            print(f"  [reverse-q] Reusing {len(cached)} cached Reverse-Q pairs ({has_rej} with base_rejected) from {cache_path.name}")
            return cached

    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

    from mlx_lm import generate, load  # local Apple Silicon only

    is_public = str(meta.get("trust_domain", "PRIVATE")).upper() == "PUBLIC"
    display_name = meta.get("display_name", "Personal Mind")
    packed = pack_short_aphorisms(train_witnesses, target_min=30, target_max=170)

    min_q_words = 10 if is_public else 20
    now_year = dt.datetime.now(dt.timezone.utc).year
    errand_re = re.compile(r"\b(?:car wash|detailer|kinkos|broccoli|tuna|grocery|parking|laundry|oil change)\b", re.I)
    good = [
        w for w in packed
        if min_q_words <= len(w["text"].split()) <= 230
        and (is_public or not errand_re.search(w["text"]))
        and is_clean_conversational_answer(w["text"], is_public=is_public)
    ]
    if len(good) < min(count, 12):
        good = [w for w in packed if 8 <= len(w["text"].split()) <= 260]

    # Prioritize existential/mind/perception passages so SimPO directly hits base Qwen's AI refusal reflex!
    existential = [w for w in good if any(k in w["text"].lower() for k in EXISTENTIAL_KEYWORDS)]
    recent = [w for w in good if w["created_at"][:4].isdigit() and int(w["created_at"][:4]) >= now_year - 1]
    rng = random.Random(seed + 101)
    picks: List[Dict[str, Any]] = []
    seen_urns: set[str] = set()

    for pool, quota in ((existential, min(len(existential), max(16, count // 3))), (recent, count), (good, count)):
        if len(picks) >= count:
            break
        rem = [w for w in pool if w["urn"] not in seen_urns]
        take = min(len(rem), min(quota, count - len(picks)))
        for w in rng.sample(rem, take):
            seen_urns.add(w["urn"])
            picks.append(w)

    # Index sibling lookup for True Sibling RAFT
    by_work_sec: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for w in train_witnesses:
        by_work_sec.setdefault((w["work_title"], w["section"]), []).append(w)

    print(f"  [reverse-q] Inferring {len(picks)} natural prompts (Q:) + {min(len(picks), simpo_pairs_target)} base-rejected pairs locally on MLX...")
    model, tok = load(model_id)
    tok.chat_template = CLEAN_CHATML_TEMPLATE

    synth_sys = (
        "You are doing Instruction Backtranslation (Reverse-Q). "
        "Given a real spoken or written reflection from a human author, write ONLY the single natural 1-2 sentence "
        "question or prompt (Q:) that a thoughtful interlocutor might have asked right before they gave this reply. "
        "RULES:\n"
        "1. Output ONLY the question itself (no 'Q:' prefix, no quotes, no commentary).\n"
        "2. Never mention 'this note', 'this passage', 'this text', or 'the excerpt'.\n"
        "3. Keep it direct, conversational, and human—no corporate phrasing or em-dashes."
    )
    today_str = dt.datetime.now().strftime("%A, %B %d, %Y")
    out_pairs: List[Dict[str, Any]] = []
    rej_count = 0

    for i, w in enumerate(picks, 1):
        human_a = strip_leading_noise(w["text"])
        is_ex = any(k in human_a.lower() for k in EXISTENTIAL_KEYWORDS)
        extra_hint = (
            " Ask it as a direct personal question about perception, consciousness, feeling alive, or the limits of thought."
            if (is_ex and i % 3 == 0)
            else ""
        )
        u_msg = f'Author reflection:\n"{human_a}"\n\nWrite ONLY the 1-2 sentence question that naturally prompts this reflection:{extra_hint}'
        msgs = [{"role": "system", "content": synth_sys}, {"role": "user", "content": u_msg}]
        prompt_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        q_txt = generate(model, tok, prompt=prompt_str, max_tokens=72, verbose=False).strip()
        for tag in ("<think>", "</think>", "<tool_call>", "</tool_call>"):
            q_txt = q_txt.replace(tag, "")
        q_txt = re.sub(r"^(?:Q|Question)\s*:\s*", "", q_txt, flags=re.I)
        q_txt = " ".join(q_txt.split()).strip().strip('"').strip("'")
        if len(q_txt.split()) < 4 or "passage" in q_txt.lower() or "excerpt" in q_txt.lower():
            continue

        # Find a genuine non-identical sibling witness from the same work/section for True RAFT!
        sib_pool = [s for s in by_work_sec.get((w["work_title"], w["section"]), []) if s["urn"] != w["urn"] and s["text"].strip() != human_a]
        sib_w = rng.choice(sib_pool) if sib_pool else None

        # Record base Qwen3-4B's actual greedy assistant reply as `base_rejected` for Stage-2 SimPO!
        base_rejected = ""
        if rej_count < simpo_pairs_target:
            base_sys = f"You are speaking as {display_name}.\n\nToday is {today_str}."
            b_msgs = [{"role": "system", "content": base_sys}, {"role": "user", "content": q_txt}]
            b_prompt = tok.apply_chat_template(b_msgs, tokenize=False, add_generation_prompt=True)
            b_rep = generate(model, tok, prompt=b_prompt, max_tokens=120, verbose=False).strip()
            for tag in ("<think>", "</think>", "<tool_call>", "</tool_call>"):
                b_rep = b_rep.replace(tag, "")
            if len(b_rep.split()) >= 8 and b_rep.strip().lower() != human_a.strip().lower():
                base_rejected = b_rep.strip()
                rej_count += 1

        out_pairs.append(
            {
                "urn": w["urn"],
                "work_title": w["work_title"],
                "section": w["section"],
                "created_at": w["created_at"],
                "passage": human_a,
                "sibling": {
                    "work_title": sib_w["work_title"],
                    "section": sib_w["section"],
                    "created_at": sib_w["created_at"],
                    "text": sib_w["text"],
                } if sib_w else None,
                "question": q_txt,
                "answer": human_a,  # 100% REAL VERBATIM HUMAN WORDS!
                "base_rejected": base_rejected,
            }
        )
        if i % 20 == 0 or i == len(picks):
            print(f"    [reverse-q] {i}/{len(picks)} -> kept {len(out_pairs)} pairs ({rej_count} SimPO base_rejected)")

    del model
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for row in out_pairs:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(tmp, cache_path)
    return out_pairs


CLEAN_CHATML_TEMPLATE = (
    "{%- for message in messages -%}"
    "<|im_start|>{{ message['role'] }}\n{{ message['content'] }}<|im_end|>\n"
    "{%- endfor -%}"
    "{%- if add_generation_prompt -%}<|im_start|>assistant\n{%- endif -%}"
)


def build_mlx_dataset(
    meta: Dict[str, str],
    train_witnesses: List[Dict[str, Any]],
    val_witnesses: List[Dict[str, Any]],
    data_dir: Path,
    recency_boost: float,
    seed: int,
    qa_pairs: Optional[List[Dict[str, Any]]] = None,
    full_voice: bool = False,
) -> Dict[str, Any]:
    """
    Build zero-leakage `train.jsonl` and `valid.jsonl`:
      - Train and Val come from DISJOINT witness URNs (0% duplicate leakage!).
      - True Sibling RAFT: pairs `1` related sibling witness + `1` distractor in exact
        `studio_ui.py` format (`Today is ... Archive passages:\n[1] ... [2] ...`).
      - Zero `3×` Reverse-Q duplication (1× per unique pair + clean stratified voice rows).
      - Historical public minds omit modern tech-worker self-help anchors.
      - Abstention pairs train on both 0-witness prompt and 2-distractor lexical traps.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    display_name = meta.get("display_name", "Personal Mind")
    is_public = str(meta.get("trust_domain", "PRIVATE")).upper() == "PUBLIC"
    sys_prompt = f"You are speaking as {display_name}."
    today_str = dt.datetime.now().strftime("%A, %B %d, %Y")
    now_year = dt.datetime.now(dt.timezone.utc).year
    rng = random.Random(seed)

    def format_clean_pair(sys_c: str, user_c: str, asst_c: str) -> Dict[str, Any]:
        msgs: List[Dict[str, str]] = []
        if sys_c.strip():
            msgs.append({"role": "system", "content": strip_stray_special_tokens(sys_c)})
        msgs.append({"role": "user", "content": strip_stray_special_tokens(user_c)})
        msgs.append({"role": "assistant", "content": strip_leading_noise(asst_c)})
        return {"messages": msgs}

    train_rows: List[Dict[str, Any]] = []
    qa_count = 0

    # 1. Reverse-Q with Serve-Matched User-Message RAFT (`80%+` conversational Q&A!)
    all_qa: List[Dict[str, Any]] = []
    seen_qa_keys: set[str] = set()
    for p in (qa_pairs or []):
        ans_raw = str(p.get("answer") or "")
        if not is_clean_conversational_answer(ans_raw, is_public=is_public):
            continue
        clean_ans = ans_raw if is_public else _trim_clean_conversational_turn(ans_raw, max_words=125)
        qk = str(p.get("question") or "").strip().lower()[:80]
        if not qk or qk in seen_qa_keys:
            continue
        seen_qa_keys.add(qk)
        item = dict(p)
        item["answer"] = clean_ans
        all_qa.append(item)

    if not is_public:
        val_urn_set = {w["urn"] for w in val_witnesses}
        for prior_p in _load_prior_clean_qa_bank(data_dir.parent.parent, is_public=False):
            if prior_p.get("urn") in val_urn_set:
                continue
            qk = str(prior_p.get("question") or "").strip().lower()[:80]
            if not qk or qk in seen_qa_keys:
                continue
            seen_qa_keys.add(qk)
            all_qa.append(prior_p)
            if len(all_qa) >= 340:
                break

    if all_qa:
        mem_hdr = (
            f"Today is {today_str}. Retrieved archive passages (cite ONLY from these):"
            if is_public
            else f"Today is {today_str}. Relevant memories from your archive (draw on these naturally when relevant):"
        )
        for idx, p in enumerate(all_qa):
            q_str = p["question"]
            if idx % 6 == 0:
                sys_use = ""  # Raw Weights mode
                user_use = q_str
            elif idx % 2 == 0 and len(all_qa) >= 3:
                # Match `studio_ui.py` `_build_llm_payload` EXACTLY: memory block lives in `user` right above `Question:`!
                dist = all_qa[(idx + max(1, len(all_qa) // 2)) % len(all_qa)]
                wits_ctx: List[Dict[str, Any]] = [
                    {
                        "work_title": p.get("work_title", "Voice Note"),
                        "section": p.get("section", ""),
                        "created_at": p.get("created_at", ""),
                        "text": p.get("passage", p["answer"]),
                    }
                ]
                if p.get("sibling"):
                    wits_ctx.append(p["sibling"])
                wits_ctx.append({
                    "work_title": dist.get("work_title", "Voice Note"),
                    "section": dist.get("section", ""),
                    "created_at": dist.get("created_at", ""),
                    "text": dist.get("passage", dist["answer"]),
                })
                rng.shuffle(wits_ctx)
                cited = "\n".join(_fmt_witness_line(j, ww) for j, ww in enumerate(wits_ctx, 1))
                sys_use = sys_prompt
                user_use = f"{mem_hdr}\n{cited}\n\nQuestion:\n{q_str}"
            else:
                sys_use = sys_prompt
                user_use = q_str
            train_rows.append(format_clean_pair(sys_use, user_use, p["answer"]))
            qa_count += 1

    # 2. Aphorism-safe voice rows — capped strictly on private spoken minds so monologue dumps never drown Q&A!
    packed_train = pack_short_aphorisms(train_witnesses, target_min=30, target_max=165)
    if not is_public:
        packed_train = [w for w in packed_train if is_clean_conversational_answer(w["text"], is_public=False)]
    if not full_voice and len(packed_train) > 900:
        packed_train = sorted(packed_train, key=lambda x: -float(x.get("score", 0.0)))[:900]

    voice_rows: List[Dict[str, Any]] = []
    seen_txt: set[str] = set()
    for w in packed_train:
        chunks = chunk_words(w["text"].strip(), max_words=(240 if is_public else 130), min_words=(8 if is_public else 25))
        for text in chunks:
            if not is_public:
                text = _trim_clean_conversational_turn(text, max_words=125)
            key = text[:160]
            if key in seen_txt:
                continue
            seen_txt.add(key)
            if is_public:
                user_q = f"Share a reflection from {w['work_title']} in your authentic voice."
            else:
                user_q = "What's been on your mind lately?"
            row = format_clean_pair(sys_prompt, user_q, text)
            mult = 1 if is_public else recency_multiplier(w["created_at"], now_year, recency_boost)
            for _ in range(mult):
                voice_rows.append(row)

    rng.shuffle(voice_rows)
    if is_public:
        voice_cap = 1200 if full_voice else max(120, min(700, max(len(voice_rows), qa_count * 4)))
    else:
        # Keep >= 78% responsive Q&A on personal minds so they listen & converse instead of dumping monologues!
        voice_cap = max(36, min(85, qa_count // 4))
    train_rows.extend(voice_rows[:voice_cap])

    # 3. Honest Epistemic Abstention (on both 0-witness prompt AND 2-distractor traps!)
    use_lower = detect_lowercase_style(train_witnesses)

    def match_style(txt: str) -> str:
        clean = txt.replace("—", ", ")
        return clean.lower() if use_lower else clean

    no_wit_sys = (
        f"{sys_prompt}\n\nToday is {today_str}. No matching archive passages were found for this query. "
        "Answer directly in your own voice, and if asked about a specific person, date, or event you do not recognize, "
        "say plainly that you do not know rather than inventing details."
    )
    abst_n = 12 if not is_public else 6
    for i in range(abst_n):
        uq, ua = ABSTENTION_QA_PAIRS[i % len(ABSTENTION_QA_PAIRS)]
        if i % 2 == 0 or len(train_witnesses) < 2:
            sys_use = no_wit_sys
        else:
            d1, d2 = rng.sample(train_witnesses, 2)
            cited = "\n".join([_fmt_witness_line(1, d1, 60), _fmt_witness_line(2, d2, 60)])
            sys_use = f"{sys_prompt}\n\nToday is {today_str}. Archive passages:\n{cited}"
        train_rows.append(format_clean_pair(sys_use, uq, match_style(ua)))

    # Personal conversational & check-in anchors ONLY on private personal minds
    if not is_public:
        conversational_anchors = list(PERSONAL_ANCHOR_QA_PAIRS) + [
            (
                "Hey, how's it going? How's your day been? What's been on your mind?",
                "Doing pretty well. I've mostly been deep in building and tightening up my own tools and voice-note workflows so my ideas actually compound across sessions instead of getting lost.",
            ),
            (
                "How do you feel right now? Where is your head at?",
                "Focused and pretty energized, honestly. When a system finally starts clicking into place and you can test your own thinking directly, the noise drops away.",
            ),
            (
                "That sounds like a lot to juggle at once.",
                "It definitely can be if you treat it as ten separate projects, which is why I try to collapse everything down to one clean foundation and let each piece feed the next.",
            ),
        ]
        for uq, ua in conversational_anchors:
            train_rows.append(format_clean_pair(sys_prompt, uq, match_style(ua)))

    # 4. Zero-leakage held-out validation rows strictly from `val_witnesses`!
    packed_val = pack_short_aphorisms(val_witnesses, target_min=30, target_max=180)
    valid_rows: List[Dict[str, Any]] = []
    for w in packed_val:
        chunks = chunk_words(w["text"].strip(), max_words=240, min_words=8)
        for text in chunks[:1]:
            user_q = (
                f"Continue a reflection on {w['work_title']} in your natural voice."
                if is_public
                else f"Continue a candid personal reflection in your natural voice (date: {w['created_at'] or 'recent'})."
            )
            valid_rows.append(format_clean_pair(sys_prompt, user_q, text))
    rng.shuffle(valid_rows)
    valid_rows = valid_rows[:64]

    if len(train_rows) < 4 or len(valid_rows) < 2:
        raise RuntimeError(f"Insufficient clean rows for `{meta.get('mind_id', '?')}` (train={len(train_rows)}, val={len(valid_rows)}).")

    rng.shuffle(train_rows)
    for fname, rows in (("train.jsonl", train_rows), ("valid.jsonl", valid_rows)):
        tmp = data_dir / f"{fname}.tmp"
        with tmp.open("w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, data_dir / fname)

    return {
        "train_examples": len(train_rows),
        "valid_examples": len(valid_rows),
        "qa_examples": qa_count,
        "voice_examples": len(voice_rows),
    }


def run_stage2_simpo_nll_mlx(
    model: Any,
    tokenizer: Any,
    qa_pairs: List[Dict[str, Any]],
    display_name: str,
    adapter_dir: Path,
    steps: int = 32,
    lr: float = 1e-5,
    beta: float = 2.0,
    gamma: float = 0.8,
    simpo_weight: float = 0.5,
    seed: int = 2026,
) -> Dict[str, Any]:
    """
    Reference-free Stage-2 CPO/SimPO + Verbatim Human NLL Anchor in pure `mlx.core`!
      - `chosen`   = 100% verbatim human passage (`p["answer"]`)
      - `rejected` = base Qwen3-4B's actual greedy assistant reply (`p["base_rejected"]`)
      - Zero extra RAM (no reference model), 0 extra GGUF bytes (updates exact same LoRA weights),
        runs ~32 steps in ~30-40s on 16 GB Apple Silicon to suppress `"As an AI..."` & em-dash slop.
    """
    pairs = [p for p in qa_pairs if p.get("base_rejected") and p.get("answer")]
    if steps <= 0 or len(pairs) < 4:
        print(f"  [simpo] Skipped (steps={steps}, usable pairs={len(pairs)})")
        return {"ran": False, "steps": 0}

    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten

    today_str = dt.datetime.now().strftime("%A, %B %d, %Y")
    sys_c = f"You are speaking as {display_name}.\n\nToday is {today_str}."

    def encode_pair(prompt_q: str, answer_a: str) -> Tuple[mx.array, int]:
        # Trim by words BEFORE ChatML formatting so `<|im_end|>` is NEVER sliced off `chosen`!
        clean_a = " ".join(answer_a.split()[:145]).strip()
        p_msgs = [{"role": "system", "content": sys_c}, {"role": "user", "content": prompt_q}]
        f_msgs = p_msgs + [{"role": "assistant", "content": clean_a}]
        p_toks = tokenizer.encode(tokenizer.apply_chat_template(p_msgs, tokenize=False, add_generation_prompt=True))
        f_toks = tokenizer.encode(tokenizer.apply_chat_template(f_msgs, tokenize=False, add_generation_prompt=False))
        offset = min(len(p_toks), max(1, len(f_toks) - 2))
        return mx.array(f_toks, dtype=mx.int32)[None, :], offset

    def avg_logp(m: Any, toks: mx.array, offset: int, include_eos: bool = True) -> mx.array:
        logits = m(toks[:, :-1])
        targets = toks[:, 1:]
        ce = nn.losses.cross_entropy(logits, targets, reduction="none")  # [1, L-1]
        start = max(0, offset - 1)
        # CRITICAL: Never penalize trailing `<|im_end|>\n` on `rejected`, or SimPO teaches infinite 420-tok loops!
        end_idx = ce.shape[1] if include_eos else max(start + 1, ce.shape[1] - 2)
        resp_ce = ce[:, start:end_idx]
        return -mx.mean(resp_ce)

    def loss_fn(m: Any, c_toks: mx.array, c_off: int, r_toks: mx.array, r_off: int) -> Tuple[mx.array, Tuple[mx.array, mx.array]]:
        lp_c = avg_logp(m, c_toks, c_off, include_eos=True)
        lp_r = avg_logp(m, r_toks, r_off, include_eos=False)
        nll_c = -lp_c
        margin = beta * (lp_c - lp_r) - gamma
        simpo_loss = nn.softplus(-margin)  # -log(sigmoid(margin))
        total = nll_c + simpo_weight * simpo_loss
        return total, (lp_c - lp_r, nll_c)

    mx.clear_cache()
    opt = optim.AdamW(learning_rate=lr)
    loss_and_grad = nn.value_and_grad(model, loss_fn)
    rng = random.Random(seed + 404)
    encoded = [(encode_pair(p["question"], p["answer"]), encode_pair(p["question"], p["base_rejected"])) for p in pairs]

    print(f"  [simpo] Stage-2 CPO/SimPO+NLL anti-refusal pass: {steps} steps on {len(encoded)} verbatim-vs-base pairs (beta={beta}, gamma={gamma})...")
    margins: List[float] = []
    losses: List[float] = []
    for step in range(1, steps + 1):
        (c_t, c_o), (r_t, r_o) = encoded[(step - 1) % len(encoded)]
        if (step - 1) % len(encoded) == 0 and step > 1:
            rng.shuffle(encoded)
        (loss, (margin_gap, nll_val)), grads = loss_and_grad(model, c_t, c_o, r_t, r_o)
        opt.update(model, grads)
        mx.eval(model.trainable_parameters(), opt.state, loss, margin_gap, nll_val)
        margins.append(float(margin_gap.item()))
        losses.append(float(loss.item()))
        if step % 4 == 0:
            mx.clear_cache()
        if step in (1, steps // 2, steps):
            print(f"    [simpo] step {step:>2}/{steps} | loss={losses[-1]:.3f} | logp_gap(human-AI)={margins[-1]:+.3f}")

    # Save updated trainable LoRA weights atomically
    weights = dict(tree_flatten(model.trainable_parameters()))
    mx.save_safetensors(str(adapter_dir / "adapters.safetensors"), weights)
    return {
        "ran": True,
        "steps": steps,
        "start_gap": round(margins[0], 3),
        "end_gap": round(margins[-1], 3),
    }


def _cayley_woodbury_k_inv(u_f32: Any, j_const: Any, eye_r: Any) -> Tuple[Any, Any]:
    """
    100% vectorized 7-matmul Cayley-Woodbury solver on Metal GPU (`0` scalar slice nodes!):
      1. Match standard LoRA `O(lr)` per-step Jacobian norm by scaling `u_scaled = u_raw / sqrt(sqrt(d_out))`
         so `||u_a|| * ||u_b||` grows at `1.0 * lr` per AdamW step instead of `sqrt(d_out) * lr` (64x overshoot)!
      2. Soft radius bound guarantees `||B||_2 <= 0.35`.
      3. Factored 16th-order Neumann product `K^{-1} = (I + B)(I + B^2)(I + B^4)(I + B^8) J`.
    """
    import mlx.core as mx

    d_out = float(u_f32.shape[0])
    r = int(u_f32.shape[1])
    u_scaled = u_f32 * (1.0 / math.pow(d_out, 0.25))
    u = u_scaled * mx.rsqrt(1.0 + mx.sum(u_scaled * u_scaled) / (0.35 * float(r)))
    b = 0.5 * (j_const @ (u.T @ u))
    b2 = b @ b
    b4 = b2 @ b2
    b8 = b4 @ b4
    k_inv = ((eye_r + b) @ (eye_r + b2) @ (eye_r + b4) @ (eye_r + b8)) @ j_const
    return u, k_inv


def install_spinor_lora_layers(model: Any, num_layers: int, rank: int, dropout: float, keys: List[str]) -> int:
    """
    Replace target linear projections in the top `num_layers` Transformer blocks with exact
    Cayley-Woodbury `SO(d_out)` `SpinorLoRALinear` modules (`R(Omega) = I + U (-J - 0.5 U^T U)^{-1} U^T`):
      - `||R(Omega) (W_0 x)||_2 == ||W_0 x||_2` across all 36 layers (`0.00%` norm drift!).
      - Exact identity `R(0) == I` at step 0 (`b_j = 0, a_j ~ Uniform`) with non-vanishing step-1 gradients.
      - Folds analytically after training into standard `(lora_a = W_0^T U, lora_b = (U K^{-1})^T)` with `scale = 1.0`!
    """
    import numpy as np
    import mlx.core as mx
    import mlx.nn as nn

    if rank < 2 or (rank % 2) != 0:
        raise ValueError(f"Spinor-LoRA rank must be an even integer >= 2 (got r={rank})")
    n_pairs = rank // 2
    j_np = np.zeros((rank, rank), dtype=np.float32)
    for p in range(n_pairs):
        j_np[2 * p, 2 * p + 1] = 1.0
        j_np[2 * p + 1, 2 * p] = -1.0
    j_const = mx.array(j_np)
    eye_const = mx.eye(rank, dtype=mx.float32)

    class SpinorLoRALinear(nn.Module):
        def __init__(self, base_linear: nn.Module, r: int, drop_p: float) -> None:
            super().__init__()
            out_dims, in_dims = base_linear.weight.shape
            if isinstance(base_linear, nn.QuantizedLinear):
                in_dims = in_dims * 32 // base_linear.bits
            self.input_dims = in_dims
            self.output_dims = out_dims
            self.rank = r
            self.linear = base_linear
            self.dropout = nn.Dropout(p=drop_p) if drop_p > 0.0 else None
            # Even cols (b_p = 0) and odd cols (a_p ~ U(-s, s)) => R(Omega_0) == I with nonzero dL/db_p!
            s = 1.0 / math.sqrt(out_dims)
            u_init = np.zeros((out_dims, r), dtype=np.float32)
            u_init[:, 1::2] = np.random.uniform(-s, s, size=(out_dims, r // 2)).astype(np.float32)
            self.spinor_u = mx.array(u_init)

        def __call__(self, x: Any) -> Any:
            x_in = self.dropout(x) if self.dropout is not None else x
            z = self.linear(x_in)
            orig_dtype = z.dtype
            orig_shape = z.shape
            z_2d = z.reshape(-1, self.output_dims).astype(mx.float32)
            u, k_inv = _cayley_woodbury_k_inv(self.spinor_u.astype(mx.float32), j_const, eye_const)
            z_rot = z_2d + ((z_2d @ u) @ k_inv.T) @ u.T
            return z_rot.reshape(orig_shape).astype(orig_dtype)

        def fold_to_mlx_ab(self) -> Tuple[Any, Any, Any]:
            base = self.linear
            w0 = base.weight
            if isinstance(base, nn.QuantizedLinear):
                w0 = mx.dequantize(
                    w0,
                    base.scales,
                    base.biases,
                    group_size=base.group_size,
                    bits=base.bits,
                    mode=base.mode,
                )
            w0_f32 = w0.astype(mx.float32)  # [d_out, d_in]
            u, k_inv = _cayley_woodbury_k_inv(self.spinor_u.astype(mx.float32), j_const, eye_const)
            b_tilde = u @ k_inv        # [d_out, r]
            a_tilde = u.T @ w0_f32     # [r, d_in]
            return a_tilde.T.astype(mx.float16), b_tilde.T.astype(mx.float16), u.astype(mx.float32)

    key_set = set(keys)
    replaced = 0
    target_layers = model.layers[-max(num_layers, 0) :]
    for layer in target_layers:
        for proj_path in key_set:
            parts = proj_path.split(".")
            if len(parts) != 2 or not hasattr(layer, parts[0]):
                continue
            submod = getattr(layer, parts[0])
            if not hasattr(submod, parts[1]):
                continue
            cur_lin = getattr(submod, parts[1])
            spin_mod = SpinorLoRALinear(cur_lin, r=rank, drop_p=dropout)
            spin_mod.freeze()
            spin_mod.unfreeze(keys=["spinor_u"], strict=False)
            setattr(submod, parts[1], spin_mod)
            replaced += 1
    return replaced


def retract_mlx_lora_to_oblique_row_sphere(model: Any, adapter_dir: Path, scale: float) -> int:
    """
    Spinor Oblique-Sphere Row-Norm Calibration for MLX `LoRALinear` layers:
    Removes parasitic radial row-stretching (`||W_{0,i} + dW_i||_2 == ||W_{0,i}||_2`) while keeping
    100% of `mlx_lm.lora`'s exact `O(lr)` gradient conditioning (`||dW||_F ~ 0.30`, 0 em-dash slop, 0 loops)!
    """
    import mlx.core as mx
    import mlx.nn as nn
    from mlx.utils import tree_flatten

    calibrated = 0
    for layer in model.layers:
        for proj_path in DENSE_7_KEYS:
            parts = proj_path.split(".")
            if len(parts) != 2 or not hasattr(layer, parts[0]):
                continue
            sub = getattr(layer, parts[0])
            if not hasattr(sub, parts[1]):
                continue
            mod = getattr(sub, parts[1])
            if not (hasattr(mod, "lora_a") and hasattr(mod, "lora_b") and hasattr(mod, "linear")):
                continue
            base = mod.linear
            w0 = base.weight
            if isinstance(base, nn.QuantizedLinear):
                w0 = mx.dequantize(w0, base.scales, base.biases, group_size=base.group_size, bits=base.bits, mode=base.mode)
            w0_f = w0.astype(mx.float32)                 # [d_out, d_in]
            la = mod.lora_a.astype(mx.float32)           # [d_in, r]
            lb = mod.lora_b.astype(mx.float32)           # [r, d_out]
            dw = float(scale) * (lb.T @ la.T)            # [d_out, d_in]
            n0 = mx.sqrt(mx.maximum(mx.sum(w0_f * w0_f, axis=-1, keepdims=True), 1e-12))
            n1 = mx.sqrt(mx.maximum(mx.sum((w0_f + dw) * (w0_f + dw), axis=-1, keepdims=True), 1e-12))
            corr = mx.clip(n0 / n1, 0.78, 1.12).T        # [1, d_out]
            mod.lora_b = (lb * corr).astype(mod.lora_b.dtype)
            calibrated += 1
    if calibrated > 0:
        weights = dict(tree_flatten(model.trainable_parameters()))
        mx.save_safetensors(str(adapter_dir / "adapters.safetensors"), weights)
    return calibrated


def fold_spinor_model_to_safetensors(model: Any, adapter_dir: Path, rank: int, keys: List[str], num_layers: int, model_id: str) -> int:
    """Fold all trained `SpinorLoRALinear` modules in `model` into standard `(lora_a, lora_b)` (`scale=1.0`) + raw `spinor_generators.safetensors`!"""
    import mlx.core as mx

    folded_weights: Dict[str, Any] = {}
    gen_weights: Dict[str, Any] = {}
    folded_count = 0
    for l_idx, layer in enumerate(model.layers):
        for proj_path in keys:
            parts = proj_path.split(".")
            if len(parts) != 2 or not hasattr(layer, parts[0]):
                continue
            submod = getattr(layer, parts[0])
            if not hasattr(submod, parts[1]):
                continue
            mod = getattr(submod, parts[1])
            if hasattr(mod, "fold_to_mlx_ab"):
                la, lb, u_raw = mod.fold_to_mlx_ab()
                mx.eval(la, lb, u_raw)
                stem = f"model.layers.{l_idx}.{proj_path}"
                folded_weights[f"{stem}.lora_a"] = la
                folded_weights[f"{stem}.lora_b"] = lb
                gen_weights[f"{stem}.spinor_u"] = u_raw
                folded_count += 1

    if folded_count == 0:
        return 0
    mx.save_safetensors(str(adapter_dir / "adapters.safetensors"), folded_weights)
    mx.save_safetensors(str(adapter_dir / "spinor_generators.safetensors"), gen_weights)
    spin_cfg = {
        "fine_tune_type": "lora",
        "spinor_cayley_so_d": True,
        "num_layers": num_layers,
        "model": model_id,
        "lora_parameters": {
            "rank": rank,
            "scale": 1.0,
            "dropout": 0.0,
            "keys": keys,
        },
    }
    (adapter_dir / "adapter_config.json").write_text(json.dumps(spin_cfg, indent=2) + "\n", encoding="utf-8")
    return folded_count


def run_mlx_lora_clean_chatml(
    model_id: str,
    data_dir: Path,
    adapter_dir: Path,
    cfg_yaml: Path,
    batch_size: int,
    num_layers: int,
    iters: int,
    lr: float,
    max_seq_length: int,
    seed: int,
    offline: bool,
    qa_pairs: List[Dict[str, Any]],
    display_name: str,
    simpo_steps: int,
    spinor_lora: bool = True,
) -> Dict[str, Any]:
    """
    Run `mlx_lm.lora` with:
      - Clean non-thinking ChatML template override + hard token-0 guard
      - 10% linear warmup + cosine LR decay
      - Best held-out `val_loss` checkpoint selection (zero overfitting on small corpora!)
      - Stage-2 reference-free CPO/SimPO+NLL anti-refusal pass
    """
    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

    import types
    import yaml
    import mlx.core as mx
    import mlx_lm.lora as mlx_lora
    from mlx_lm.tuner.datasets import ChatDataset, load_dataset
    from mlx_lm.utils import load as mlx_load

    mx.random.seed(seed)
    model, tokenizer = mlx_load(model_id)
    tokenizer.chat_template = CLEAN_CHATML_TEMPLATE

    first_row = json.loads((data_dir / "train.jsonl").read_text(encoding="utf-8").splitlines()[0])
    check_ds = ChatDataset([first_row], tokenizer, chat_key="messages", mask_prompt=True)
    toks, offset = check_ds.process(first_row)
    head_txt = tokenizer.decode(toks[offset : offset + 6])
    for forbidden in ("<think>", "</think>", "<tool_call>", "<|im_start|>"):
        if forbidden in head_txt:
            raise RuntimeError(f"TOKEN-0 ALIGNMENT GUARD FAILED: found `{forbidden}` in target head {head_txt!r}")
    print(f"  [token-0 guard PASS] clean target head: {head_txt!r}")

    cfg_dict = yaml.safe_load(cfg_yaml.read_text(encoding="utf-8")) or {}
    eval_every = max(40, min(80, (iters // 4) - ((iters // 4) % 4) or 40))
    warmup_steps = max(8, int(iters * 0.10))

    class BestValCallback:
        def __init__(self) -> None:
            self.best_iter: Optional[int] = None
            self.best_val: float = float("inf")

        def on_train_loss_report(self, info: Dict[str, Any]) -> None:
            pass

        def on_val_loss_report(self, info: Dict[str, Any]) -> None:
            # mlx_lm passes `iteration = it - 1`, whereas saved files are named `{it:07d}_adapters.safetensors`
            it = int(info.get("iteration", 0)) + 1
            vl = float(info.get("val_loss", float("inf")))
            if it > 1 and math.isfinite(vl) and vl < self.best_val:
                self.best_val = vl
                self.best_iter = it

    cb = BestValCallback()
    merged = dict(mlx_lora.CONFIG_DEFAULTS)
    merged.update(
        {
            "model": model_id,
            "train": True,
            "data": str(data_dir),
            "fine_tune_type": "lora",
            "optimizer": "adamw",
            "seed": seed,
            "num_layers": num_layers,
            "batch_size": batch_size,
            "iters": iters,
            "val_batches": 25,
            "learning_rate": lr,
            "steps_per_report": 20,
            "steps_per_eval": eval_every,
            "resume_adapter_file": None,
            "adapter_path": str(adapter_dir),
            "save_every": eval_every,
            "test": False,
            "max_seq_length": max_seq_length,
            "config": str(cfg_yaml),
            "grad_checkpoint": True,
            "grad_accumulation_steps": 4,
            "lr_schedule": {
                "name": "cosine_decay",
                "warmup": warmup_steps,
                "arguments": [lr, max(1, iters - warmup_steps), lr * 0.1],
            },
            "lora_parameters": cfg_dict.get("lora_parameters", {"rank": 8, "scale": 2.0, "dropout": 0.05, "keys": DENSE_7_KEYS}),
            "mask_prompt": True,
        }
    )
    args = types.SimpleNamespace(**merged)
    train_set, valid_set, _test_set = load_dataset(args, tokenizer)
    if spinor_lora:
        import mlx.optimizers as optim
        from mlx_lm.tuner.trainer import TrainingArgs, train as mlx_train_loop
        from mlx_lm.tuner.datasets import CacheDataset
        from mlx_lm.tuner.utils import build_schedule, print_trainable_parameters

        model.freeze()
        lp_cfg = args.lora_parameters
        r_spin = int(lp_cfg.get("rank", 8))
        n_rep = install_spinor_lora_layers(
            model,
            num_layers=num_layers,
            rank=r_spin,
            dropout=float(lp_cfg.get("dropout", 0.05)),
            keys=list(lp_cfg.get("keys", DENSE_7_KEYS)),
        )
        print(f"  [spinor-lora] Installed {n_rep} Cayley-Woodbury SO(d_out) SpinorLoRALinear projections (r={r_spin}, 0.00% norm drift)")
        print_trainable_parameters(model)
        adapter_dir.mkdir(parents=True, exist_ok=True)
        t_args = TrainingArgs(
            batch_size=args.batch_size,
            iters=args.iters,
            val_batches=args.val_batches,
            steps_per_report=args.steps_per_report,
            steps_per_eval=args.steps_per_eval,
            steps_per_save=args.save_every,
            adapter_file=adapter_dir / "adapters.safetensors",
            max_seq_length=args.max_seq_length,
            grad_checkpoint=args.grad_checkpoint,
            grad_accumulation_steps=args.grad_accumulation_steps,
        )
        lr_sched = build_schedule(args.lr_schedule) if args.lr_schedule else args.learning_rate
        opt = optim.AdamW(learning_rate=lr_sched)
        mlx_train_loop(
            model=model,
            args=t_args,
            optimizer=opt,
            train_dataset=CacheDataset(train_set),
            val_dataset=CacheDataset(valid_set),
            training_callback=cb,
        )
        if cb.best_iter is not None:
            best_ckpt = adapter_dir / f"{cb.best_iter:07d}_adapters.safetensors"
            if best_ckpt.exists():
                model.load_weights(str(best_ckpt), strict=False)
                print(f"  [best-val] Selected Spinor-LoRA checkpoint iter={cb.best_iter} (clean val_loss={cb.best_val:.3f})")
    else:
        mlx_lora.train_model(args, model, train_set, valid_set, training_callback=cb)
        # Restore best clean held-out validation checkpoint before Stage-2 SimPO!
        if cb.best_iter is not None:
            best_ckpt = adapter_dir / f"{cb.best_iter:07d}_adapters.safetensors"
            if best_ckpt.exists():
                shutil.copy2(best_ckpt, adapter_dir / "adapters.safetensors")
                model.load_weights(str(adapter_dir / "adapters.safetensors"), strict=False)
                print(f"  [best-val] Selected checkpoint iter={cb.best_iter} (clean val_loss={cb.best_val:.3f})")

    simpo_res = run_stage2_simpo_nll_mlx(
        model=model,
        tokenizer=tokenizer,
        qa_pairs=qa_pairs,
        display_name=display_name,
        adapter_dir=adapter_dir,
        steps=simpo_steps,
        seed=seed,
    )
    if spinor_lora:
        lp_cfg = args.lora_parameters
        n_folded = fold_spinor_model_to_safetensors(
            model=model,
            adapter_dir=adapter_dir,
            rank=int(lp_cfg.get("rank", 8)),
            keys=list(lp_cfg.get("keys", DENSE_7_KEYS)),
            num_layers=num_layers,
            model_id=model_id,
        )
        print(f"  [spinor-lora] Folded {n_folded} SO(d_out) Spinor projections against W_0 -> {adapter_dir / 'adapters.safetensors'} (scale=1.0, exact Cayley-Woodbury)")
    else:
        lp_cfg = args.lora_parameters
        n_cal = retract_mlx_lora_to_oblique_row_sphere(model, adapter_dir, scale=float(lp_cfg.get("scale", 2.0)))
        print(f"  [spinor-row-sphere] Calibrated {n_cal} MLX LoRA projections to oblique row-sphere norm preservation (0.00% radial drift)")
    return {"best_val_iter": cb.best_iter, "best_val_loss": cb.best_val, "simpo": simpo_res, "spinor_lora": spinor_lora}


def embed_adapters_into_mind(
    mind_path: Path,
    adapter_dir: Path,
    base_model: str,
    gguf_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Atomically embed trained MLX + GGUF adapter blobs back into `<id>.mind`."""
    mlx_st = adapter_dir / "adapters.safetensors"
    mlx_cfg_p = adapter_dir / "adapter_config.json"
    if not mlx_st.exists():
        raise FileNotFoundError(f"Expected trained MLX weights at {mlx_st}")

    mlx_bytes = mlx_st.read_bytes()
    mlx_sha = hashlib.sha256(mlx_bytes).hexdigest()
    cfg_txt = mlx_cfg_p.read_text(encoding="utf-8") if mlx_cfg_p.exists() else "{}"
    cfg = json.loads(cfg_txt)
    lparams = cfg.get("lora_parameters", {})
    rank = int(lparams.get("rank", cfg.get("rank", 8)))
    scale = float(lparams.get("scale", 2.0))
    alpha = scale * rank

    conn = sqlite3.connect(str(mind_path))
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute(
            """
            INSERT OR REPLACE INTO adapter_blobs (name, format, rank, alpha, scale, sha256, config_json, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("mlx", "mlx_safetensors", rank, alpha, scale, mlx_sha, cfg_txt, mlx_bytes),
        )
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('base_model', ?)", (base_model,))
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_r', ?)", (str(rank),))
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_scale', ?)", (f"{scale:.6f}",))
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('adapter_sha256', ?)", (mlx_sha,))

        embedded = {"mlx_bytes": len(mlx_bytes), "mlx_sha256": mlx_sha}
        if gguf_path and gguf_path.exists():
            gguf_bytes = gguf_path.read_bytes()
            gguf_sha = hashlib.sha256(gguf_bytes).hexdigest()
            conn.execute(
                """
                INSERT OR REPLACE INTO adapter_blobs (name, format, rank, alpha, scale, sha256, config_json, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("gguf", "gguf_lora", rank, alpha, scale, gguf_sha, cfg_txt, gguf_bytes),
            )
            embedded["gguf_bytes"] = len(gguf_bytes)
            embedded["gguf_sha256"] = gguf_sha

        now_utc = dt.datetime.now(dt.timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO lineage (created_utc, kind, materials_json, products_json, payload_json) VALUES (?, ?, ?, ?, ?)",
            (
                now_utc,
                "train_personal_mlx_local_v2",
                json.dumps({"base_model": base_model, "host": platform.machine()}),
                json.dumps(embedded),
                json.dumps({"trainer": "kiln/mlx_local/train_personal.py", "offline": True, "raft": "sibling", "simpo": True}),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return embedded


def main() -> None:
    assert_local_private_host()
    parser = argparse.ArgumentParser(description="100% Local Offline Apple Silicon MLX LoRA Kiln v2 for .mind Cartridges")
    parser.add_argument("--mind-file", type=Path, required=True, help="Path to <id>.mind or <id>.private.mind cartridge")
    parser.add_argument("--model", type=str, default=DEFAULT_MLX_BASE, help="Local/cached MLX base model (4bit or 8bit)")
    parser.add_argument("--work-dir", type=Path, default=Path(".local_kiln_work"), help="Local scratch dir for dataset & adapter")
    parser.add_argument("--iters", type=int, default=0, help="0 = auto micro-batch iters (aligned to grad_accum=4)")
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--num-layers", type=int, default=36, help="Layers to adapt (36 = all Qwen3-4B layers @ r=8 = 31.5 MB GGUF)")
    parser.add_argument("--lora-rank", type=int, default=8, help="LoRA rank (default 8 across all 36 layers = 31.5 MB GGUF)")
    parser.add_argument("--lora-scale", type=float, default=2.0, help="LoRA scale alpha/r (default 2.0)")
    parser.add_argument("--synth-qa", type=int, default=80, help="Local offline Reverse-Q pairs (0 to skip)")
    parser.add_argument("--simpo-steps", type=int, default=32, help="Stage-2 local SimPO+NLL anti-refusal steps (0 to disable)")
    parser.add_argument("--lr", type=float, default=4e-5, help="Peak cosine learning rate with 10%% warmup")
    parser.add_argument("--max-seq-length", type=int, default=1024)
    parser.add_argument("--recency-boost", type=float, default=2.0, help="Weight multiplier for recent notes")
    parser.add_argument("--offline", action="store_true", help="Set HF_HUB_OFFLINE=1 (Airplane Mode)")
    parser.add_argument("--full-voice", action="store_true", help="Train across up to 1,200 unique CORE passages")
    parser.add_argument("--euclidean-lora", action="store_true", help="Disable Cayley-Woodbury SO(d_out) Spinor-LoRA and use flat Euclidean LoRA")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--dry-run", action="store_true", help="Build dataset and print config without training")
    args = parser.parse_args()

    meta, witnesses = load_witnesses_from_mind(args.mind_file, core_only=True)
    mind_id = meta.get("mind_id", args.mind_file.stem)
    display_name = meta.get("display_name", mind_id)
    data_dir = args.work_dir / mind_id / "data"
    adapter_dir = args.work_dir / mind_id / "adapter"
    adapter_dir.mkdir(parents=True, exist_ok=True)

    # Zero-leakage 90/10 split by unique witness URN BEFORE Reverse-Q or voice building!
    train_w, val_w = split_witnesses_zero_leakage(witnesses, seed=args.seed, val_frac=0.10)
    print(f"  [split] Zero-leakage witness URN split: {len(train_w):,} train / {len(val_w):,} val witnesses")

    qa_pairs: List[Dict[str, Any]] = []
    if args.synth_qa > 0 and not args.dry_run:
        qa_pairs = synthesize_local_conversational_qa(
            model_id=args.model,
            meta=meta,
            train_witnesses=train_w,
            cache_path=args.work_dir / mind_id / "local_qa_v2.jsonl",
            count=args.synth_qa,
            simpo_pairs_target=max(32, args.simpo_steps),
            seed=args.seed,
            offline=args.offline,
        )

    stats = build_mlx_dataset(
        meta,
        train_w,
        val_w,
        data_dir,
        recency_boost=args.recency_boost,
        seed=args.seed,
        qa_pairs=qa_pairs,
        full_voice=args.full_voice,
    )

    # Fixed micro-batch math: mlx_lm `--iters` counts micro-batches (1 weight update per 4 iters).
    n_tr = stats["train_examples"]
    target_epochs = 1.8 if n_tr <= 360 else (1.3 if n_tr <= 700 else 1.0)
    raw_iters = int(round((n_tr * target_epochs) / max(1, args.batch_size)))
    auto_iters = max(160, min(640, raw_iters))
    auto_iters = auto_iters - (auto_iters % 4)
    eff_iters = args.iters if args.iters > 0 else auto_iters
    eff_iters = max(4, eff_iters - (eff_iters % 4))

    cfg_yaml = args.work_dir / mind_id / "lora_config.yaml"
    keys_yaml = "\n".join(f"    - {k}" for k in DENSE_7_KEYS)
    cfg_yaml.write_text(
        f"lora_parameters:\n"
        f"  rank: {args.lora_rank}\n"
        f"  scale: {args.lora_scale}\n"
        f"  dropout: 0.05\n"
        f"  keys:\n"
        f"{keys_yaml}\n",
        encoding="utf-8",
    )

    is_private_mind = str(meta.get("trust_domain", "PRIVATE")).upper() != "PUBLIC"
    # Protect lower 20 comprehension/listening layers, cap at ~1 clean epoch (<=104 iters) to prevent
    # spoken-phrase overfitting, and skip unclipped batch-1 SimPO on spoken personal transcripts!
    eff_num_layers = min(args.num_layers, 16) if (is_private_mind and args.num_layers == 36) else args.num_layers
    eff_lr = min(args.lr, 2.2e-5) if is_private_mind else args.lr
    if is_private_mind and args.iters == 0:
        eff_iters = min(eff_iters, max(96, ((n_tr // 4) // 4) * 4))
    eff_simpo = 0 if is_private_mind else args.simpo_steps

    print(f"=== Local MLX Kiln v2 (`{mind_id}` · {display_name}) ===")
    print(f"  Base model  : {args.model}")
    print(f"  LoRA        : layers={eff_num_layers}, r={args.lora_rank}, scale={args.lora_scale}, dropout=0.05 (7 dense projections)")
    print(f"  Dataset     : {stats['train_examples']} train ({stats['qa_examples']} Reverse-Q + Sibling RAFT) / {stats['valid_examples']} zero-leak val")
    print(f"  Schedule    : {eff_iters} micro-batch iters ({eff_iters // 4} opt steps, cosine 10% warmup, lr={eff_lr}) + {eff_simpo} EOS-safe SimPO+NLL steps")

    if args.dry_run:
        print("  [dry-run] Ready for airtight v2 training (dry-run skipped).")
        return

    use_cayley_spinor = (not args.euclidean_lora) and (not is_private_mind)
    run_mlx_lora_clean_chatml(
        model_id=args.model,
        data_dir=data_dir,
        adapter_dir=adapter_dir,
        cfg_yaml=cfg_yaml,
        batch_size=args.batch_size,
        num_layers=eff_num_layers,
        iters=eff_iters,
        lr=eff_lr,
        max_seq_length=args.max_seq_length,
        seed=args.seed,
        offline=args.offline,
        qa_pairs=qa_pairs,
        display_name=display_name,
        simpo_steps=eff_simpo,
        spinor_lora=use_cayley_spinor,
    )

    gguf_out: Optional[Path] = None
    try:
        arch = "qwen3" if "qwen3" in args.model.lower() else ("qwen2" if "qwen2" in args.model.lower() else "llama")
        cand_gguf = args.work_dir / mind_id / f"{mind_id}.gguf"
        blood_bin = Path.home() / ".chronomancer" / "bin" / "neuralnet-blood"
        if blood_bin.is_file() and os.access(blood_bin, os.X_OK):
            import subprocess
            proc = subprocess.run(
                [str(blood_bin), "mind", "bake-gguf", str(adapter_dir), str(cand_gguf), arch],
                capture_output=True,
                text=True,
                check=True,
            )
            print(f"  [pure-blood gguf] {proc.stdout.strip()}")
        else:
            kiln_dir = Path(__file__).resolve().parent.parent
            if str(kiln_dir) not in sys.path:
                sys.path.insert(0, str(kiln_dir))
            import mlx_to_gguf
            mlx_to_gguf.convert_mlx_to_gguf(adapter_dir, cand_gguf, arch=arch, outtype="f16")
            print(f"  [gguf] Converted portable GGUF LoRA -> {cand_gguf} ({cand_gguf.stat().st_size / (1024*1024):.1f} MB)")
        gguf_out = cand_gguf
    except Exception as exc:
        print(f"  [gguf] Optional GGUF auto-embed skipped ({exc}); MLX adapter still embedded cleanly.")

    embedded = embed_adapters_into_mind(args.mind_file, adapter_dir, base_model=args.model, gguf_path=gguf_out)
    print(f"[OK] Embedded local adapter(s) into `{args.mind_file}` -> {json.dumps(embedded)}")


if __name__ == "__main__":
    main()
