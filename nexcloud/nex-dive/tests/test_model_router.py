import os
import json
import unittest
from unittest.mock import patch
from model_router import provider_config, complete

class ModelRouterTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_defaults_to_loopback_local_model(self):
        cfg = provider_config()
        self.assertEqual(cfg["provider"], "nex-dive-local")
        self.assertTrue(cfg["url"].startswith("http://127.0.0.1:"))
        self.assertEqual(cfg["model"], "local-model")

    @patch.dict(os.environ, {"NEX_DIVE_LOCAL_MODEL_URL": "https://example.com/v1/chat/completions"})
    def test_rejects_non_local_endpoint(self):
        with self.assertRaises(ValueError):
            provider_config()

    @patch.dict(os.environ, {"NEX_DIVE_EXPERT_PLANNER_URL": "http://127.0.0.1:8081/v1/chat/completions", "NEX_DIVE_EXPERT_PLANNER_MODEL_ID": "planner-model"}, clear=True)
    def test_role_can_use_a_separate_loopback_model_server(self):
        cfg = provider_config("planner")
        self.assertEqual(cfg["url"], "http://127.0.0.1:8081/v1/chat/completions")
        self.assertEqual(cfg["model"], "planner-model")
        self.assertEqual(cfg["provider"], "nex-dive-local:planner")

    @patch.dict(os.environ, {"NEX_DIVE_EXPERT_CRITIC_URL": "https://remote.example/v1/chat/completions"}, clear=True)
    def test_role_rejects_remote_model_server(self):
        with self.assertRaises(ValueError):
            provider_config("critic")

    @patch("model_router.urlopen")
    def test_complete_uses_local_chat_completions_contract(self, mocked):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def read(self):
                return json.dumps({"choices": [{"message": {"content": "로컬 응답"}}]}).encode()
        mocked.return_value = Response()
        answer, provider = complete([{"role": "user", "content": "안녕"}])
        self.assertEqual(answer, "로컬 응답")
        self.assertEqual(provider, "nex-dive-local")
        request = mocked.call_args.args[0]
        self.assertTrue(request.full_url.startswith("http://127.0.0.1:"))
        payload = json.loads(request.data.decode())
        self.assertEqual(payload["messages"][0]["content"], "안녕")

if __name__ == "__main__":
    unittest.main()
