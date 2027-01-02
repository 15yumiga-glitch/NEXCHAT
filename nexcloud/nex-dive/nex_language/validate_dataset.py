#!/usr/bin/env python3
"""Validate NEX LANGUAGE JSONL datasets and detect exact/prompt split leakage."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import unicodedata
from pathlib import Path

ALLOWED_ROLES = {"system", "user", "assistant"}
MAX_MESSAGES = 64
MAX_MESSAGE_CHARS = 12000
MAX_RECORD_CHARS = 32000


def canonical(record: dict) -> str:
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _normalized_messages(messages: list[dict]) -> str:
    normalized = []
    for message in messages:
        content = unicodedata.normalize("NFKC", message["content"])
        content = " ".join(content.split()).casefold()
        normalized.append({"role": message["role"], "content": content})
    return json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def prompt_fingerprint(record: dict) -> str:
    """Fingerprint all context before the final assistant reference answer."""
    messages = list(record["messages"])
    if messages and messages[-1]["role"] == "assistant":
        messages.pop()
    raw = _normalized_messages(messages)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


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
        valid = True
        if not messages:
            errors.append(f"{path}:{line_no}: messages must not be empty")
            continue
        if len(messages) > MAX_MESSAGES:
            errors.append(f"{path}:{line_no}: too many messages (max {MAX_MESSAGES})")
            valid = False
        if len(raw) > MAX_RECORD_CHARS:
            errors.append(f"{path}:{line_no}: record exceeds {MAX_RECORD_CHARS} characters")
            valid = False

        roles: list[str] = []
        for index, message in enumerate(messages):
            if not isinstance(message, dict):
                errors.append(f"{path}:{line_no}: message {index} must be an object")
                valid = False
                continue
            role, content = message.get("role"), message.get("content")
            if role not in ALLOWED_ROLES:
                errors.append(f"{path}:{line_no}: unsupported role at message {index}: {role!r}")
                valid = False
            if not isinstance(content, str) or not content.strip():
                errors.append(f"{path}:{line_no}: message {index} content must be non-empty text")
                valid = False
            elif len(content) > MAX_MESSAGE_CHARS:
                errors.append(f"{path}:{line_no}: message {index} exceeds {MAX_MESSAGE_CHARS} characters")
                valid = False
            if role in ALLOWED_ROLES:
                roles.append(role)

        if "user" not in roles or "assistant" not in roles:
            errors.append(f"{path}:{line_no}: each record needs user and assistant messages")
            valid = False
        if roles and roles[0] not in {"system", "user"}:
            errors.append(f"{path}:{line_no}: conversation must start with system or user")
            valid = False
        if "system" in roles[1:]:
            errors.append(f"{path}:{line_no}: system message is only allowed at the beginning")
            valid = False
        dialogue_roles = roles[1:] if roles and roles[0] == "system" else roles
        for index, role in enumerate(dialogue_roles):
            expected = "user" if index % 2 == 0 else "assistant"
            if role != expected:
                errors.append(
                    f"{path}:{line_no}: expected {expected} at dialogue message {index}, got {role}"
                )
                valid = False
                break

        if valid:
            records.append(item)
    return records, errors


def check_splits(train: list[dict], evaluation: list[dict]) -> dict:
    exact_train: dict[str, int] = {}
    prompt_train: dict[str, int] = {}
    duplicate_train = 0
    for index, record in enumerate(train, 1):
        digest = hashlib.sha256(canonical(record).encode("utf-8")).hexdigest()
        if digest in exact_train:
            duplicate_train += 1
        else:
            exact_train[digest] = index
        prompt_train.setdefault(prompt_fingerprint(record), index)

    exact_leakage = 0
    prompt_leakage = 0
    for record in evaluation:
        digest = hashlib.sha256(canonical(record).encode("utf-8")).hexdigest()
        if digest in exact_train:
            exact_leakage += 1
        if prompt_fingerprint(record) in prompt_train:
            prompt_leakage += 1

    return {
        "duplicate_train_records": duplicate_train,
        "train_eval_exact_leakage": exact_leakage,
        "train_eval_prompt_overlap": prompt_leakage,
    }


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

    split_report = check_splits(train, evaluation)
    if split_report["duplicate_train_records"]:
        errors.append(f"{args.input}: {split_report['duplicate_train_records']} duplicate training records")
    if split_report["train_eval_exact_leakage"]:
        errors.append(f"{args.eval_path}: exact train/eval record leakage detected")
    if split_report["train_eval_prompt_overlap"]:
        errors.append(f"{args.eval_path}: train/eval prompt overlap detected")

    print(json.dumps({
        "train_records": len(train),
        "eval_records": len(evaluation),
        **split_report,
        "errors": errors,
        "ok": not errors,
    }, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
