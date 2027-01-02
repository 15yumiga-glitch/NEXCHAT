#!/usr/bin/env python3
"""Validate NEX LANGUAGE JSONL chat datasets and detect split leakage."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ALLOWED_ROLES = {"system", "user", "assistant"}


def canonical(record: dict) -> str:
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def validate_file(path: Path) -> tuple[list[dict], list[str]]:
    records: list[dict] = []
    errors: list[str] = []
    if not path.is_file():
        return records, [f"{path}: file does not exist"]
    for line_no, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"{path}:{line_no}: invalid JSON: {exc.msg}")
            continue
        if not isinstance(item, dict) or not isinstance(item.get("messages"), list):
            errors.append(f"{path}:{line_no}: expected object with a messages array")
            continue
        messages = item["messages"]
        if not messages:
            errors.append(f"{path}:{line_no}: messages must not be empty")
            continue
        roles: set[str] = set()
        valid = True
        for index, message in enumerate(messages):
            if not isinstance(message, dict):
                errors.append(f"{path}:{line_no}: message {index} must be an object")
                valid = False
                continue
            role, text = message.get("role"), message.get("content")
            if role not in ALLOWED_ROLES:
                errors.append(f"{path}:{line_no}: unsupported role at message {index}: {role!r}")
                valid = False
            if not isinstance(text, str) or not text.strip():
                errors.append(f"{path}:{line_no}: message {index} content must be non-empty text")
                valid = False
            if role in ALLOWED_ROLES:
                roles.add(role)
        if "user" not in roles or "assistant" not in roles:
            errors.append(f"{path}:{line_no}: each record needs user and assistant messages")
            valid = False
        if valid:
            records.append(item)
    return records, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--eval", dest="eval_path", type=Path)
    args = parser.parse_args()

    train, errors = validate_file(args.input)
    evaluation: list[dict] = []
    if args.eval_path:
        evaluation, eval_errors = validate_file(args.eval_path)
        errors.extend(eval_errors)

    seen: dict[str, int] = {}
    duplicates = 0
    for index, record in enumerate(train, 1):
        digest = hashlib.sha256(canonical(record).encode("utf-8")).hexdigest()
        if digest in seen:
            duplicates += 1
            errors.append(f"{args.input}: duplicate record at valid-record index {index} (first {seen[digest]})")
        else:
            seen[digest] = index

    leakage = 0
    for index, record in enumerate(evaluation, 1):
        digest = hashlib.sha256(canonical(record).encode("utf-8")).hexdigest()
        if digest in seen:
            leakage += 1
            errors.append(f"{args.eval_path}: train/eval leakage at valid-record index {index}")

    print(json.dumps({
        "train_records": len(train),
        "eval_records": len(evaluation),
        "duplicate_train_records": duplicates,
        "train_eval_leakage": leakage,
        "errors": errors,
        "ok": not errors,
    }, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
