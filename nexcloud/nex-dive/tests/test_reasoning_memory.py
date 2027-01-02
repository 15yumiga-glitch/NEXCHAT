import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import reasoning_memory


class ReasoningMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "lessons.json"
        self.patch = patch.object(reasoning_memory, "_path", return_value=self.path)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_explicit_feedback_is_saved_and_retrieved_by_relevance(self):
        saved = reasoning_memory.add_lesson(
            "웹 검색 결과 정리",
            "검색 결과를 서로 비교하고 출처 링크를 함께 제시해.",
            "correction",
        )
        self.assertEqual(saved["outcome"], "correction")
        matches = reasoning_memory.relevant_lessons("웹 검색 결과를 비교해 줘")
        self.assertEqual(len(matches), 1)
        self.assertIn("출처 링크", matches[0]["lesson"])

    def test_unrelated_feedback_is_not_injected(self):
        reasoning_memory.add_lesson("계산기", "계산 결과를 다시 검산해.", "preference")
        self.assertEqual(reasoning_memory.relevant_lessons("첼로 연습 방법"), [])

    def test_invalid_feedback_is_rejected(self):
        with self.assertRaises(ValueError):
            reasoning_memory.add_lesson("x", "짧음")

    def test_clear_removes_saved_lessons(self):
        reasoning_memory.add_lesson("메모장", "저장 전에 파일 이름을 확인해.")
        self.assertEqual(reasoning_memory.clear_lessons(), 1)
        self.assertEqual(reasoning_memory.list_lessons(), [])


if __name__ == "__main__":
    unittest.main()
