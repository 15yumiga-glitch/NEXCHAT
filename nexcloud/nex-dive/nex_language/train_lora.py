#!/usr/bin/env python3
"""Optional, explicit LoRA supervised fine-tuning for NEX LANGUAGE."""
from __future__ import annotations

import argparse
import inspect
import json
import subprocess
import sys
from pathlib import Path


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_no}: invalid JSON: {exc.msg}") from exc
        rows.append(row)
    if not rows:
        raise ValueError(f"No records found in {path}")
    return rows


def _supported_kwargs(callable_obj, values: dict) -> dict:
    """Pass only parameters supported by the installed TRL/Transformers version."""
    signature = inspect.signature(callable_obj)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in signature.parameters.values()):
        return values
    return {key: value for key, value in values.items() if key in signature.parameters}


def _render_dataset(rows: list[dict], tokenizer, Dataset):
    rendered = [
        {"text": tokenizer.apply_chat_template(
            row["messages"], tokenize=False, add_generation_prompt=False
        )}
        for row in rows
    ]
    return Dataset.from_list(rendered)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Local model path or permitted Hugging Face model ID")
    parser.add_argument("--dataset", type=Path, required=True, help="Training JSONL")
    parser.add_argument("--eval-dataset", type=Path, help="Optional held-out evaluation JSONL")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--lora-rank", type=int, default=8)
    parser.add_argument("--lora-alpha", type=int, default=16)
    parser.add_argument("--trust-remote-code", action="store_true",
                        help="Allow model-provided custom code; use only for a model you trust")
    args = parser.parse_args()

    if args.epochs <= 0 or args.learning_rate <= 0 or args.batch_size < 1:
        parser.error("epochs, learning rate, and batch size must be positive")
    if args.gradient_accumulation < 1:
        parser.error("--gradient-accumulation must be at least 1")
    if args.max_length < 128 or args.max_length > 8192:
        parser.error("--max-length must be between 128 and 8192")
    if args.lora_rank < 1 or args.lora_rank > 128 or args.lora_alpha < 1:
        parser.error("LoRA rank must be 1..128 and alpha must be positive")
    if args.output_dir.exists() and (
        not args.output_dir.is_dir() or any(args.output_dir.iterdir())
    ):
        parser.error(f"output path must be a new or empty directory: {args.output_dir}")

    root = Path(__file__).resolve().parent
    validator = root / "validate_dataset.py"
    command = [sys.executable, str(validator), "--input", str(args.dataset)]
    if args.eval_dataset:
        command.extend(["--eval", str(args.eval_dataset)])
    check = subprocess.run(command, capture_output=True, text=True)
    print(check.stdout)
    if check.returncode:
        print(check.stderr, file=sys.stderr)
        return check.returncode

    try:
        from datasets import Dataset
        from peft import LoraConfig
        from transformers import AutoTokenizer
        from trl import SFTConfig, SFTTrainer
    except ImportError as exc:
        print("Training dependencies missing. Install requirements-training.txt first.", file=sys.stderr)
        print(f"Missing import: {exc}", file=sys.stderr)
        return 3

    train_rows = load_jsonl(args.dataset)
    eval_rows = load_jsonl(args.eval_dataset) if args.eval_dataset else None
    tokenizer = AutoTokenizer.from_pretrained(
        args.model, trust_remote_code=args.trust_remote_code
    )
    if tokenizer.pad_token is None:
        if tokenizer.eos_token is None:
            raise RuntimeError("Tokenizer has neither pad_token nor eos_token.")
        tokenizer.pad_token = tokenizer.eos_token
    if not getattr(tokenizer, "chat_template", None):
        raise RuntimeError(
            "This tokenizer has no chat_template. Select a chat/instruct model with a "
            "documented template or add a reviewed template before training."
        )

    train_dataset = _render_dataset(train_rows, tokenizer, Dataset)
    eval_dataset = _render_dataset(eval_rows, tokenizer, Dataset) if eval_rows else None
    peft_config = LoraConfig(
        r=args.lora_rank,
        lora_alpha=args.lora_alpha,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules="all-linear",
    )

    config_signature = inspect.signature(SFTConfig).parameters
    has_config_kwargs = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in config_signature.values())
    length_key = "max_length" if "max_length" in config_signature or has_config_kwargs else "max_seq_length"
    eval_key = "eval_strategy" if "eval_strategy" in config_signature or has_config_kwargs else "evaluation_strategy"
    config_values = {
        "output_dir": str(args.output_dir),
        "num_train_epochs": args.epochs,
        "learning_rate": args.learning_rate,
        "per_device_train_batch_size": args.batch_size,
        "gradient_accumulation_steps": args.gradient_accumulation,
        length_key: args.max_length,
        "dataset_text_field": "text",
        "packing": False,
        "logging_steps": 1,
        "save_strategy": "epoch",
        eval_key: "epoch" if eval_dataset else "no",
        "report_to": "none",
        "fp16": False,
        "bf16": False,
        "gradient_checkpointing": True,
        "optim": "adamw_torch",
    }
    training_args = SFTConfig(**_supported_kwargs(SFTConfig, config_values))

    trainer_signature = inspect.signature(SFTTrainer).parameters
    tokenizer_key = "processing_class" if "processing_class" in trainer_signature or any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in trainer_signature.values()
    ) else "tokenizer"
    trainer_values = {
        "model": args.model,
        "args": training_args,
        "train_dataset": train_dataset,
        "eval_dataset": eval_dataset,
        tokenizer_key: tokenizer,
        "peft_config": peft_config,
    }
    trainer = SFTTrainer(**_supported_kwargs(SFTTrainer, trainer_values))
    trainer.train()
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))

    manifest = {
        "base_model": args.model,
        "train_dataset": str(args.dataset),
        "eval_dataset": str(args.eval_dataset) if args.eval_dataset else None,
        "train_records": len(train_rows),
        "eval_records": len(eval_rows) if eval_rows else 0,
        "epochs": args.epochs,
        "learning_rate": args.learning_rate,
        "lora_rank": args.lora_rank,
        "max_length": args.max_length,
        "adapter_type": "PEFT LoRA",
        "trl_config_parameters": list(inspect.signature(SFTConfig).parameters),
        "note": "Run the held-out evaluation suite and review regressions before using this adapter.",
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "nex_training_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Saved adapter and manifest to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
