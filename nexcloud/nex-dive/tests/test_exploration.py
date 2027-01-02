import json
import unittest
from unittest.mock import patch

from exploration import build_exploration_messages, plan_exploration_step, validate_exploration_decision
from vision import image_to_base64

class FakeImage:
    size = (640, 360)
    def save(self, buffer, format):
        buffer.write(b"fake-image")

class ExplorationTests(unittest.TestCase):
    def test_messages_include_objective_and_bounded_history(self):
        history = [{"action": "look_left", "reason": str(i)} for i in range(10)]
        messages = build_exploration_messages("출구 찾기", history, FakeImage().size)
        self.assertEqual(messages[0]["role"], "system")
        context = json.loads(messages[1]["content"].split("\n", 1)[0])
        self.assertEqual(context["objective"], "출구 찾기")
        self.assertEqual(len(context["recent_steps"]), 6)

    def test_valid_navigation_step(self):
        result = validate_exploration_decision(json.dumps({
            "status": "continue", "action": "look_right",
            "duration_ms": 300, "reason": "오른쪽 통로가 보여.",
        }, ensure_ascii=False))
        self.assertEqual(result["action"], "look_right")

    def test_found_requires_stop(self):
        result = validate_exploration_decision(json.dumps({
            "status": "found", "action": "stop", "duration_ms": 0, "reason": "표지판 확인",
        }, ensure_ascii=False))
        self.assertEqual(result["status"], "found")

    def test_rejects_unlisted_action(self):
        with self.assertRaises(ValueError):
            validate_exploration_decision(json.dumps({
                "status": "continue", "action": "fire", "duration_ms": 300, "reason": "x",
            }))

    def test_rejects_unbounded_duration(self):
        with self.assertRaises(ValueError):
            validate_exploration_decision(json.dumps({
                "status": "continue", "action": "move_forward", "duration_ms": 5000, "reason": "x",
            }))

    def test_uncertain_can_continue_search_when_target_is_not_visible(self):
        result = validate_exploration_decision(json.dumps({
            "status": "uncertain", "action": "look_left", "duration_ms": 200, "reason": "아직 목표가 보이지 않아.",
        }, ensure_ascii=False))
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(result["action"], "look_left")

    def test_uncertain_still_rejects_stop_without_found(self):
        with self.assertRaises(ValueError):
            validate_exploration_decision(json.dumps({
                "status": "uncertain", "action": "stop", "duration_ms": 0, "reason": "x",
            }))

    @patch("exploration.complete_with_image", return_value=(json.dumps({
        "status": "continue", "action": "move_forward",
        "duration_ms": 240, "reason": "앞쪽 통로가 보여.",
    }, ensure_ascii=False), "nex-dive-local"))
    def test_request_uses_local_multimodal_gateway(self, mocked):
        result = plan_exploration_step(FakeImage(), "출구 찾기")
        self.assertEqual(result["action"], "move_forward")
        self.assertEqual(mocked.call_args.args[1], image_to_base64(FakeImage()))
        self.assertTrue(mocked.call_args.kwargs["json_mode"])

    def test_invalid_objective_is_rejected(self):
        with self.assertRaises(ValueError):
            build_exploration_messages("x" * 181)

if __name__ == "__main__":
    unittest.main()
