import unittest

from voice import is_action_ready


class RealtimeVoiceTests(unittest.TestCase):
    def test_dispatches_complete_imperative_without_waiting_for_sentence_pause(self):
        self.assertTrue(is_action_ready("메모장 열어"))
        self.assertTrue(is_action_ready("계산기 켜 줘"))
        self.assertTrue(is_action_ready("설정 버튼 클릭해"))
        self.assertTrue(is_action_ready("작업공간 준비해"))

    def test_does_not_dispatch_incomplete_partial_transcript(self):
        self.assertFalse(is_action_ready("메모장"))
        self.assertFalse(is_action_ready("메모장 열"))
        self.assertFalse(is_action_ready("설정 버튼"))

    def test_does_not_dispatch_negative_command(self):
        self.assertFalse(is_action_ready("메모장 열지 마"))
        self.assertFalse(is_action_ready("설정 버튼 누르지 마"))

    def test_rejects_empty_or_oversized_transcript(self):
        self.assertFalse(is_action_ready(""))
        self.assertFalse(is_action_ready("가" * 301))


if __name__ == "__main__":
    unittest.main()
