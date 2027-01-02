#!/usr/bin/env python3
"""Optional LoRA supervised fine-tuning for NEX LANGUAGE.

This script is intentionally opt-in. It never downloads a model unless the user
runs it with a model ID, and it writes only to the chosen output directory.
"""
from __future__ import annotations

import argparse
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
        raise ValueError(f"No training records found in {path}")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Local model path or permitted Hugging Face model ID")
    parser.add_argument("--dataset", type=Path, required=True)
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
    if args.max_length < 128 or args.max_length > 8192:
        parser.error("--max-length must be between 128 and 8192")
    if args.lora_rank < 1 or args.lora_rank > 128:
        parser.error("--lora-rank must be between 1 and 128")

    root = Path(__file__).resolve().parent
    validator = root / "validate_dataset.py"
    check = subprocess.run(
        [sys.executable, str(validator), "--input", str(args.dataset)],
        capture_output=True, text=True,
    )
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

    rows = load_jsonl(args.dataset)
    tokenizer = AutoTokenizer.from_pretrained(
        args.model, trust_remote_code=args.trust_remote_code
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    if not getattr(tokenizer, "chat_template", None):
        raise RuntimeError(
            "This tokenizer has no chat_template. Select a chat/instruct model with a "
            "documented template or add a reviewed template before training."
        )

    def render(row: dict) -> dict:
        text = tokenizer.apply_chat_template(
            row["messages"], tokenize=False, add_generation_prompt=False
        )
        return {"text": text}

    dataset = Dataset.from_list([render(row) for row in rows])
    peft_config = LoraConfig(
        r=args.lora_rank,
        lora_alpha=args.lora_alpha,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules="all-linear",
    )
    training_args = SFTConfig(
        output_dir=str(args.output_dir),
        num_train_epochs=args.epochs,
        learning_rate=args.learning_rate,
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.gradient_accumulation,
        max_length=args.max_length,
        dataset_text_field="text",
        packing=False,
        logging_steps=1,
        save_strategy="epoch",
        report_to="none",
        fp16=False,
        bf16=False,
        gradient_checkpointing=True,
        optim="adamw_torch",
    )
    trainer = SFTTrainer(
        model=args.model,
        args=training_args,
        train_dataset=dataset,
        processing_class=tokenizer,
        peft_config=peft_config,
    )
    trainer.train()
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))

    manifest = {
        "base_model": args.model,
        "dataset": str(args.dataset),
        "records": len(rows),
        "epochs": args.epochs,
        "learning_rate": args.learning_rate,
        "lora_rank": args.lora_rank,
        "max_length": args.max_length,
        "adapter_type": "PEFT LoRA",
        "note": "Evaluate on a separate held-out set before using this adapter.",
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "nex_training_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Saved adapter and manifest to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
