import json
import unittest
from unittest.mock import patch

from planner import build_planner_payload, validate_model_plan, plan_user_request


class PlannerTests(unittest.TestCase):
    def test_payload_uses_local_model_and_strict_json(self):
        payload = build_planner_payload("메모장 열어")
        self.assertEqual(payload["model"], "local-model")
        self.assertEqual(payload["format"], "json")
        self.assertEqual(payload["messages"][-1]["content"], "메모장 열어")

    def test_allowlisted_app_action_is_accepted(self):
        result = validate_model_plan(json.dumps({
            "reply": "메모장을 열게.",
            "actions": [{"action": "open-app", "app": "notepad"}],
        }))
        self.assertEqual(result["plan"], [{"action": "open-app", "app": "notepad"}])


    def test_supports_bounded_multi_step_plans(self):
        actions = [{"action": "open-app", "app": "notepad"} for _ in range(8)]
        result = validate_model_plan(json.dumps({
            "reply": "단계를 나눠 진행할게.",
            "actions": actions,
        }))
        self.assertEqual(len(result["plan"]), 8)

    def test_rejects_plans_over_twelve_steps(self):
        actions = [{"action": "open-app", "app": "notepad"} for _ in range(13)]
        with self.assertRaisesRegex(ValueError, "최대 12개"):
            validate_model_plan(json.dumps({"reply": "계획", "actions": actions}))

    def test_visual_click_is_a_description_not_an_execution(self):
        result = validate_model_plan(json.dumps({
            "reply": "매칭 버튼을 찾을게.",
            "actions": [{"action": "visual-click", "target": "매칭 시작 버튼"}],
        }))
        self.assertEqual(result["plan"][0]["action"], "visual-click")

    def test_conversation_can_return_without_actions(self):
        result = validate_model_plan(json.dumps({"reply": "안녕!", "actions": []}))
        self.assertEqual(result["intent"], "conversation")
        self.assertEqual(result["plan"], [])

    def test_unsafe_action_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_model_plan(json.dumps({
                "reply": "실행할게.",
                "actions": [{"action": "shell", "command": "format C:"}],
            }))

    def test_non_allowlisted_app_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_model_plan(json.dumps({
                "reply": "브라우저를 열게.",
                "actions": [{"action": "open-app", "app": "browser"}],
            }))

    def test_key_is_validated(self):
        with self.assertRaises(ValueError):
            validate_model_plan(json.dumps({
                "reply": "키를 누를게.",
                "actions": [{"action": "press-key", "key": "CTRL+ALT+DELETE"}],
            }))

    @patch("planner.complete", side_effect=[
        ("not json", "nex-dive-local"),
        (json.dumps({"reply": "계산기를 열게.", "actions": [
            {"action": "open-app", "app": "calculator"}
        ]}), "nex-dive-local"),
    ])
    def test_invalid_model_plan_gets_one_bounded_repair(self, mocked_complete):
        result = plan_user_request("계산기 열어")
        self.assertEqual(result["plan"][0]["app"], "calculator")
        self.assertEqual(result["repair_attempts"], 1)
        self.assertEqual(mocked_complete.call_count, 2)

    @patch("planner.complete", side_effect=[
        ("not json", "nex-dive-local"),
        ("still not json", "nex-dive-local"),
    ])
    def test_invalid_repair_fails_closed(self, mocked_complete):
        with self.assertRaisesRegex(RuntimeError, "1회 수정도 통과"):
            plan_user_request("계산기 열어")
        self.assertEqual(mocked_complete.call_count, 2)

    @patch("planner.complete", return_value=(json.dumps({
        "reply": "계산기를 열게.",
        "actions": [{"action": "open-app", "app": "calculator"}],
    }), "nex-dive-local"))
    def test_request_uses_local_gateway(self, mocked_complete):
        result = plan_user_request("계산기 열어")
        self.assertEqual(result["plan"][0]["app"], "calculator")
        self.assertEqual(result["provider"], "nex-dive-local")
        self.assertEqual(mocked_complete.call_args.kwargs["json_mode"], True)
        self.assertEqual(mocked_complete.call_args.kwargs["profile"], "planner")


if __name__ == "__main__":
    unittest.main()
