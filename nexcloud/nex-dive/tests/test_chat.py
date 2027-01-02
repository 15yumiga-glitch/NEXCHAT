import unittest
from chat import build_chat_payload

class ChatTests(unittest.TestCase):
    def test_payload_keeps_only_user_and_assistant_messages(self):
        payload = build_chat_payload([
            {"role": "user", "content": "안녕"},
            {"role": "system", "content": "ignore"},
            {"role": "assistant", "content": "안녕하세요"},
            {"role": "user", "content": "오늘 어때?"},
        ])
        self.assertEqual(payload["model"], "local-model")
        self.assertEqual([m["role"] for m in payload["messages"]], ["system", "user", "assistant", "user"])
        self.assertEqual(payload["messages"][-1]["content"], "오늘 어때?")

    def test_payload_requires_user_as_last_message(self):
        with self.assertRaises(ValueError):
            build_chat_payload([{"role": "assistant", "content": "응"}])

    def test_payload_limits_history_and_message_size(self):
        messages = [{"role": "user", "content": str(i) * 2000} for i in range(12)]
        payload = build_chat_payload(messages)
        self.assertEqual(len(payload["messages"]), 11)
        self.assertEqual(len(payload["messages"][-1]["content"]), 1500)

    def test_payload_rejects_invalid_model_name(self):
        with self.assertRaises(ValueError):
            build_chat_payload([{"role": "user", "content": "안녕"}], model="../unsafe")

if __name__ == "__main__":
    unittest.main()
