import unittest
from unittest.mock import patch
from expert_council import analyze_task


class ExpertCouncilTests(unittest.TestCase):
    def test_rejects_empty_task(self):
        with self.assertRaises(ValueError):
            analyze_task("")

    def test_rejects_oversized_evidence(self):
        with self.assertRaises(ValueError):
            analyze_task("요약해 줘", "x" * 7001)

    @patch("expert_council.complete")
    def test_runs_three_perspectives_and_final_synthesis(self, mocked):
        def reply(messages, **kwargs):
            prompt = messages[-1]["content"]
            if "원래 요청:" in prompt:
                return ("최종 종합 답변", "nex-dive-local")
            if "분석 역할: planner" in prompt:
                return ("계획 분석", "nex-dive-local")
            if "분석 역할: researcher" in prompt:
                return ("조사 분석", "nex-dive-local")
            return ("비판 분석", "nex-dive-local")
        mocked.side_effect = reply
        result = analyze_task("새 프로젝트를 분석해 줘")
        self.assertTrue(result["ok"])
        self.assertEqual(result["model_calls"], 4)
        self.assertEqual(result["mode"], "local-multi-perspective")
        self.assertEqual(result["answer"], "최종 종합 답변")
        self.assertEqual(set(result["perspectives"]), {"planner", "researcher", "critic"})
        self.assertEqual(mocked.call_count, 4)


if __name__ == "__main__":
    unittest.main()
