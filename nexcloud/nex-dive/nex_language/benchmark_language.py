#!/usr/bin/env python3
"""Run a small Korean language smoke benchmark against the configured NEX model.

Scores are deterministic keyword checks, not a human-quality judgment or a
standardized benchmark. Run against the base model and again with a LoRA loaded.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from model_router import complete

DEFAULT_SUITE = Path(__file__).resolve().parent / "benchmarks" / "ko_capability_smoke.json"


def score_response(response: str, case: dict) -> dict:
    normalized = re.sub(r"\s+", " ", response).casefold()
    required = case.get("expected_all", [])
    alternatives = case.get("expected_any", [])
    missing = [term for term in required if str(term).casefold() not in normalized]
    any_match = not alternatives or any(str(term).casefold() in normalized for term in alternatives)
    return {
        "passed": not missing and any_match and bool(response.strip()),
        "missing_required": missing,
        "matched_alternative": any(
            str(term).casefold() in normalized for term in alternatives
        ) if alternatives else None,
        "response_nonempty": bool(response.strip()),
    }


def load_suite(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError("Benchmark suite must contain a non-empty cases array.")
    for index, case in enumerate(cases):
        if not isinstance(case, dict) or not isinstance(case.get("prompt"), str):
            raise ValueError(f"Invalid benchmark case at index {index}.")
        if not isinstance(case.get("id"), str) or not isinstance(case.get("category"), str):
            raise ValueError(f"Benchmark case {index} needs id and category.")
    return cases


def run_benchmark(cases: list[dict], timeout: int = 90) -> dict:
    results = []
    category_counts = defaultdict(lambda: {"passed": 0, "total": 0})
    for case in cases:
        item = {"id": case["id"], "category": case["category"]}
        try:
            answer, provider = complete(
                [
                    {"role": "system", "content": (
                        "너는 한국어 능력 평가를 받는 AI야. 질문의 조건을 정확히 따르고, "
                        "제공된 자료에 없는 사실은 추측하지 마."
                    )},
                    {"role": "user", "content": case["prompt"]},
                ],
                timeout=timeout,
                temperature=0.0,
                max_tokens=500,
            )
            score = score_response(answer, case)
            item.update(score)
            item["response"] = answer[:2500]
            item["provider"] = provider
        except (RuntimeError, ValueError, OSError) as exc:
            item.update({"passed": False, "error": str(exc)[:400]})
        results.append(item)
        counts = category_counts[case["category"]]
        counts["total"] += 1
        counts["passed"] += int(item.get("passed", False))

    passed = sum(1 for item in results if item.get("passed"))
    return {
        "ok": passed == len(results),
        "passed": passed,
        "total": len(results),
        "pass_rate": round(passed / len(results), 4) if results else 0.0,
        "categories": {
            name: {
                **counts,
                "pass_rate": round(counts["passed"] / counts["total"], 4)
                if counts["total"] else 0.0,
            }
            for name, counts in sorted(category_counts.items())
        },
        "results": results,
        "limitations": [
            "Keyword checks can miss valid paraphrases and can reward shallow keyword matching.",
            "This small smoke suite is not a standardized or comprehensive language benchmark.",
            "Review generated answers manually and run broader held-out tests before claiming improvement.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, default=DEFAULT_SUITE)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    if args.timeout < 5 or args.timeout > 300:
        parser.error("--timeout must be between 5 and 300 seconds")

    try:
        cases = load_suite(args.suite)
        report = run_benchmark(cases, timeout=args.timeout)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "passed": report["passed"],
        "total": report["total"],
        "pass_rate": report["pass_rate"],
        "categories": report["categories"],
        "output": str(args.output),
    }, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
