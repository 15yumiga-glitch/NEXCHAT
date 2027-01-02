import json
import unittest
from unittest.mock import patch
from vision import image_to_base64, analyze_screen, locate_click_target

class FakeImage:
    size = (100, 50)
    def save(self, buffer, format):
        buffer.write(b"fake-png-bytes")

class VisionTests(unittest.TestCase):
    @patch("vision.complete_with_image", return_value=("브라우저 창이 보여.", "nex-dive-local"))
    def test_analysis_uses_local_multimodal_gateway(self, mocked):
        result = analyze_screen(FakeImage())
        self.assertEqual(result, "브라우저 창이 보여.")
        self.assertEqual(mocked.call_args.args[0][0]["role"], "user")
        self.assertEqual(mocked.call_args.args[1], image_to_base64(FakeImage()))

    @patch("vision.complete_with_image", return_value=(json.dumps({
        "found": True, "x": 25, "y": 30, "reason": "설정 버튼"
    }), "nex-dive-local"))
    def test_click_target_is_bounded_to_original_image_pixels(self, mocked):
        target = locate_click_target(FakeImage(), "설정 버튼")
        self.assertEqual(target, {"found": True, "x": 25, "y": 30, "reason": "설정 버튼"})
        self.assertTrue(mocked.call_args.kwargs["json_mode"])

    @patch("vision.complete_with_image", return_value=(json.dumps({
        "found": True, "x": 150, "y": 30
    }), "nex-dive-local"))
    def test_out_of_screen_ai_coordinate_is_rejected(self, _mocked):
        with self.assertRaises(RuntimeError):
            locate_click_target(FakeImage(), "설정 버튼")

    @patch("vision.complete_with_image", return_value=(json.dumps({
        "found": False, "reason": "화면에 없음"
    }), "nex-dive-local"))
    def test_not_found_is_returned_without_click(self, _mocked):
        self.assertFalse(locate_click_target(FakeImage(), "설정 버튼")["found"])

    def test_image_is_encoded_as_png_base64(self):
        import base64
        self.assertEqual(base64.b64decode(image_to_base64(FakeImage())), b"fake-png-bytes")

if __name__ == "__main__":
    unittest.main()
