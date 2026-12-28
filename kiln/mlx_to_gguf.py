#!/usr/bin/env python3
"""
Zero-PyTorch MLX LoRA -> llama.cpp GGUF LoRA Converter (`kiln/mlx_to_gguf.py`)
==============================================================================

Converts a locally trained Apple Silicon MLX LoRA (`adapters.safetensors` +
`adapter_config.json`) directly into a standard `llama.cpp` GGUF LoRA (`adapter.gguf`)
using pure NumPy + `gguf-py` (NO PyTorch required, runs in <1 second, 100% offline!).

Supports dense Qwen2 / Qwen2.5 / Qwen3 / Llama 7-projection LoRAs so personal
`.private.mind` cartridges sit cleanly at the exact same multi-LoRA `llama-server`
Roundtable alongside Colab-trained historical `.mind` cartridges!
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict

import numpy as np
from safetensors import safe_open


DEFAULT_GGUF_PY = Path.home() / ".unsloth/llama.cpp/gguf-py"

PROJ_MAP: Dict[str, str] = {
    "self_attn.q_proj": "attn_q.weight",
    "self_attn.k_proj": "attn_k.weight",
    "self_attn.v_proj": "attn_v.weight",
    "self_attn.o_proj": "attn_output.weight",
    "mlp.gate_proj": "ffn_gate.weight",
    "mlp.up_proj": "ffn_up.weight",
    "mlp.down_proj": "ffn_down.weight",
}


def map_mlx_key_to_gguf(key: str) -> str | None:
    """Map `model.layers.<L>.<proj>.lora_{a,b}` -> `blk.<L>.<gguf_proj>.lora_{a,b}`."""
    if key.endswith(".lora_a"):
        suffix = ".lora_a"
    elif key.endswith(".lora_b"):
        suffix = ".lora_b"
    else:
        return None
    stem = key[: -len(suffix)]
    if stem.startswith("model."):
        stem = stem[len("model.") :]
    parts = stem.split(".")
    if len(parts) != 4 or parts[0] != "layers":
        return None
    layer_idx = parts[1]
    proj = f"{parts[2]}.{parts[3]}"
    gguf_proj = PROJ_MAP.get(proj)
    if not gguf_proj:
        return None
    return f"blk.{layer_idx}.{gguf_proj}{suffix}"


def convert_mlx_to_gguf(
    mlx_dir: Path,
    out_gguf: Path,
    arch: str = "qwen3",
    outtype: str = "f16",
    gguf_py_dir: Path = DEFAULT_GGUF_PY,
) -> Dict[str, object]:
    try:
        import gguf  # Prefer standard pip-installed `gguf` package
    except ImportError:
        if gguf_py_dir.exists() and str(gguf_py_dir) not in sys.path:
            sys.path.insert(0, str(gguf_py_dir))
        import gguf

    cfg_path = mlx_dir / "adapter_config.json"
    st_path = mlx_dir / "adapters.safetensors"
    if not st_path.exists():
        raise FileNotFoundError(f"Missing MLX adapter weights: {st_path}")

    raw_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    lp = raw_cfg.get("lora_parameters", {})
    rank = int(lp.get("rank", raw_cfg.get("rank", 16)))
    scale = float(lp.get("scale", raw_cfg.get("scale", 2.0)))
    lora_alpha = float(round(scale * rank, 4))

    out_gguf.parent.mkdir(parents=True, exist_ok=True)
    writer = gguf.GGUFWriter(out_gguf, arch=arch)
    writer.add_type(gguf.GGUFType.ADAPTER)
    writer.add_string(gguf.Keys.Adapter.TYPE, "lora")
    writer.add_float32(gguf.Keys.Adapter.LORA_ALPHA, lora_alpha)

    np_dtype = np.float16 if outtype == "f16" else np.float32
    written = 0

    with safe_open(str(st_path), framework="numpy") as f:
        for key in sorted(f.keys()):
            if key.endswith(".m") or "embed_tokens" in key or "lm_head" in key:
                raise ValueError(
                    f"Unsupported tensor `{key}` for portable llama.cpp GGUF LoRA "
                    "(DoRA magnitude vectors and embed_tokens/lm_head cannot hot-swap as GGUF LoRA)."
                )
            gguf_name = map_mlx_key_to_gguf(key)
            if gguf_name is None:
                continue
            # MLX stores lora_a as [d_in, r] and lora_b as [r, d_out].
            # llama.cpp GGUFWriter reverses NumPy row-major shapes into GGML column-major,
            # so PEFT layout [r, d_in] / [d_out, r] (i.e. `.T`) maps bit-exact to GGML!
            arr = np.ascontiguousarray(f.get_tensor(key).T.astype(np_dtype))
            writer.add_tensor(gguf_name, arr)
            written += 1

    if written == 0:
        raise ValueError(f"No Qwen/Llama MLX LoRA tensors found in {st_path}")

    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()

    size_mb = out_gguf.stat().st_size / (1024 * 1024)
    return {
        "arch": arch,
        "rank": rank,
        "scale": scale,
        "lora_alpha": lora_alpha,
        "tensors": written,
        "outtype": outtype,
        "size_mb": round(size_mb, 2),
        "path": str(out_gguf),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert Apple Silicon MLX LoRA -> llama.cpp GGUF LoRA (Zero PyTorch)")
    parser.add_argument("--mlx-dir", type=Path, required=True, help="Directory with adapters.safetensors + adapter_config.json")
    parser.add_argument("--out-gguf", type=Path, required=True, help="Output .gguf LoRA path")
    parser.add_argument("--arch", type=str, default="qwen3", help="GGUF general.architecture (default: qwen3)")
    parser.add_argument("--outtype", type=str, default="f16", choices=["f16", "f32"])
    parser.add_argument("--gguf-py", type=Path, default=DEFAULT_GGUF_PY)
    args = parser.parse_args()

    info = convert_mlx_to_gguf(args.mlx_dir, args.out_gguf, arch=args.arch, outtype=args.outtype, gguf_py_dir=args.gguf_py)
    print(
        f"[OK] MLX -> GGUF LoRA ({info['tensors']} tensors, arch={info['arch']}, "
        f"r={info['rank']}, alpha={info['lora_alpha']}, {info['size_mb']} MB) -> {info['path']}"
    )


if __name__ == "__main__":
    main()
