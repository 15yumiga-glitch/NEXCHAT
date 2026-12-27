import json
import unittest
from unittest.mock import patch

from planner import build_planner_payload, validate_model_plan, plan_user_request, OLLAMA_CHAT_URL


class PlannerTests(unittest.TestCase):
    def test_payload_uses_only_local_model_and_strict_json(self):
        payload = build_planner_payload("메모장 열어")
        self.assertEqual(payload["model"], "llama3.2:3b")
        self.assertEqual(payload["format"], "json")
        self.assertEqual(payload["messages"][-1]["content"], "메모장 열어")

    def test_allowlisted_app_action_is_accepted(self):
        result = validate_model_plan(json.dumps({
            "reply": "메모장을 열게.",
            "actions": [{"action": "open-app", "app": "notepad"}],
        }))
        self.assertEqual(result["plan"], [{"action": "open-app", "app": "notepad"}])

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

    @patch("planner.urlopen")
    def test_request_uses_loopback_ollama(self, mocked_urlopen):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def read(self):
                return json.dumps({"message": {"content": json.dumps({
                    "reply": "계산기를 열게.",
                    "actions": [{"action": "open-app", "app": "calculator"}],
                })}}).encode("utf-8")
        mocked_urlopen.return_value = Response()
        result = plan_user_request("계산기 열어")
        self.assertEqual(result["plan"][0]["app"], "calculator")
        self.assertEqual(mocked_urlopen.call_args.args[0].full_url, OLLAMA_CHAT_URL)


if __name__ == "__main__":
    unittest.main()
