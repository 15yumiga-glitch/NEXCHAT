import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_dataset import validate_file


class DatasetValidationTests(unittest.TestCase):
    def test_accepts_valid_korean_chat(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "valid.jsonl"
            path.write_text(
                '{"messages":[{"role":"user","content":"안녕"},{"role":"assistant","content":"안녕하세요"}]}\n',
                encoding="utf-8",
            )
            rows, errors = validate_file(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(errors, [])

    def test_rejects_missing_assistant_turn(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.jsonl"
            path.write_text(
                '{"messages":[{"role":"user","content":"안녕"}]}\n',
                encoding="utf-8",
            )
            rows, errors = validate_file(path)
            self.assertEqual(rows, [])
            self.assertTrue(any("needs user and assistant" in error for error in errors))

    def test_reports_malformed_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "broken.jsonl"
            path.write_text("{not-json}\n", encoding="utf-8")
            rows, errors = validate_file(path)
            self.assertEqual(rows, [])
            self.assertTrue(any("invalid JSON" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
