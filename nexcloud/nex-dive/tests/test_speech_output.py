import base64
import unittest
from unittest.mock import patch

from speech_output import build_powershell_command, speak_text, stop_speech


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

    def test_stop_speech_terminates_a_running_reply(self):
        process = unittest.mock.Mock()
        process.poll.return_value = None
        stop_speech(process)
        process.terminate.assert_called_once_with()
        process.wait.assert_called_once_with(timeout=0.5)

    def test_stop_speech_ignores_finished_reply(self):
        process = unittest.mock.Mock()
        process.poll.return_value = 0
        stop_speech(process)
        process.terminate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
