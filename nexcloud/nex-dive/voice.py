"""Optional local streaming speech recognition for NEX DIVE."""
from __future__ import annotations

import threading
from typing import Callable

ACTION_ENDINGS = (
    "열어", "열어줘", "열어 줘", "열어주세요", "열어 주세요", "켜", "켜줘", "켜 줘", "켜주세요", "켜 주세요", "실행해", "실행해줘",
    "실행해 줘", "실행해주세요", "실행해 주세요", "시작해", "시작해줘", "시작해 줘", "시작해주세요", "시작해 주세요", "눌러", "눌러줘", "눌러 줘", "눌러주세요", "눌러 주세요",
    "클릭해", "클릭해줘", "클릭해 줘", "클릭해주세요", "클릭해 주세요", "보여줘", "보여 줘", "보여주세요", "보여 주세요", "찾아줘", "찾아 줘", "찾아주세요", "찾아 주세요", "준비해", "준비해줘", "준비해 줘", "준비해주세요", "준비해 주세요", "작업해", "정리해", "정리해 주세요", "요약해", "요약해 주세요", "검색해", "검색해 주세요", "작성해", "작성해 주세요", "입력해", "입력해줘", "입력해 줘", "입력해 주세요", "타이핑해", "타이핑해줘", "타이핑해 줘", "멈춰", "멈춰줘", "멈춰 줘", "중지", "중지해", "중지해줘", "중지해 줘", "취소", "취소해", "취소해줘", "취소해 줘", "그만", "그만해", "그만해줘", "그만해 줘", "가르쳐", "배워", "기억해", "학습해", "수정해", "고쳐",
)
NEGATIVE_ENDINGS = (
    "하지 마", "하지마", "안 돼", "안돼", "말아", "하지 말아", "하지말아",
    "누르지 마", "클릭하지 마", "열지 마", "켜지 마",
    "입력하지 마", "입력하지마", "입력하면 안 돼", "입력하면 안돼",
)


def is_action_ready(text: str) -> bool:
    """Only dispatch a stabilized partial transcript with a clear action ending."""
    if not isinstance(text, str):
        return False
    phrase = " ".join(text.strip().lower().split()).rstrip(" .!?。")
    if not phrase or len(phrase) > 300:
        return False
    if any(phrase.endswith(ending) for ending in NEGATIVE_ENDINGS):
        return False
    return any(phrase.endswith(ending) for ending in ACTION_ENDINGS)


def normalize_live_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    return " ".join(text.strip().lower().rstrip(" .!?。").split())


def next_action_segment(previous_text: str, current_text: str) -> str | None:
    """Extract a newly completed command from a growing realtime transcript."""
    current = normalize_live_text(current_text)
    previous = normalize_live_text(previous_text)
    if not current:
        return None
    if previous:
        if not current.startswith(previous):
            return None
        candidate = current[len(previous):].strip()
    else:
        candidate = current
    for connector in ("그리고 ", "그다음 ", "다음으로 ", "이어서 "):
        if candidate.startswith(connector):
            candidate = candidate[len(connector):].strip()
            break
    return candidate if is_action_ready(candidate) else None


def next_learned_trigger(previous_text: str, current_text: str, triggers: list[str]) -> str | None:
    """Match a user-taught trigger as soon as it appears in stabilized speech."""
    current = normalize_live_text(current_text)
    previous = normalize_live_text(previous_text)
    if not current or (previous and not current.startswith(previous)):
        return None
    if any(current.endswith(ending) for ending in NEGATIVE_ENDINGS):
        return None
    tail = current[len(previous):].strip() if previous else current
    for connector in ("그리고 ", "그다음 ", "다음으로 ", "이어서 "):
        if tail.startswith(connector):
            tail = tail[len(connector):].strip()
            break
    normalized_triggers = sorted(
        {normalize_live_text(trigger) for trigger in triggers if isinstance(trigger, str) and trigger.strip()},
        key=len,
        reverse=True,
    )
    matches = []
    for trigger in normalized_triggers:
        start = 0
        while True:
            position = tail.find(trigger, start)
            if position < 0:
                break
            end = position + len(trigger)
            if end == len(tail) or tail[end].isspace():
                matches.append(trigger)
                break
            start = position + 1
    if not matches or (len(matches) > 1 and len(matches[0]) == len(matches[1])):
        return None
    return matches[0]


class RealtimeVoiceListener:
    """Explicitly started microphone listener; transcription stays on this PC."""

    def __init__(
        self,
        on_text: Callable[[str], None],
        on_state: Callable[[str], None] | None = None,
        on_utterance_end: Callable[[], None] | None = None,
    ):
        self.on_text = on_text
        self.on_state = on_state or (lambda _state: None)
        self._on_utterance_end_callback = on_utterance_end or (lambda: None)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._recorder = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="NEX-DIVE-voice", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            from RealtimeSTT import AudioToTextRecorder
        except ImportError:
            self.on_state("음성 엔진이 설치되지 않았어. requirements-voice.txt를 설치해 줘.")
            return
        if self._stop.is_set():
            return

        try:
            self.on_state("마이크 준비 중 · 음성 인식은 PC 내부에서 처리")
            self._recorder = AudioToTextRecorder(
                use_microphone=True,
                language="ko",
                model="small",
                realtime_model_type="tiny",
                device="cpu",
                compute_type="int8",
                enable_realtime_transcription=True,
                realtime_processing_pause=0.1,
                init_realtime_after_seconds=0.2,
                post_speech_silence_duration=0.45,
                on_realtime_transcription_stabilized=self._on_stable_text,
                on_recording_start=lambda: self.on_state("듣는 중 · 실시간 음성 인식 켜짐"),
                on_recording_stop=self._handle_utterance_end,
                spinner=False,
                no_log_file=True,
                level=40,
            )
            self.on_state("음성 인식 준비 완료 · 말하면 바로 분석")
            while not self._stop.is_set():
                self._recorder.text(lambda _final_text: None)
        except Exception as exc:
            if not self._stop.is_set():
                self.on_state(f"음성 인식 오류: {str(exc)[:180]}")
        finally:
            recorder, self._recorder = self._recorder, None
            if recorder is not None:
                try:
                    recorder.shutdown()
                except Exception:
                    pass
            self.on_state("마이크 꺼짐")

    def _on_stable_text(self, text: str) -> None:
        if not self._stop.is_set() and isinstance(text, str) and text.strip():
            self.on_text(text.strip())

    def _handle_utterance_end(self) -> None:
        if not self._stop.is_set():
            self._on_utterance_end_callback()

    def stop(self) -> None:
        self._stop.set()
        recorder = self._recorder
        if recorder is not None:
            try:
                recorder.shutdown()
            except Exception:
                pass
