import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_dataset import check_splits, validate_file


def write_rows(path: Path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def record(user="안녕", answer="안녕하세요"):
    return {"messages": [
        {"role": "user", "content": user},
        {"role": "assistant", "content": answer},
    ]}


class DatasetValidationTests(unittest.TestCase):
    def test_accepts_valid_korean_chat(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "valid.jsonl"
            write_rows(path, [record()])
            rows, errors = validate_file(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(errors, [])

    def test_accepts_system_prompt_and_multi_turn_dialogue(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "valid.jsonl"
            row = {"messages": [
                {"role": "system", "content": "한국어로 답해."},
                {"role": "user", "content": "안녕"},
                {"role": "assistant", "content": "안녕하세요"},
                {"role": "user", "content": "고마워"},
                {"role": "assistant", "content": "천만에요"},
            ]}
            write_rows(path, [row])
            rows, errors = validate_file(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(errors, [])

    def test_rejects_missing_assistant_turn(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.jsonl"
            write_rows(path, [{"messages": [{"role": "user", "content": "안녕"}]}])
            rows, errors = validate_file(path)
            self.assertEqual(rows, [])
            self.assertTrue(any("needs user and assistant" in error for error in errors))

    def test_rejects_misordered_dialogue(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.jsonl"
            row = {"messages": [
                {"role": "user", "content": "질문"},
                {"role": "assistant", "content": "답변"},
                {"role": "assistant", "content": "연속 답변"},
            ]}
            write_rows(path, [row])
            rows, errors = validate_file(path)
            self.assertEqual(rows, [])
            self.assertTrue(any("expected user" in error for error in errors))

    def test_reports_malformed_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "broken.jsonl"
            path.write_text("{not-json}\n", encoding="utf-8")
            rows, errors = validate_file(path)
            self.assertEqual(rows, [])
            self.assertTrue(any("invalid JSON" in error for error in errors))

    def test_detects_prompt_overlap_even_when_reference_answer_differs(self):
        report = check_splits([record("What is NEX AI?", "It is an agent.")],
                              [record("  WHAT   IS NEX AI? ", "Different answer.")])
        self.assertEqual(report["train_eval_prompt_overlap"], 1)
        self.assertEqual(report["train_eval_exact_leakage"], 0)

    def test_detects_exact_duplicate_training_records(self):
        report = check_splits([record(), record()], [])
        self.assertEqual(report["duplicate_train_records"], 1)


if __name__ == "__main__":
    unittest.main()
