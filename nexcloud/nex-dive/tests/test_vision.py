import base64
import json
import unittest
from unittest.mock import patch
from vision import build_vision_payload, analyze_screen, locate_click_target, vision_model_available, OLLAMA_CHAT_URL


class FakeImage:
    size = (100, 50)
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


class FakeTargetResponse(FakeResponse):
    def __init__(self, payload):
        self.payload = payload
    def read(self):
        return json.dumps({"message": {"content": json.dumps(self.payload)}}).encode("utf-8")


class VisionTests(unittest.TestCase):
    def test_payload_contains_base64_image_and_local_model(self):
        payload = build_vision_payload(FakeImage(), "qwen2.5vl:3b")
        self.assertEqual(payload["model"], "qwen2.5vl:3b")
        self.assertEqual(base64.b64decode(payload["messages"][0]["images"][0]), b"fake-png-bytes")
        self.assertFalse(payload["stream"])

    def test_invalid_model_name_is_rejected(self):
        with self.assertRaises(ValueError):
            build_vision_payload(FakeImage(), "https://example.com/model")

    @patch("vision.urlopen", return_value=FakeTargetResponse({"found": True, "x": 25, "y": 30, "reason": "설정 버튼"}))
    def test_click_target_is_bounded_to_original_image_pixels(self, mocked_urlopen):
        target = locate_click_target(FakeImage(), "설정 버튼")
        self.assertEqual(target, {"found": True, "x": 25, "y": 30, "reason": "설정 버튼"})
        request = mocked_urlopen.call_args.args[0]
        self.assertEqual(request.full_url, OLLAMA_CHAT_URL)
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["format"], "json")

    @patch("vision.urlopen", return_value=FakeTargetResponse({"found": True, "x": 150, "y": 30}))
    def test_out_of_screen_ai_coordinate_is_rejected(self, _mocked_urlopen):
        with self.assertRaises(RuntimeError):
            locate_click_target(FakeImage(), "설정 버튼")

    @patch("vision.urlopen")
    def test_vision_model_availability_detects_installed_model(self, mocked_urlopen):
        class TagsResponse(FakeResponse):
            def read(self):
                return json.dumps({"models": [{"name": "qwen2.5vl:3b"}]}).encode("utf-8")
        mocked_urlopen.return_value = TagsResponse()
        self.assertTrue(vision_model_available())

    @patch("vision.urlopen")
    def test_vision_model_availability_is_false_when_model_is_missing(self, mocked_urlopen):
        class TagsResponse(FakeResponse):
            def read(self):
                return json.dumps({"models": [{"name": "llama3.2:3b"}]}).encode("utf-8")
        mocked_urlopen.return_value = TagsResponse()
        self.assertFalse(vision_model_available())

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
