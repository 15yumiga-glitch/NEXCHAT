import json
import unittest
from unittest.mock import patch

from exploration import (
    DEFAULT_MODEL,
    build_exploration_payload,
    plan_exploration_step,
    validate_exploration_decision,
)
from vision import OLLAMA_CHAT_URL


class FakeImage:
    size = (640, 360)

    def copy(self):
        return self

    def save(self, buffer, format):
        buffer.write(b"fake-image")


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps({"message": {"content": json.dumps(self.content, ensure_ascii=False)}}).encode("utf-8")


class ExplorationTests(unittest.TestCase):
    def test_payload_uses_local_vision_model_and_image(self):
        payload = build_exploration_payload(FakeImage(), "사격장 찾기")
        self.assertEqual(payload["model"], DEFAULT_MODEL)
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertTrue(payload["messages"][1]["images"][0])
        self.assertEqual(payload["format"], "json")

    def test_recent_history_is_bounded(self):
        history = [{"action": "look_left", "reason": str(i)} for i in range(10)]
        payload = build_exploration_payload(FakeImage(), "출구 찾기", history)
        context = json.loads(payload["messages"][1]["content"].split("\n", 1)[0])
        self.assertEqual(len(context["recent_steps"]), 6)

    def test_valid_navigation_step(self):
        result = validate_exploration_decision(json.dumps({
            "status": "continue",
            "action": "look_right",
            "duration_ms": 300,
            "reason": "오른쪽 통로가 보여.",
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

    def test_uncertain_must_stop(self):
        with self.assertRaises(ValueError):
            validate_exploration_decision(json.dumps({
                "status": "uncertain", "action": "look_left", "duration_ms": 200, "reason": "x",
            }))

    @patch("exploration.urlopen")
    def test_request_uses_only_local_ollama_endpoint(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeResponse({
            "status": "continue", "action": "move_forward",
            "duration_ms": 240, "reason": "앞쪽 통로가 보여.",
        })
        result = plan_exploration_step(FakeImage(), "출구 찾기")
        self.assertEqual(result["action"], "move_forward")
        self.assertEqual(mocked_urlopen.call_args.args[0].full_url, OLLAMA_CHAT_URL)

    def test_invalid_objective_is_rejected(self):
        with self.assertRaises(ValueError):
            build_exploration_payload(FakeImage(), "x" * 181)


if __name__ == "__main__":
    unittest.main()
