import json
import unittest
from unittest.mock import patch

import coding_agent


class CodingAgentTests(unittest.TestCase):
    def test_returns_bounded_reviewable_file_proposal(self):
        model = {
            "summary": "작업 큐 구현",
            "plan": ["큐 자료구조 구현", "재시도와 중복 방지 추가"],
            "files": [{"path": "workspace/job_queue.py", "content": "class JobQueue:\n    pass\n"}],
            "tests": ["중복 작업 확인"],
            "risks": ["프로세스 종료 시 저장소 손상 여부"],
        }
        with patch.object(coding_agent, "complete", return_value=(json.dumps(model), "local")):
            result = coding_agent.propose_code("비동기 작업 큐를 구현해")
        self.assertTrue(result["ok"])
        self.assertEqual(result["mode"], "proposal-only")
        self.assertEqual(result["provider"], "local")
        self.assertEqual(result["files"][0]["path"], "workspace/job_queue.py")
        self.assertEqual(result["execution"], "not_started")

    def test_rejects_path_traversal(self):
        model = {
            "summary": "bad",
            "files": [{"path": "workspace/../../agent.py", "content": "x"}],
        }
        with patch.object(coding_agent, "complete", return_value=(json.dumps(model), "local")):
            with self.assertRaises(ValueError):
                coding_agent.propose_code("테스트")

    def test_rejects_absolute_paths(self):
        model = {
            "summary": "bad",
            "files": [{"path": "C:/Users/test.py", "content": "x"}],
        }
        with patch.object(coding_agent, "complete", return_value=(json.dumps(model), "local")):
            with self.assertRaises(ValueError):
                coding_agent.propose_code("테스트")

    def test_rejects_duplicate_paths(self):
        model = {
            "summary": "duplicate",
            "files": [
                {"path": "workspace/a.py", "content": "a"},
                {"path": "workspace/a.py", "content": "b"},
            ],
        }
        with patch.object(coding_agent, "complete", return_value=(json.dumps(model), "local")):
            with self.assertRaises(RuntimeError):
                coding_agent.propose_code("테스트")

    def test_rejects_too_many_files(self):
        model = {
            "summary": "too many",
            "files": [{"path": f"workspace/f{i}.py", "content": "x"} for i in range(6)],
        }
        with patch.object(coding_agent, "complete", return_value=(json.dumps(model), "local")):
            with self.assertRaises(RuntimeError):
                coding_agent.propose_code("테스트")

    def test_rejects_empty_and_oversized_tasks_before_model_call(self):
        with patch.object(coding_agent, "complete") as complete:
            with self.assertRaises(ValueError):
                coding_agent.propose_code(" ")
            with self.assertRaises(ValueError):
                coding_agent.propose_code("x" * 3001)
            complete.assert_not_called()

    def test_rejects_non_json_model_output(self):
        with patch.object(coding_agent, "complete", return_value=("not json", "local")):
            with self.assertRaises(RuntimeError):
                coding_agent.propose_code("테스트")


if __name__ == "__main__":
    unittest.main()
