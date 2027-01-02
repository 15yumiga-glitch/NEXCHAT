import json
import unittest
from unittest.mock import patch

import coding_agent


def proposal(content="def answer():\n    return 42\n"):
    return {
        "summary": "작업 구현",
        "plan": ["구현", "검토"],
        "files": [{"path": "workspace/answer.py", "content": content}],
        "tests": ["반환값 확인"],
        "risks": [],
    }


class CodingAgentTests(unittest.TestCase):
    def test_returns_bounded_proposal_and_static_syntax_check(self):
        with patch.object(coding_agent, "complete", side_effect=[
            (json.dumps(proposal()), "local"),
            (json.dumps({"findings": [], "blocking": False}), "critic"),
        ]):
            result = coding_agent.propose_code("함수를 구현해")
        self.assertTrue(result["ok"])
        self.assertEqual(result["mode"], "proposal-only")
        self.assertEqual(result["provider"], "local")
        self.assertEqual(result["files"][0]["path"], "workspace/answer.py")
        self.assertEqual(result["static_checks"][0]["check"], "python-ast")
        self.assertTrue(result["static_checks"][0]["ok"])
        self.assertEqual(result["review"]["status"], "passed")
        self.assertEqual(result["execution"], "not_started")

    def test_rejects_python_syntax_errors(self):
        with patch.object(coding_agent, "complete", return_value=(json.dumps(proposal("def broken(:\n pass")), "local")):
            with self.assertRaisesRegex(RuntimeError, "Python 문법 오류"):
                coding_agent.propose_code("함수를 구현해")

    def test_repairs_once_when_critic_marks_blocking_issue(self):
        fixed = proposal("def answer():\n    return 43\n")
        with patch.object(coding_agent, "complete", side_effect=[
            (json.dumps(proposal()), "local"),
            (json.dumps({"findings": ["반환값 오류"], "blocking": True}), "critic"),
            (json.dumps(fixed), "local"),
            (json.dumps({"findings": [], "blocking": False}), "critic"),
        ]) as mocked:
            result = coding_agent.propose_code("함수를 구현해")
        self.assertEqual(mocked.call_count, 3)
        self.assertEqual(result["review"]["repair_rounds"], 1)
        self.assertEqual(result["review"]["status"], "passed_after_repair")
        self.assertTrue(result["ok"])
        self.assertIn("return 43", result["files"][0]["content"])

    def test_repaired_code_must_pass_second_review(self):
        fixed = proposal("def answer():\\n    return 43\\n")
        with patch.object(coding_agent, "complete", side_effect=[
            (json.dumps(proposal()), "local"),
            (json.dumps({"findings": ["반환값 오류"], "blocking": True}), "critic"),
            (json.dumps(fixed), "local"),
            (json.dumps({"findings": ["다른 경로에서 오류"], "blocking": True}), "critic"),
        ]):
            result = coding_agent.propose_code("함수를 구현해")
        self.assertFalse(result["ok"])
        self.assertEqual(result["review"]["status"], "blocking_findings")
        self.assertEqual(result["review"]["findings"], ["다른 경로에서 오류"])

    def test_critic_failure_is_not_reported_as_passed(self):
        with patch.object(coding_agent, "complete", side_effect=[
            (json.dumps(proposal()), "local"),
            RuntimeError("critic offline"),
        ]):
            result = coding_agent.propose_code("함수를 구현해")
        self.assertEqual(result["review"]["status"], "unavailable")

    def test_rejects_path_traversal(self):
        bad = proposal()
        bad["files"][0]["path"] = "workspace/../../agent.py"
        with patch.object(coding_agent, "complete", return_value=(json.dumps(bad), "local")):
            with self.assertRaises(ValueError):
                coding_agent.propose_code("테스트")

    def test_rejects_absolute_paths(self):
        bad = proposal()
        bad["files"][0]["path"] = "C:/Users/test.py"
        with patch.object(coding_agent, "complete", return_value=(json.dumps(bad), "local")):
            with self.assertRaises(ValueError):
                coding_agent.propose_code("테스트")

    def test_rejects_duplicate_paths(self):
        bad = proposal()
        bad["files"].append(dict(bad["files"][0]))
        with patch.object(coding_agent, "complete", return_value=(json.dumps(bad), "local")):
            with self.assertRaises(RuntimeError):
                coding_agent.propose_code("테스트")

    def test_rejects_too_many_files(self):
        bad = proposal()
        bad["files"] = [{"path": f"workspace/f{i}.txt", "content": "x"} for i in range(6)]
        with patch.object(coding_agent, "complete", return_value=(json.dumps(bad), "local")):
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
