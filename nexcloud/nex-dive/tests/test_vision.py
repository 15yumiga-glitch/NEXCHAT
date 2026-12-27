import base64
import json
import unittest
from unittest.mock import patch
from vision import build_vision_payload, analyze_screen, OLLAMA_CHAT_URL


class FakeImage:
    def save(self, buffer, format):
        self.format = format
        buffer.write(b"fake-png-bytes")


class FakeResponse:
    def __enter__(self):
        return self
    def __exit__(self, *_args):
        return False
    def read(self):
        return '{"message":{"content":"브라우저 창이 보여."}}'.encode("utf-8")


class VisionTests(unittest.TestCase):
    def test_payload_contains_base64_image_and_local_model(self):
        payload = build_vision_payload(FakeImage(), "qwen2.5vl:3b")
        self.assertEqual(payload["model"], "qwen2.5vl:3b")
        self.assertEqual(base64.b64decode(payload["messages"][0]["images"][0]), b"fake-png-bytes")
        self.assertFalse(payload["stream"])

    def test_invalid_model_name_is_rejected(self):
        with self.assertRaises(ValueError):
            build_vision_payload(FakeImage(), "https://example.com/model")

    @patch("vision.urlopen", return_value=FakeResponse())
    def test_analysis_uses_only_local_ollama_endpoint(self, mocked_urlopen):
        result = analyze_screen(FakeImage())
        self.assertEqual(result, "브라우저 창이 보여.")
        request = mocked_urlopen.call_args.args[0]
        self.assertEqual(request.full_url, OLLAMA_CHAT_URL)
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["model"], "qwen2.5vl:3b")

    @patch("vision.urlopen", return_value=FakeResponse())
    def test_model_override_is_used(self, mocked_urlopen):
        analyze_screen(FakeImage(), model="local-vision:latest")
        payload = json.loads(mocked_urlopen.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(payload["model"], "local-vision:latest")


if __name__ == "__main__":
    unittest.main()
