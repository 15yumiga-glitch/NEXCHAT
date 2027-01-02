import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark_language import load_suite, score_response


class LanguageBenchmarkTests(unittest.TestCase):
    def test_required_and_alternative_terms(self):
        case = {
            "expected_all": ["배터리", "20%"],
            "expected_any": ["검증", "테스트"],
        }
        result = score_response("배터리 수명이 20% 늘었고 검증이 남았습니다.", case)
        self.assertTrue(result["passed"])

    def test_missing_required_term_fails(self):
        case = {"expected_all": ["16GB"], "expected_any": ["서버"]}
        result = score_response("서버 메모리는 충분합니다.", case)
        self.assertFalse(result["passed"])
        self.assertEqual(result["missing_required"], ["16GB"])

    def test_empty_response_fails(self):
        self.assertFalse(score_response("", {})["passed"])

    def test_repository_suite_loads(self):
        suite = load_suite(ROOT / "benchmarks" / "ko_capability_smoke.json")
        self.assertGreaterEqual(len(suite), 10)
        self.assertEqual(len({item["id"] for item in suite}), len(suite))


if __name__ == "__main__":
    unittest.main()
