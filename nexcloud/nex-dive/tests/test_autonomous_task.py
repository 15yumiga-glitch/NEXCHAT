import unittest
from unittest.mock import patch
import autonomous_task

class AutonomousTaskTests(unittest.TestCase):
    def test_fallback_detects_musescore_howto(self):
        self.assertTrue(autonomous_task._fallback_research_decision("MuseScore에서 악보 입력하는 방법"))

    def test_fallback_skips_simple_chat(self):
        self.assertFalse(autonomous_task._fallback_research_decision("안녕 반가워"))

    @patch("autonomous_task.plan_user_request")
    @patch("autonomous_task.research")
    @patch("autonomous_task.decide_research")
    def test_research_then_plan_share_user_goal(self, decide, research, plan):
        decide.return_value = {"needs_research": True, "reason": "절차 조사 필요"}
        research.return_value = {"ok": True, "sources": [], "answer": "조사 결과"}
        plan.return_value = {"ok": True, "reply": "계획", "plan": [], "intent": "conversation", "provider": "test"}
        result = autonomous_task.run_autonomous_task("MuseScore에서 악보 만들기")
        research.assert_called_once_with("MuseScore에서 악보 만들기", timeout=25)
        plan.assert_called_once_with("MuseScore에서 악보 만들기", timeout=30)
        self.assertEqual(result["mode"], "autonomous-research-and-plan")
        self.assertEqual(result["execution"], "not_started")

    def test_rejects_empty_task(self):
        with self.assertRaises(ValueError):
            autonomous_task.run_autonomous_task(" ")

if __name__ == "__main__":
    unittest.main()
