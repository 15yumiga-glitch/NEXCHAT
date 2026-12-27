import base64
import unittest
from unittest.mock import patch

from speech_output import build_powershell_command, speak_text


class SpeechOutputTests(unittest.TestCase):
    def test_text_is_base64_encoded_not_interpolated_as_powershell_source(self):
        text = "안녕; Remove-Item important.txt"
        command = build_powershell_command(text)
        script = base64.b64decode(command[-1]).decode("utf-16le")
        encoded_text = base64.b64encode(text.encode("utf-8")).decode("ascii")
        self.assertIn(encoded_text, script)
        self.assertIn("FromBase64String", script)
        self.assertNotIn(text, script)

    def test_empty_speech_is_rejected(self):
        with self.assertRaises(ValueError):
            build_powershell_command(" ")

    def test_non_windows_platform_is_rejected(self):
        with patch("speech_output.platform.system", return_value="Linux"):
            with self.assertRaises(OSError):
                speak_text("안녕")


if __name__ == "__main__":
    unittest.main()
