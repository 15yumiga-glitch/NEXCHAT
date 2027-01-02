import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class MediaReaderTests(unittest.TestCase):
    def test_image_analysis_uses_local_vision_model(self):
        from PIL import Image
        from media_reader import analyze_image_file
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.png"
            Image.new("RGB", (32, 24), "white").save(path)
            with patch("model_router.complete_with_image", return_value=("흰색 이미지", "nex-dive-local:vision")):
                result = analyze_image_file(str(path))
        self.assertTrue(result["ok"])
        self.assertEqual(result["kind"], "image")
        self.assertEqual((result["width"], result["height"]), (32, 24))
        self.assertEqual(result["analysis"], "흰색 이미지")

    def test_rejects_non_image_file(self):
        from media_reader import analyze_image_file
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.txt"
            path.write_text("not an image", encoding="utf-8")
            with self.assertRaises(ValueError):
                analyze_image_file(str(path))

    def test_rejects_missing_path(self):
        from media_reader import analyze_image_file
        with self.assertRaises((ValueError, FileNotFoundError)):
            analyze_image_file("")


if __name__ == "__main__":
    unittest.main()
