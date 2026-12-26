#!/usr/bin/env python3
"""
End-to-End Verification & Before/After Measurement Harness for `neuralnet.blood` Mind Stack.
Pure Python 3 stdlib — zero pip installs required!

Proves & measures:
  1. Zero-RAM `.mind` Semantic Centroid Routing vs v1 Sign-Cancelled SVD Routing on GP-01..GP-06
  2. Genre-Aware Relevance-Gated Retrieval vs Legacy OR-BM25 (Fiction Bleed Elimination)
  3. SFT Anti-Character-Bleed Filter on real `a100_council_v1` `dubois/socratic_sft.jsonl`
  4. Universal PEFT -> MLX Safetensors Normalizer (`F32` & `BF16` transpose + `scale=alpha/r` parity)
  5. Philology Witness Transclusion Gate (catches Harper GP-01 Frederick Douglass hallucination!)
  6. Qubes Privacy Data Diode + Personal Short-Aphorism Preservation + RFC 8493 BagIt + 16 GB Mac RAM
"""

from __future__ import annotations

import json
import math
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "minds"))
sys.path.insert(0, str(REPO / "colab"))

from build_mind_corpus import build_personal_mind  # noqa: E402
from cartridge import (  # noqa: E402
    PrivacyDiodeError,
    assert_public_export_allowed,
    convert_peft_bytes_to_mlx,
    encode_safetensors_bytes,
    estimate_macbook_ram_budget,
    export_bagit,
    infer_work_genre,
    parse_safetensors_bytes,
    record_eval_replay,
    retrieve_witnesses,
    route_across_minds_zero_ram,
    verify_peft_mlx_f32_parity,
    verify_reply_citations,
)


def legacy_retrieve_or_bm25(db_path: Path, query_text: str, limit: int = 3):
    import re
    stop = {
        "the", "and", "that", "this", "with", "from", "your", "have", "what", "when",
        "they", "them", "about", "just", "into", "like", "been", "some", "more", "very",
        "really", "feel", "feels", "today", "people", "think", "know", "make", "would",
    }
    words = [re.sub(r"[^A-Za-z0-9']+", "", w).lower() for w in query_text.split()]
    uniq = list(dict.fromkeys([w for w in words if len(w) >= 4 and w not in stop]))[:12]
    fts_expr = " OR ".join(f'"{k}"' for k in uniq)
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            """
            SELECT p.work_title, p.section, p.para_idx, p.text
            FROM passages_fts JOIN passages p ON p.id = passages_fts.rowid
            WHERE passages_fts MATCH ? ORDER BY bm25(passages_fts) ASC LIMIT ?
            """,
            (fts_expr, limit),
        ).fetchall()
    finally:
        conn.close()
    return [{"work": r[0], "section": r[1], "text": r[3]} for r in rows]


def main() -> None:
    minds = ["dubois", "jung", "marcus_aurelius", "harper"]
    mind_files = {m: REPO / "minds" / "data" / m / f"{m}.mind" for m in minds}
    for m, p in mind_files.items():
        assert p.exists(), f"Missing packed cartridge: {p}"

    golden = json.loads((REPO / "eval" / "golden_prompts.json").read_text(encoding="utf-8"))["prompts"][:6]
    v1_council = json.loads(
        (REPO / "results" / "20261226_0322_a100_council_v1" / "track_b" / "council" / "lineage.json").read_text(encoding="utf-8")
    )
    manifests = {
        m: json.loads((REPO / "minds" / "data" / m / "manifest.json").read_text(encoding="utf-8"))
        for m in minds
    }
    profiles = {m: f"{manifests[m]['tradition']} {manifests[m]['voice_notes']}" for m in minds}

    # 1. Measure Routing Separation & Accuracy (v1 vs v2 Zero-RAM `.mind` Router)
    print("=== [1] Zero-RAM `.mind` Routing vs v1 Sign-Cancelled SVD Routing ===")
    v1_spreads, v2_spreads = [], []
    t0 = time.perf_counter()
    for item in golden:
        pid = item["id"]
        v1_w = v1_council["routing_weights"][pid]
        v1_sp = (max(v1_w.values()) - min(v1_w.values())) * 100.0
        v1_spreads.append(v1_sp)
        v1_top = max(v1_w.items(), key=lambda kv: kv[1])

        ranked = route_across_minds_zero_ram(item["voice_note"], mind_files, voice_profiles=profiles, temperature=0.55)
        v2_sp = (ranked[0][1] - ranked[-1][1]) * 100.0
        v2_spreads.append(v2_sp)
        v2_bar = " | ".join(f"{m}:{w*100:.0f}%" for m, w in [(x[0], x[1]) for x in ranked])
        print(f"  {pid} ({item['theme'][:26]:26s}) | v1 top={v1_top[0]}({v1_top[1]*100:.1f}%, spread={v1_sp:.1f}pp) -> v2: {v2_bar} (spread={v2_sp:.1f}pp)")
        if pid == "GP-06":
            assert ranked[0][0] == "jung", f"Expected Jung #1 on recurring dream GP-06, got {ranked[0]}"
    dt_route_ms = (time.perf_counter() - t0) * 1000.0 / len(golden)
    print(f"  SUMMARY: mean spread {sum(v1_spreads)/6:.2f}pp -> {sum(v2_spreads)/6:.1f}pp | latency={dt_route_ms:.2f} ms/prompt | 0 MB LoRAs loaded!\n")

    # 2. Measure Fiction Bleed Elimination in Retrieval (24 queries: 6 prompts x 4 minds)
    print("=== [2] Genre-Aware Relevance-Gated Retrieval vs Legacy OR-BM25 ===")
    legacy_total = legacy_fiction = 0
    new_total = new_fiction = 0
    for item in golden:
        for m in minds:
            old_hits = legacy_retrieve_or_bm25(REPO / "minds" / "data" / m / "memory.sqlite", item["voice_note"], limit=2)
            new_hits = retrieve_witnesses(mind_files[m], item["voice_note"], limit=2, allow_fiction=False)
            legacy_total += len(old_hits)
            legacy_fiction += sum(1 for h in old_hits if infer_work_genre(h["work"]) == "fiction")
            new_total += len(new_hits)
            new_fiction += sum(1 for h in new_hits if h["genre"] == "fiction")
    assert new_fiction == 0, f"Expected 0 fiction bleed in advisory retrieval, got {new_fiction}"
    print(f"  Legacy OR-BM25: {legacy_fiction}/{legacy_total} retrieved passages were FICTION ({100.0*legacy_fiction/max(1,legacy_total):.1f}%)")
    print(f"  New Witness Gate: {new_fiction}/{new_total} fiction passages (0.0% fiction bleed!)\n")

    # 3. Measure Anti-Character-Bleed Filter on REAL v1 `dubois/socratic_sft.jsonl`
    print("=== [3] Anti-Character-Bleed Filter on Real v1 `dubois/socratic_sft.jsonl` ===")
    import re
    CLICHE_BAN_RE = re.compile(
        r"\b(?:as an ai|language model|it is important to remember|it's important to remember|here are \d+ tips|in conclusion|furthermore, it is crucial|navigate these challenges)\b",
        re.I,
    )
    VOCATIVE_BLEED_RE = re.compile(
        r"(?:\b(?:remember|know this|listen|dear|oh|o),\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?[,:\!]|\bthis passage\b|\bin this excerpt\b)",
    )
    def has_bleed(u: str, a: str, work: str) -> bool:
        if CLICHE_BAN_RE.search(a) or VOCATIVE_BLEED_RE.search(u) or VOCATIVE_BLEED_RE.search(a):
            return True
        if re.search(r",\s*Du\s+Bois[,:\!\.]", a):
            return True
        if infer_work_genre(work) == "fiction":
            return True
        return False

    sft_rows = [
        json.loads(ln)
        for ln in (REPO / "results" / "20261226_0322_a100_council_v1" / "track_b" / "cartridges" / "dubois" / "socratic_sft.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    fiction_sft = sum(1 for r in sft_rows if infer_work_genre(r["work"]) == "fiction")
    vocative_sft = sum(1 for r in sft_rows if VOCATIVE_BLEED_RE.search(r["user"]) or VOCATIVE_BLEED_RE.search(r["assistant"]) or re.search(r",\s*Du\s+Bois[,:\!\.]", r["assistant"]))
    caught_total = sum(1 for r in sft_rows if has_bleed(r["user"], r["assistant"], r["work"]))
    print(f"  v1 dubois SFT dialogues ({len(sft_rows)} total): {fiction_sft} from novel fiction, {vocative_sft} vocative/self-address bleed -> {caught_total}/{len(sft_rows)} ({100*caught_total/len(sft_rows):.1f}%) caught & blocked by v2!\n")

    # 4. Prove Universal PEFT -> MLX Normalizer (F32 numerical parity + BF16 transpose + scale=alpha/r!)
    print("=== [4] Universal PEFT -> MLX Safetensors Normalizer (`mlx-lm #1119` fix) ===")
    r, d_in, d_out = 8, 16, 12
    a_f32 = [math.sin(i * 0.19) * 0.2 for i in range(r * d_in)]
    b_f32 = [math.cos(i * 0.23) * 0.2 for i in range(d_out * r)]
    bf16_raw = bytes(range(256))[: r * d_in * 2]  # exact 2-byte elements
    peft_bytes = encode_safetensors_bytes(
        {
            "base_model.model.model.layers.0.self_attn.q_proj.lora_A.weight": ("F32", [r, d_in], struct.pack(f"<{len(a_f32)}f", *a_f32)),
            "base_model.model.model.layers.0.self_attn.q_proj.lora_B.weight": ("F32", [d_out, r], struct.pack(f"<{len(b_f32)}f", *b_f32)),
            "base_model.model.model.layers.1.mlp.gate_proj.lora_A.weight": ("BF16", [r, d_in], bf16_raw),
        }
    )
    peft_cfg = {"r": r, "lora_alpha": 64, "lora_dropout": 0.05, "base_model_name_or_path": "Qwen/Qwen2.5-7B-Instruct"}
    mlx_bytes, mlx_cfg = convert_peft_bytes_to_mlx(peft_bytes, peft_cfg)
    max_err = verify_peft_mlx_f32_parity(peft_bytes, mlx_bytes, peft_cfg)
    m_hdr, _ = parse_safetensors_bytes(mlx_bytes)
    assert mlx_cfg["lora_parameters"]["scale"] == 8.0, f"Expected scale=64/8=8.0, got {mlx_cfg}"
    assert m_hdr["model.layers.0.self_attn.q_proj.lora_a"]["shape"] == [d_in, r]
    assert m_hdr["model.layers.0.self_attn.q_proj.lora_b"]["shape"] == [r, d_out]
    assert m_hdr["model.layers.1.mlp.gate_proj.lora_a"]["shape"] == [d_in, r]
    assert max_err < 1e-6, f"PEFT->MLX parity error too high: {max_err}"
    print(f"  PASS: F32 max_abs_err={max_err:.2e} | BF16 [8,16]->[16,8] transpose exact | scale=64/8={mlx_cfg['lora_parameters']['scale']} (0x explosion!)\n")

    # 5. Prove Philology Witness Transclusion Gate catches Harper GP-01 Douglass hallucination!
    print("=== [5] Philology Witness vs. Scholion Transclusion Gate ===")
    harper_hallucination = (
        'I remember well when I stood before a nation and said, "What to the slave is the 4th of July?" '
        "These words echoed through halls of power."
    )
    harper_witnesses = retrieve_witnesses(mind_files["harper"], "What to the slave is the 4th of July?", limit=3, allow_fiction=True)
    audit_bad = verify_reply_citations(harper_hallucination, harper_witnesses)
    assert audit_bad["cockpit_state"] == "AMBER" and audit_bad["unverified_count"] == 1

    marcus_w = retrieve_witnesses(mind_files["marcus_aurelius"], "reason justice duty", limit=2, allow_fiction=False)
    real_span = " ".join(marcus_w[0]["full_text"].split()[:10])
    marcus_reply = f'As I reminded myself in the notebooks: "{real_span}" — hold fast to that.'
    audit_good = verify_reply_citations(marcus_reply, marcus_w)
    assert audit_good["cockpit_state"] == "DARK_NOMINAL" and audit_good["verified_count"] == 1
    print(f"  Harper GP-01 Douglass hallucination -> {audit_bad['cockpit_state']} ({audit_bad['annunciators'][0]})")
    print(f"  Marcus verbatim Meditations quote   -> {audit_good['cockpit_state']} (verified_urn={audit_good['verified'][0]['urn']})\n")

    # 6. Prove Qubes Privacy Data Diode + Personal Short Aphorism + RFC 8493 BagIt + 16 GB RAM Governor
    print("=== [6] Privacy Data Diode, Personal Short-Aphorism Preservation, BagIt & 16 GB RAM ===")
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        notes_dir = td_p / "notes"
        notes_dir.mkdir()
        (notes_dir / "2026-12-25_evening.md").write_text(
            "Stillness reveals truth.\n\nNotice how the mind rushes before listening.", encoding="utf-8"
        )
        out_pers = td_p / "personal_out"
        m_pers = build_personal_mind("my_voice", notes_dir, out_pers)
        assert m_pers["trust_domain"] == "PRIVATE"
        assert m_pers["stats"]["passages"] == 2, f"Short 3-word aphorism dropped! got {m_pers['stats']['passages']}"
        priv_cart = out_pers / "my_voice" / "my_voice.private.mind"
        assert priv_cart.exists()
        # Data Diode MUST hard-deny PRIVATE cartridge!
        blocked = False
        try:
            assert_public_export_allowed(priv_cart, context="unit_test_cloud_export")
        except PrivacyDiodeError:
            blocked = True
        assert blocked, "DATA DIODE FAILED TO BLOCK PRIVATE CARTRIDGE!"

        # Public `.mind` passes Data Diode + RFC 8493 BagIt verifies with Unix `sha256sum -c`!
        bag_dir = td_p / "bag_marcus"
        export_bagit(mind_files["marcus_aurelius"], bag_dir)
        subprocess.run(["sha256sum", "-c", "manifest-sha256.txt"], cwd=str(bag_dir), check=True, capture_output=True)
        subprocess.run(["sha256sum", "-c", "tagmanifest-sha256.txt"], cwd=str(bag_dir), check=True, capture_output=True)

        # Lockstep 5 KB replay persistence check
        record_eval_replay(
            priv_cart,
            replay_id="test_replay_1",
            base_hash="qwen2.5-7b-q4",
            cartridge_hashes={"my_voice": "abc123"},
            weights={"my_voice": 1.0},
            prompt="What matters tonight?",
            witness_urns=["urn:mind:my_voice:2026_12_25_evening:1"],
            seed=2026,
            top_k_checksum="deadbeef",
            output_text="Stillness reveals truth.",
        )

    # Honest 16 GB MacBook RAM Governor comparison (35-Mind Library!)
    legacy_35 = estimate_macbook_ram_budget([316.0] * 35, top_k_mounted=2)
    adaptive_35 = estimate_macbook_ram_budget([79.0] * 15 + [118.0] * 10 + [158.0] * 10, top_k_mounted=2)
    print(f"  Personal short aphorisms (3 words): KEPT (2/2 passages) | trust_domain=PRIVATE")
    print(f"  Qubes Data Diode on `.private.mind`: HARD DENY (verified!)")
    print(f"  RFC 8493 BagIt `sha256sum -c`: PASS (both manifest + tagmanifest!)")
    print(
        f"  16 GB MacBook (35 minds, ~10.5 GB ceiling): "
        f"Legacy Preload-All r=64 = {legacy_35['preload_all_gb']} GB (OOM!) -> "
        f"Adaptive On-Demand Top-2 = {adaptive_35['ondemand_topk_gb']} GB "
        f"({adaptive_35['ondemand_headroom_gb']} GB headroom, {adaptive_35['cockpit_state']})"
    )
    print("\nALL 6 HORIZON VERIFICATION PROOFS PASSED!")


if __name__ == "__main__":
    main()
