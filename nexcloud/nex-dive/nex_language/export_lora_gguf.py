#!/usr/bin/env python3
"""Convert a trained PEFT LoRA adapter to GGUF for the NEX DIVE llama.cpp server.

This wraps llama.cpp's official convert_lora_to_gguf.py using an argument list
(no shell), and requires a local base-model directory to avoid hidden downloads.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def build_command(
    python: str,
    converter: Path,
    base_model: Path,
    adapter: Path,
    output: Path,
    outtype: str,
) -> list[str]:
    return [
        python, str(converter),
        "--base", str(base_model),
        "--outfile", str(output),
        "--outtype", outtype,
        str(adapter),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llama-cpp-dir", type=Path, required=True,
                        help="Local llama.cpp checkout containing convert_lora_to_gguf.py")
    parser.add_argument("--base-model-dir", type=Path, required=True,
                        help="Local Hugging Face base model directory (must contain config.json)")
    parser.add_argument("--adapter-dir", type=Path, required=True,
                        help="PEFT adapter directory produced by train_lora.py")
    parser.add_argument("--output", type=Path, required=True, help="Destination GGUF adapter file")
    parser.add_argument("--outtype", choices=("f16", "bf16", "q8_0", "auto"), default="f16")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    converter = args.llama_cpp_dir / "convert_lora_to_gguf.py"
    required = [
        (converter, "llama.cpp converter"),
        (args.base_model_dir / "config.json", "base model config"),
        (args.adapter_dir / "adapter_config.json", "PEFT adapter config"),
    ]
    if not (args.adapter_dir / "adapter_model.safetensors").is_file() and not (
        args.adapter_dir / "adapter_model.bin"
    ).is_file():
        parser.error("adapter directory must contain adapter_model.safetensors or adapter_model.bin")
    for path, label in required:
        if not path.is_file():
            parser.error(f"missing {label}: {path}")
    if args.output.exists() and not args.overwrite:
        parser.error(f"output already exists; pass --overwrite to replace it: {args.output}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    command = build_command(
        sys.executable, converter, args.base_model_dir,
        args.adapter_dir, args.output, args.outtype,
    )
    print("Conversion command:")
    print(" ".join(f'"{part}"' if " " in part else part for part in command))
    if args.dry_run:
        return 0

    result = subprocess.run(command, cwd=args.llama_cpp_dir, check=False)
    if result.returncode:
        print(f"llama.cpp conversion failed with exit code {result.returncode}", file=sys.stderr)
        return result.returncode
    if not args.output.is_file() or args.output.stat().st_size == 0:
        print("Converter exited successfully but did not produce a non-empty GGUF file.", file=sys.stderr)
        return 4
    print(f"GGUF LoRA adapter created: {args.output} ({args.output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
