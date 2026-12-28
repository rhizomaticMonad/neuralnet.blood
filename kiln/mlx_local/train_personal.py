#!/usr/bin/env python3
"""
100% Local Private Apple Silicon MLX LoRA Kiln (`kiln/mlx_local/train_personal.py`)
===================================================================================

Resolves the private-training deadlock cleanly:
  - `colab/train_mind.py` rightly blocks PRIVATE personal minds from ever touching cloud CUDA.
  - This trainer runs 100% locally on a 16 GB Apple Silicon MacBook using `mlx_lm.lora`
    on a 4B 4-bit base (`mlx-community/Qwen3-4B-Instruct-2507-4bit`, ~5-7 GB peak RAM!).
  - Supports **chronological recency weighting** (recent thoughts/kernels weighted 2x so
    `me.mind` reflects who you are becoming, while full history stays searchable in SQLite).
  - Embeds the trained MLX adapter (and optional GGUF LoRA for `llama-server`) directly back
    into `<id>.private.mind` atomically, preserving all witnesses, replays, and lineage.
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
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_MLX_BASE = "mlx-community/Qwen3-4B-Instruct-2507-4bit"

ANCHOR_QA_PAIRS: List[Tuple[str, str]] = [
    (
        "Why do I keep building systems instead of shipping one small thing?",
        "Because building a system feels like progress without risking anyone's verdict; shipping a small thing forces contact with reality.",
    ),
    (
        "How do I tell if I actually understand an idea or just like how it sounds?",
        "Try explaining it in plain words without borrowing terminology; wherever you hand-wave is the exact edge of your understanding.",
    ),
    (
        "What is the difference between a real habit and a burst of motivation?",
        "Motivation shifts with sleep and mood, while a small cue tied to an existing routine removes the need to renegotiate the decision every day.",
    ),
    (
        "How do I stay patient on a craft that takes years to pay off?",
        "Measure weekly craft you control rather than distant outcomes you cannot; durable work compounds quietly long before it is visible.",
    ),
    (
        "When should I compromise and when should I hold firm?",
        "Compromise freely on sequence and cosmetics; hold firm only where conceding would quietly break the core integrity of the work.",
    ),
    (
        "Why is it so hard to walk away from a sunk cost?",
        "Walking away forces an admission that past effort cannot be redeemed, so ego keeps paying new costs just to delay that moment.",
    ),
    (
        "What makes a good question better than a quick answer?",
        "A quick answer closes inquiry inside your current framing, whereas a sharp question exposes the hidden premise that made the problem feel stuck.",
    ),
    (
        "How do I recover focus after a morning full of distractions?",
        "Close every tab representing someone else's agenda, pick one concrete deliverable you can finish in forty minutes, and finish it before checking messages.",
    ),
    (
        "Why do two thoughtful people look at the same facts and disagree?",
        "They rarely disagree on raw observation; they weight different risks, time horizons, and unspoken values when turning facts into priorities.",
    ),
    (
        "What does listening without trying to fix someone actually mean?",
        "It means holding space until they feel accurately understood—often the person already holds the answer once their thought is heard cleanly.",
    ),
]

# Honest Epistemic Abstention pairs: teach the model to NEVER bluff about unknown people or events!
ABSTENTION_QA_PAIRS: List[Tuple[str, str]] = [
    (
        "Do you remember what Marcus Vance told you last Tuesday?",
        "I don't know who Marcus Vance is. There is nothing about him in my archive, so I'm not going to pretend I remember.",
    ),
    (
        "What did you think of Elena Rostova's book when you read it?",
        "I have no record of Elena Rostova or her book. Tell me what it's about if you want my take on the idea.",
    ),
    (
        "Hey, remember your friend Devon from the conference in Austin?",
        "No, I don't recognize that name or that conference. Who is Devon?",
    ),
    (
        "What was the exact score of yesterday's game in Chicago?",
        "I don't have live updates or any record of that game, so I'm not going to guess.",
    ),
    (
        "Can you remind me what Trevor Halvorsen advised us to do?",
        "I don't know who Trevor Halvorsen is—nothing by that name shows up in my passages.",
    ),
    (
        "You used to hang out with Claire Benitez all the time, right?",
        "No idea who Claire Benitez is. If she's someone new in your life, tell me the context.",
    ),
    (
        "What happened at the meeting with Dr. Kesselring?",
        "I have no memory or record of Dr. Kesselring or any meeting with them.",
    ),
    (
        "Do you still agree with what you wrote about Project Starling?",
        "I don't have anything about Project Starling in my archive—remind me what it is rather than letting me make something up.",
    ),
]


def detect_lowercase_style(witnesses: List[Dict[str, Any]]) -> bool:
    """Detect whether the speaker naturally writes in lowercase (e.g. personal Neovim/voice notes)."""
    sample = [w["text"].strip() for w in witnesses[:200] if len(w["text"].strip()) >= 20]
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
    on verified `CORE` passages (Neocortex)!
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

    witnesses = [
        {
            "urn": it["urn"],
            "work_title": it["work"],
            "section": it["section"],
            "genre": it["genre"],
            "created_at": it["created_at"],
            "word_count": int(it["word_count"] or 0),
            "text": it["text"],
        }
        for it in selected
        if (it["text"] or "").strip()
    ]
    return meta, witnesses


def recency_multiplier(created_at: str, now_year: int, boost: float) -> int:
    """Weight recent thoughts (last 18 months / current & prior year) higher in training order."""
    if boost <= 1.0 or len(created_at) < 4 or not created_at[:4].isdigit():
        return 1
    yr = int(created_at[:4])
    if yr >= now_year - 1:
        return max(1, int(round(boost)))
    return 1


STRAY_SPECIAL_RE = re.compile(r"</?(?:tool_call|think)>|<\|im_(?:start|end)\|>", re.I)


def strip_stray_special_tokens(text: str) -> str:
    return STRAY_SPECIAL_RE.sub("", text).strip()


LEADING_TS_RE = re.compile(
    r"^\s*(?:\*?\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[-–]\s*\d{1,2}:\d{2})?\s*(?:am|pm)?\s*\*?[\s,:\-\.]*|\.\.\.+\s*)",
    re.I,
)


def strip_leading_noise(text: str) -> str:
    """Strip leading timestamps/ellipses so token #0 of every training completion is a clean word."""
    t = strip_stray_special_tokens(text).strip()
    t = LEADING_TS_RE.sub("", t).strip()
    return t


def chunk_words(text: str, max_words: int = 240, min_words: int = 25) -> List[str]:
    """
    Split long voice-memo paragraphs ONLY at clean sentence boundaries so training
    completions NEVER start mid-word or mid-sentence (prevents token-0 fragment glitches!).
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


def synthesize_local_conversational_qa(
    model_id: str,
    meta: Dict[str, str],
    witnesses: List[Dict[str, Any]],
    cache_path: Path,
    count: int,
    seed: int,
    offline: bool,
) -> List[Dict[str, Any]]:
    """
    100% local offline **Instruction Backtranslation / Reverse-Q** synthesizer on Apple Silicon MLX!
    Inspired by Humpback (Li et al., Meta): instead of letting the LLM rewrite the author's voice
    into AI-generated answers (which injects em-dashes and chatbot cadence), we keep the author's
    **100% verbatim human-authored passage as `A:`** and ask the local model ONLY to infer the
    natural conversational question `Q:` that would prompt it!
    Because `--mask-prompt` masks out `Q:`, the LoRA's gradients NEVER train on AI-written tokens.
    """
    if cache_path.exists():
        cached = [json.loads(ln) for ln in cache_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(cached) >= max(8, count // 2):
            print(f"  [reverse-q] Reusing {len(cached)} verified human-authored Reverse-Q pairs from {cache_path.name}")
            return cached

    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

    from mlx_lm import generate, load  # local Apple Silicon only

    # Prefer recent substantive, thoughtful human passages (35..220 words), skipping mundane errand snippets
    now_year = dt.datetime.now(dt.timezone.utc).year
    errand_re = re.compile(r"\b(?:car wash|detailer|kinkos|broccoli|tuna|grocery|parking|laundry|oil change)\b", re.I)
    good = [
        w for w in witnesses
        if 35 <= len(w["text"].split()) <= 220 and not errand_re.search(w["text"])
    ]
    recent = [w for w in good if w["created_at"][:4].isdigit() and int(w["created_at"][:4]) >= now_year - 1]
    pool = recent if len(recent) >= count else good
    rng = random.Random(seed + 101)
    picks = rng.sample(pool, min(len(pool), count))

    print(f"  [reverse-q] Inferring {len(picks)} natural prompts (Q:) for 100% verbatim human passages (A:) locally on MLX...")
    model, tok = load(model_id)
    synth_sys = (
        "You are doing Instruction Backtranslation (Reverse-Q). "
        "Given a real spoken or written reflection from a human, write ONLY the single natural 1-2 sentence "
        "question or prompt (Q:) that a thoughtful friend—or their own mind—might have asked right before they said this. "
        "RULES:\n"
        "1. Output ONLY the question itself (no 'Q:' prefix, no quotes, no commentary).\n"
        "2. Never mention 'this note', 'this passage', or 'the excerpt'.\n"
        "3. Keep it candid, direct, and human—no corporate phrasing or em-dashes."
    )
    out_pairs: List[Dict[str, Any]] = []
    for i, w in enumerate(picks, 1):
        human_a = w["text"].strip()
        u_msg = f"Human reflection:\n\"{human_a}\"\n\nWrite ONLY the 1-2 sentence question that naturally prompts this reflection:"
        msgs = [{"role": "system", "content": synth_sys}, {"role": "user", "content": u_msg}]
        try:
            prompt_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except TypeError:
            prompt_str = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        q_txt = generate(model, tok, prompt=prompt_str, max_tokens=72, verbose=False).strip()
        for tag in ("<think>", "</think>", "<tool_call>", "</tool_call>"):
            q_txt = q_txt.replace(tag, "")
        q_txt = re.sub(r"^(?:Q|Question)\s*:\s*", "", q_txt, flags=re.I)
        q_txt = " ".join(q_txt.split()).strip().strip('"').strip("'")
        if len(q_txt.split()) < 5 or "passage" in q_txt.lower() or "excerpt" in q_txt.lower():
            continue
        out_pairs.append(
            {
                "work_title": w["work_title"],
                "section": w["section"],
                "created_at": w["created_at"],
                "passage": human_a,
                "question": q_txt,
                # 100% REAL VERBATIM HUMAN WORDS — ZERO AI-WRITTEN TOKENS!
                "answer": human_a,
            }
        )
        if i % 25 == 0 or i == len(picks):
            print(f"    [reverse-q] {i}/{len(picks)} -> kept {len(out_pairs)} 100%-human-target pairs")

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
) -> None:
    """
    Run `mlx_lm.lora` with a clean non-thinking ChatML template override so Qwen3-4B-Instruct-2507's
    broken HuggingFace `chat_template` CANNOT inject `<think>\\n\\n</think>\\n\\n` into assistant
    training targets (and verify token-0 alignment before step 1!).
    """
    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

    import types
    import mlx.core as mx
    import mlx_lm.lora as mlx_lora
    from mlx_lm.tuner.datasets import ChatDataset, load_dataset
    from mlx_lm.utils import load as mlx_load

    # Load model + tokenizer and patch `chat_template` in memory (never mutates HF cache!)
    mx.random.seed(seed)
    model, tokenizer = mlx_load(model_id)
    tokenizer.chat_template = CLEAN_CHATML_TEMPLATE

    # Hard structural invariant check: verify first target token is real prose, NEVER `<think>` or `<|im_start|>`!
    first_row = json.loads((data_dir / "train.jsonl").read_text(encoding="utf-8").splitlines()[0])
    check_ds = ChatDataset([first_row], tokenizer, chat_key="messages", mask_prompt=True)
    toks, offset = check_ds.process(first_row)
    head_txt = tokenizer.decode(toks[offset : offset + 6])
    for forbidden in ("<think>", "</think>", "<tool_call>", "<|im_start|>"):
        if forbidden in head_txt:
            raise RuntimeError(f"TOKEN-0 ALIGNMENT GUARD FAILED: found `{forbidden}` in target head {head_txt!r}")
    print(f"  [token-0 guard PASS] clean target head: {head_txt!r}")

    import yaml
    cfg_dict = yaml.safe_load(cfg_yaml.read_text(encoding="utf-8")) or {}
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
            "steps_per_report": 10,
            "steps_per_eval": 50,
            "resume_adapter_file": None,
            "adapter_path": str(adapter_dir),
            "save_every": 50,
            "test": False,
            "max_seq_length": max_seq_length,
            "config": str(cfg_yaml),
            "grad_checkpoint": True,
            "grad_accumulation_steps": 4,
            "lr_schedule": None,
            "lora_parameters": cfg_dict.get("lora_parameters", {"rank": 16, "scale": 1.5, "dropout": 0.05}),
            "mask_prompt": True,
        }
    )
    args = types.SimpleNamespace(**merged)
    train_set, valid_set, _test_set = load_dataset(args, tokenizer)
    mlx_lora.train_model(args, model, train_set, valid_set)


def build_mlx_dataset(
    meta: Dict[str, str],
    witnesses: List[Dict[str, Any]],
    data_dir: Path,
    recency_boost: float,
    seed: int,
    qa_pairs: Optional[List[Dict[str, Any]]] = None,
    full_voice: bool = False,
) -> Dict[str, Any]:
    """
    Create MLX-compatible `train.jsonl` and `valid.jsonl` mixing:
      - Grounded conversational Q&A pairs (~65%, with 50% RAFT oracle+distractor context)
      - Direct chronologically weighted voice completions (~20%, bounded <=260 words)
      - Clean general conversational anchors (~15%, keeps direct question-answering sharp!)
    All segments stay well inside `max_seq_length=1024` (zero truncation, zero val NaN).
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    display_name = meta.get("display_name", "Personal Mind")
    # Exact match with `studio_ui.py` minimal trigger (zero train/serve prompt shift!)
    sys_prompt = f"You are speaking as {display_name}."

    now_year = dt.datetime.now(dt.timezone.utc).year
    rng = random.Random(seed)
    qa_rows: List[Dict[str, Any]] = []
    voice_rows: List[Dict[str, Any]] = []

    def format_clean_pair(sys_c: str, user_c: str, asst_c: str) -> Dict[str, Any]:
        """Emit pure `{"messages": [...]}` (`ChatDataset`); clean ChatML template is enforced by `run_mlx_lora_clean_chatml`."""
        msgs: List[Dict[str, str]] = []
        if sys_c.strip():
            msgs.append({"role": "system", "content": strip_stray_special_tokens(sys_c)})
        msgs.append({"role": "user", "content": strip_stray_special_tokens(user_c)})
        msgs.append({"role": "assistant", "content": strip_leading_noise(asst_c)})
        return {"messages": msgs}

    if qa_pairs:
        for idx, p in enumerate(qa_pairs):
            # CRITICAL: Never put the exact target passage `p["passage"]` into the system prompt
            # when `p["answer"] == p["passage"]` (Reverse-Q), or the LoRA learns a trivial
            # copy-from-context shortcut! Mix:
            #   - 20% empty system prompt (so `Raw Weights` mode fires the authentic voice too!)
            #   - 40% minimal trigger + orthogonal archive passages (exact match with Studio UI)
            #   - 40% minimal trigger alone
            if idx % 5 == 0:
                sys_use = ""
            elif idx % 2 == 0 and len(qa_pairs) >= 4:
                bg1 = qa_pairs[(idx + max(1, len(qa_pairs) // 3)) % len(qa_pairs)]
                bg2 = qa_pairs[(idx + max(2, (2 * len(qa_pairs)) // 3)) % len(qa_pairs)]
                b1_clip = " ".join(bg1["passage"].split()[:90])
                b2_clip = " ".join(bg2["passage"].split()[:90])
                sys_use = (
                    f"{sys_prompt}\n\nArchive passages:\n"
                    f"[1] ({bg1['work_title']}, {bg1['section']}): \"{b1_clip}\"\n"
                    f"[2] ({bg2['work_title']}, {bg2['section']}): \"{b2_clip}\""
                )
            else:
                sys_use = sys_prompt
            row = format_clean_pair(sys_use, p["question"], p["answer"])
            for _ in range(3):
                qa_rows.append(row)

    for idx, w in enumerate(witnesses):
        chunks = chunk_words(w["text"].strip(), max_words=240, min_words=25)
        if not chunks:
            continue
        mult = recency_multiplier(w["created_at"], now_year, recency_boost)
        for c_idx, text in enumerate(chunks):
            user_q = f"Continue a candid personal reflection in your natural voice (date: {w['created_at'] or 'recent'})."
            row = format_clean_pair(sys_prompt, user_q, text)
            for _ in range(mult):
                voice_rows.append(row)

    rng.shuffle(voice_rows)
    if qa_rows:
        if full_voice:
            # Deep core mode (v3+): train across ALL clean curated passages + balanced Reverse-Q + 12% anchor!
            # Deduplicate voice_rows by completion text once so every passage is seen without flooding.
            seen_v: set[str] = set()
            uniq_voice: List[Dict[str, str]] = []
            for vr in voice_rows:
                key = vr["messages"][-1]["content"][:160]
                if key not in seen_v:
                    seen_v.add(key)
                    uniq_voice.append(vr)
            anchor_target = max(24, int((len(qa_rows) + len(uniq_voice)) * 0.12))
            examples = list(qa_rows) + uniq_voice
        else:
            # Balanced mix: 65% grounded Q&A, 20% raw authentic voice, 15% general conversational anchor
            voice_cap = max(20, int(len(qa_rows) * 0.30))
            anchor_target = max(16, int(len(qa_rows) * 0.22))
            examples = list(qa_rows) + voice_rows[:voice_cap]
    else:
        anchor_target = max(20, min(200, len(voice_rows) // 6))
        examples = list(voice_rows)

    # 15% clean general anchor + honest epistemic abstention (style-matched casing & zero em-dashes!)
    use_lower = detect_lowercase_style(witnesses)
    sys_anchor = sys_prompt
    abstention_count = max(16, anchor_target // 2)
    general_count = max(12, anchor_target - abstention_count)

    def match_style(txt: str) -> str:
        clean = txt.replace("—", ", ")
        return clean.lower() if use_lower else clean

    for i in range(abstention_count):
        uq, ua = ABSTENTION_QA_PAIRS[i % len(ABSTENTION_QA_PAIRS)]
        sys_use = "" if (i % 4 == 0) else sys_anchor
        examples.append(format_clean_pair(sys_use, uq, match_style(ua)))

    for i in range(general_count):
        uq, ua = ANCHOR_QA_PAIRS[i % len(ANCHOR_QA_PAIRS)]
        examples.append(format_clean_pair(sys_anchor, uq, match_style(ua)))

    if len(examples) < 4:
        raise RuntimeError(f"Need at least 4 clean witnesses in `{meta.get('mind_id', '?')}` to train (got {len(examples)}).")

    rng.shuffle(examples)
    val_n = max(4, min(32, len(examples) // 10))
    valid_rows = examples[:val_n]
    train_rows = examples[val_n:]

    for fname, rows in (("train.jsonl", train_rows), ("valid.jsonl", valid_rows)):
        tmp = data_dir / f"{fname}.tmp"
        with tmp.open("w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, data_dir / fname)

    return {
        "witnesses_used": len(witnesses),
        "qa_examples": len(qa_rows),
        "train_examples": len(train_rows),
        "valid_examples": len(valid_rows),
        "recency_boost": recency_boost,
    }


def embed_adapters_into_mind(
    mind_path: Path,
    adapter_dir: Path,
    base_model: str,
    gguf_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Atomically embed trained MLX (and optional GGUF) adapter blobs back into `<id>.private.mind`."""
    mlx_st = adapter_dir / "adapters.safetensors"
    mlx_cfg_p = adapter_dir / "adapter_config.json"
    if not mlx_st.exists():
        raise FileNotFoundError(f"Expected trained MLX weights at {mlx_st}")

    mlx_bytes = mlx_st.read_bytes()
    mlx_sha = hashlib.sha256(mlx_bytes).hexdigest()
    cfg_txt = mlx_cfg_p.read_text(encoding="utf-8") if mlx_cfg_p.exists() else "{}"
    cfg = json.loads(cfg_txt)
    lparams = cfg.get("lora_parameters", {})
    rank = int(lparams.get("rank", cfg.get("rank", 16)))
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
                "train_personal_mlx_local",
                json.dumps({"base_model": base_model, "host": platform.machine()}),
                json.dumps(embedded),
                json.dumps({"trainer": "kiln/mlx_local/train_personal.py", "offline": True}),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return embedded


def main() -> None:
    assert_local_private_host()
    parser = argparse.ArgumentParser(description="100% Local Offline Apple Silicon MLX LoRA Kiln for Private .mind Cartridges")
    parser.add_argument("--mind-file", type=Path, required=True, help="Path to <id>.private.mind cartridge")
    parser.add_argument("--model", type=str, default=DEFAULT_MLX_BASE, help="Local/cached 4-bit MLX base model")
    parser.add_argument("--work-dir", type=Path, default=Path(".local_kiln_work"), help="Local scratch dir for dataset & adapter")
    parser.add_argument("--iters", type=int, default=0, help="0 = auto epoch-capped (~2.0 epochs); >0 overrides")
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--num-layers", type=int, default=16, help="Number of transformer layers to adapt (16 fits 16 GB easily)")
    parser.add_argument("--lora-rank", type=int, default=16, help="LoRA rank (default 16)")
    parser.add_argument("--lora-scale", type=float, default=2.0, help="LoRA scale alpha/r (default 2.0; avoids mlx-lm's harsh 20.0 default!)")
    parser.add_argument("--synth-qa", type=int, default=80, help="Local offline conversational Q&A pairs to synthesize (0 to skip)")
    parser.add_argument("--lr", type=float, default=5e-5)
    parser.add_argument("--max-seq-length", type=int, default=1024)
    parser.add_argument("--recency-boost", type=float, default=2.0, help="Weight multiplier for recent (last 2 yrs) notes")
    parser.add_argument("--offline", action="store_true", help="Set HF_HUB_OFFLINE=1 (Airplane Mode, requires pre-cached base)")
    parser.add_argument("--full-voice", action="store_true", help="Include ALL unique curated voice passages (deep v3+ core training)")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--dry-run", action="store_true", help="Build dataset and print exact mlx_lm.lora command without training")
    args = parser.parse_args()

    meta, witnesses = load_witnesses_from_mind(args.mind_file)
    mind_id = meta.get("mind_id", args.mind_file.stem)
    data_dir = args.work_dir / mind_id / "data"
    adapter_dir = args.work_dir / mind_id / "adapter"
    adapter_dir.mkdir(parents=True, exist_ok=True)

    qa_pairs: List[Dict[str, Any]] = []
    if args.synth_qa > 0 and not args.dry_run:
        qa_pairs = synthesize_local_conversational_qa(
            model_id=args.model,
            meta=meta,
            witnesses=witnesses,
            cache_path=args.work_dir / mind_id / "local_qa.jsonl",
            count=args.synth_qa,
            seed=args.seed,
            offline=args.offline,
        )

    stats = build_mlx_dataset(meta, witnesses, data_dir, recency_boost=args.recency_boost, seed=args.seed, qa_pairs=qa_pairs, full_voice=args.full_voice)
    auto_iters = max(60, min(240, int(math.ceil((stats["train_examples"] * 2.0) / max(1, args.batch_size * 4)))))
    eff_iters = args.iters if args.iters > 0 else auto_iters

    # Write explicit mlx-lm YAML config so `scale` is gentle 2.0 (NEVER mlx-lm's 20.0 sledgehammer!)
    cfg_yaml = args.work_dir / mind_id / "lora_config.yaml"
    cfg_yaml.write_text(
        f"lora_parameters:\n"
        f"  rank: {args.lora_rank}\n"
        f"  scale: {args.lora_scale}\n"
        f"  dropout: 0.05\n",
        encoding="utf-8",
    )

    cmd = [
        sys.executable, "-m", "mlx_lm", "lora",
        "--model", args.model,
        "--data", str(data_dir),
        "--train",
        "--fine-tune-type", "lora",
        "-c", str(cfg_yaml),
        "--optimizer", "adamw",
        "--mask-prompt",
        "--batch-size", str(args.batch_size),
        "--grad-accumulation-steps", "4",
        "--num-layers", str(args.num_layers),
        "--iters", str(eff_iters),
        "--learning-rate", str(args.lr),
        "--max-seq-length", str(args.max_seq_length),
        "--grad-checkpoint",
        "--steps-per-report", "10",
        "--steps-per-eval", "50",
        "--save-every", "50",
        "--adapter-path", str(adapter_dir),
        "--seed", str(args.seed),
    ]

    print(f"=== Local Private MLX Kiln (`{mind_id}`) ===")
    print(f"  Base model : {args.model} (4-bit, ~5-7 GB peak on 16 GB Mac)")
    print(f"  LoRA       : r={args.lora_rank}, scale={args.lora_scale}, dropout=0.05, layers={args.num_layers}")
    print(f"  Dataset    : {stats['train_examples']} train ({stats['qa_examples']} Q&A) / {stats['valid_examples']} val")
    print(f"  Iterations : {eff_iters} (batch={args.batch_size}, grad_accum=4, grad_checkpoint=ON)")

    if args.dry_run:
        print("  [dry-run] Ready for clean ChatML MLX LoRA training (dry-run skipped).")
        return

    run_mlx_lora_clean_chatml(
        model_id=args.model,
        data_dir=data_dir,
        adapter_dir=adapter_dir,
        cfg_yaml=cfg_yaml,
        batch_size=args.batch_size,
        num_layers=args.num_layers,
        iters=eff_iters,
        lr=args.lr,
        max_seq_length=args.max_seq_length,
        seed=args.seed,
        offline=args.offline,
    )

    # Auto-convert MLX -> GGUF so BOTH `mlx` and `gguf` adapters embed into one portable `.mind`!
    gguf_out: Optional[Path] = None
    try:
        kiln_dir = Path(__file__).resolve().parent.parent
        if str(kiln_dir) not in sys.path:
            sys.path.insert(0, str(kiln_dir))
        import mlx_to_gguf

        arch = "qwen3" if "qwen3" in args.model.lower() else ("qwen2" if "qwen2" in args.model.lower() else "llama")
        cand_gguf = args.work_dir / mind_id / f"{mind_id}.gguf"
        mlx_to_gguf.convert_mlx_to_gguf(adapter_dir, cand_gguf, arch=arch, outtype="f16")
        gguf_out = cand_gguf
        print(f"  [gguf] Converted portable GGUF LoRA -> {cand_gguf} ({cand_gguf.stat().st_size / (1024*1024):.1f} MB)")
    except Exception as exc:
        print(f"  [gguf] Optional GGUF auto-embed skipped ({exc}); MLX adapter still embedded cleanly.")

    embedded = embed_adapters_into_mind(args.mind_file, adapter_dir, base_model=args.model, gguf_path=gguf_out)
    print(f"[OK] Embedded local adapter(s) into `{args.mind_file}` -> {json.dumps(embedded)}")


if __name__ == "__main__":
    main()
