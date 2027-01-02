import tempfile
import unittest
from pathlib import Path

from brain import think
from learning import LearningStore


class UnknownRequestHandoffTests(unittest.TestCase):
    def test_unknown_request_is_not_rejected_with_teach_only_message(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LearningStore(str(Path(directory) / "tasks.json"))
            result = think("내가 만든 새 프로그램의 사용법을 알아봐", store)
        self.assertFalse(result["ok"])
        self.assertEqual(result["intent"], "unknown")
        self.assertNotIn("아직 배우지 않은 작업", result["reply"])
        self.assertIn("분석", result["reply"])


if __name__ == "__main__":
    unittest.main()
