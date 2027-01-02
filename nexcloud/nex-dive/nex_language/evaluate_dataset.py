#!/usr/bin/env python3
"""Run held-out generation evaluation and save inspectable outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Base model path/ID or merged model")
    parser.add_argument("--adapter", help="Optional PEFT LoRA adapter directory")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--trust-remote-code", action="store_true")
    args = parser.parse_args()

    from transformers import AutoModelForCausalLM, AutoTokenizer
    import torch

    tokenizer = AutoTokenizer.from_pretrained(args.model, trust_remote_code=args.trust_remote_code)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, torch_dtype="auto", device_map="auto",
        trust_remote_code=args.trust_remote_code,
    )
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with args.dataset.open("r", encoding="utf-8-sig") as source, args.output.open("w", encoding="utf-8") as target:
        for line_no, raw in enumerate(source, 1):
            if not raw.strip():
                continue
            record = json.loads(raw)
            messages = record["messages"]
            # Keep earlier assistant turns as context; remove only the final reference answer.
            prompt_messages = list(messages)
            expected = ""
            if prompt_messages and prompt_messages[-1]["role"] == "assistant":
                expected = prompt_messages.pop()["content"]
            if not prompt_messages or prompt_messages[-1]["role"] != "user":
                raise ValueError(f"{args.dataset}:{line_no}: expected a final assistant reference after a user prompt")
            prompt = tokenizer.apply_chat_template(
                prompt_messages, tokenize=False, add_generation_prompt=True
            )
            inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
            with torch.no_grad():
                output = model.generate(
                    **inputs, max_new_tokens=args.max_new_tokens,
                    do_sample=False,
                    pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
                )
            generated = tokenizer.decode(
                output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True
            ).strip()
            target.write(json.dumps({
                "line": line_no, "prompt_messages": prompt_messages,
                "expected_reference": expected, "generated": generated,
            }, ensure_ascii=False) + "\n")
            count += 1
    print(f"Evaluated {count} records. Outputs saved to {args.output}")
    print("This runner records generations; review quality and score task-specific criteria separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
