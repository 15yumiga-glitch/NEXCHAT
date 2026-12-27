import sys
import types
import unittest
from unittest.mock import patch

from voice import RealtimeVoiceListener, is_action_ready, next_action_segment, next_learned_trigger


class RealtimeVoiceTests(unittest.TestCase):
    def test_dispatches_complete_imperative_without_waiting_for_sentence_pause(self):
        self.assertTrue(is_action_ready("메모장 열어"))
        self.assertTrue(is_action_ready("계산기 켜 줘"))
        self.assertTrue(is_action_ready("메모장 열어 주세요"))
        self.assertTrue(is_action_ready("설정 버튼 눌러 주세요"))
        self.assertTrue(is_action_ready("설정 버튼 클릭해"))
        self.assertTrue(is_action_ready("작업공간 준비해"))
        self.assertTrue(is_action_ready("멈춰"))
        self.assertTrue(is_action_ready("중지"))
        self.assertTrue(is_action_ready("중지해"))
        self.assertTrue(is_action_ready("그만해 줘"))
        self.assertTrue(is_action_ready("취소해"))
        self.assertTrue(is_action_ready("A 입력해 줘"))
        self.assertTrue(is_action_ready("F5 입력해"))
        self.assertTrue(is_action_ready("작업 멈춰"))
        self.assertTrue(is_action_ready("이 작업 기억해"))
        self.assertTrue(is_action_ready("새 작업 가르쳐"))
        self.assertTrue(is_action_ready("이 작업 고쳐"))

    def test_does_not_dispatch_incomplete_partial_transcript(self):
        self.assertFalse(is_action_ready("메모장"))
        self.assertFalse(is_action_ready("메모장 열"))
        self.assertFalse(is_action_ready("설정 버튼"))

    def test_does_not_dispatch_negative_command(self):
        self.assertFalse(is_action_ready("메모장 열지 마"))
        self.assertFalse(is_action_ready("설정 버튼 누르지 마"))
        self.assertFalse(is_action_ready("중지하지 마"))
        self.assertFalse(is_action_ready("A 입력하지 마"))
        self.assertFalse(is_action_ready("F5 입력하면 안 돼"))


    def test_extracts_next_command_from_growing_transcript(self):
        previous = "메모장 열어"
        current = "메모장 열어 그리고 계산기 켜"
        self.assertEqual(next_action_segment(previous, current), "계산기 켜")

    def test_does_not_dispatch_same_or_incomplete_transcript_twice(self):
        self.assertIsNone(next_action_segment("메모장 열어", "메모장 열어."))
        self.assertIsNone(next_action_segment("메모장 열어", "메모장 열어 계산기"))

    def test_ignores_transcript_revision_that_changes_previous_words(self):
        self.assertIsNone(next_action_segment("메모장 열어", "메모장을 켜 줘"))

    def test_dispatches_custom_learned_trigger_without_imperative_ending(self):
        self.assertEqual(
            next_learned_trigger("", "내 작업 시작", ["내 작업 시작"]),
            "내 작업 시작",
        )

    def test_extracts_learned_trigger_after_previous_command(self):
        self.assertEqual(
            next_learned_trigger("메모장 열어", "메모장 열어 그리고 작업 공간 준비", ["작업 공간 준비"]),
            "작업 공간 준비",
        )

    def test_learned_trigger_requires_phrase_boundary(self):
        self.assertIsNone(
            next_learned_trigger("", "내 작업장", ["내 작업"]),
        )

    def test_finds_boundary_match_after_an_earlier_substring_collision(self):
        self.assertEqual(
            next_learned_trigger("", "내 작업장 그리고 내 작업", ["내 작업"]),
            "내 작업",
        )

    def test_does_not_dispatch_learned_trigger_with_negative_ending(self):
        self.assertIsNone(
            next_learned_trigger("", "내 작업 시작하지 마", ["내 작업 시작"]),
        )

    def test_missing_optional_voice_package_reports_install_file(self):
        states = []
        listener = RealtimeVoiceListener(lambda _text: None, states.append)
        with patch.dict(sys.modules, {"RealtimeSTT": None}):
            listener._run()
        self.assertTrue(any("requirements-voice.txt" in state for state in states))

    def test_listener_delivers_stable_partial_text_and_shuts_down(self):
        observed = []
        states = []
        ended = []
        holder = {}
        instances = []

        class FakeRecorder:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                self.closed = False
                instances.append(self)

            def text(self, on_final):
                self.kwargs["on_realtime_transcription_stabilized"]("메모장 열어")
                self.kwargs["on_recording_stop"]()
                on_final("메모장 열어")
                holder["listener"]._stop.set()

            def shutdown(self):
                self.closed = True

        fake_module = types.ModuleType("RealtimeSTT")
        fake_module.AudioToTextRecorder = FakeRecorder
        listener = RealtimeVoiceListener(observed.append, states.append, lambda: ended.append(True))
        holder["listener"] = listener
        with patch.dict(sys.modules, {"RealtimeSTT": fake_module}):
            listener._run()

        self.assertEqual(observed, ["메모장 열어"])
        self.assertEqual(ended, [True])
        self.assertTrue(instances[0].closed)
        self.assertEqual(instances[0].kwargs["language"], "ko")
        self.assertTrue(instances[0].kwargs["use_microphone"])
        self.assertTrue(instances[0].kwargs["no_log_file"])
        self.assertEqual(instances[0].kwargs["realtime_processing_pause"], 0.1)
        self.assertEqual(states[-1], "마이크 꺼짐")

    def test_rejects_empty_or_oversized_transcript(self):
        self.assertFalse(is_action_ready(""))
        self.assertFalse(is_action_ready("가" * 301))


if __name__ == "__main__":
    unittest.main()
