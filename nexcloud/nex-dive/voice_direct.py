"""Direct PyAudio + faster-whisper listener for NEX DIVE.

Captures the microphone at its native 48 kHz rate, detects utterances with a
small energy-based VAD, resamples completed utterances to 16 kHz, and runs
faster-whisper locally. This deliberately avoids RealtimeSTT's audio worker.
"""
from __future__ import annotations

import os
import queue
import threading
import time
from collections import deque
from typing import Callable

np = None  # Loaded only when the optional local voice engine starts.

from voice_common import (
    ACTION_ENDINGS,
    NEGATIVE_ENDINGS,
    is_action_ready,
    next_action_segment,
    next_learned_trigger,
    normalize_live_text,
)

TARGET_RATE = 16_000
DEFAULT_CAPTURE_RATE = 48_000
CHUNK_FRAMES = 1_024
MIN_SPEECH_SECONDS = 0.30
END_SILENCE_SECONDS = 0.72
PRE_ROLL_FRAMES = 8


class RealtimeVoiceListener:
    """Drop-in listener compatible with the desktop UI's existing callbacks.

    Audio is processed locally. Transcripts are emitted after a complete
    utterance is detected; no raw audio is written to disk.
    """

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
        self._stream = None
        self._audio = None
        self._model = None
        self._transcribe_queue: queue.Queue = queue.Queue(maxsize=4)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="NEX-DIVE-direct-voice", daemon=True
        )
        self._thread.start()

    @staticmethod
    def _rms(frame: np.ndarray) -> float:
        samples = frame.astype(np.float32)
        return float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0

    @staticmethod
    def _resample_to_16k(audio: np.ndarray, source_rate: int) -> np.ndarray:
        if source_rate == TARGET_RATE:
            return audio.astype(np.float32) / 32768.0
        # Integer-ratio polyphase resampling: 48 kHz -> 16 kHz.
        from scipy.signal import resample_poly
        import math

        divisor = math.gcd(source_rate, TARGET_RATE)
        converted = resample_poly(
            audio.astype(np.float32),
            TARGET_RATE // divisor,
            source_rate // divisor,
        )
        return np.clip(converted / 32768.0, -1.0, 1.0).astype(np.float32)

    def _run(self) -> None:
        global np
        try:
            import numpy as numpy_module
            np = numpy_module
            import pyaudio
            from faster_whisper import WhisperModel
        except ImportError as exc:
            self.on_state(
                "음성 엔진이 설치되지 않았어. "
                "requirements-voice-direct.txt 설치가 필요해."
            )
            return

        try:
            self.on_state("마이크 준비 중 · PyAudio 48 kHz 직접 입력")
            self._audio = pyaudio.PyAudio()

            requested_device = os.environ.get("NEX_DIVE_MIC_DEVICE", "").strip()
            device_index = int(requested_device) if requested_device else None
            if device_index is None:
                try:
                    device_index = int(
                        self._audio.get_default_input_device_info()["index"]
                    )
                except Exception:
                    device_index = None

            if device_index is not None:
                info = self._audio.get_device_info_by_index(device_index)
                if int(info.get("maxInputChannels", 0)) < 1:
                    raise RuntimeError("선택한 마이크에 입력 채널이 없어.")
                capture_rate = int(float(info.get("defaultSampleRate", DEFAULT_CAPTURE_RATE)))
            else:
                capture_rate = DEFAULT_CAPTURE_RATE

            # Prefer the device's native rate. The laptop's internal mic is
            # known to report 48 kHz; if another device reports otherwise,
            # use that rate and resample only the finished utterance.
            capture_rate = capture_rate if capture_rate >= TARGET_RATE else DEFAULT_CAPTURE_RATE
            self._stream = self._audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=capture_rate,
                input=True,
                frames_per_buffer=CHUNK_FRAMES,
                input_device_index=device_index,
            )

            self.on_state(
                f"마이크 연결 완료 · {capture_rate} Hz · 로컬 Whisper 모델 준비 중"
            )
            self._model = WhisperModel(
                os.environ.get("NEX_DIVE_STT_MODEL", "small"),
                device="cpu",
                compute_type="int8",
            )
            self.on_state(
                f"듣는 중 · {capture_rate} Hz 입력 · 문장 단위 한국어 인식"
            )
            transcriber = threading.Thread(
                target=self._transcription_worker,
                name="NEX-DIVE-whisper",
                args=(capture_rate,),
                daemon=True,
            )
            transcriber.start()

            frame_seconds = CHUNK_FRAMES / capture_rate
            silence_frames_required = max(
                1, int(END_SILENCE_SECONDS / frame_seconds)
            )
            minimum_frames = max(1, int(MIN_SPEECH_SECONDS / frame_seconds))
            pre_roll: deque[np.ndarray] = deque(maxlen=PRE_ROLL_FRAMES)
            utterance: list[np.ndarray] = []
            speaking = False
            silence_frames = 0
            noise_samples: list[float] = []
            noise_floor = 100.0
            calibration_end = time.monotonic() + 1.0

            while not self._stop.is_set():
                raw = self._stream.read(
                    CHUNK_FRAMES, exception_on_overflow=False
                )
                frame = np.frombuffer(raw, dtype=np.int16).copy()
                level = self._rms(frame)

                if not speaking and time.monotonic() < calibration_end:
                    noise_samples.append(level)
                    pre_roll.append(frame)
                    continue

                if not speaking and noise_samples:
                    noise_floor = max(60.0, float(np.median(noise_samples)))
                    noise_samples.clear()

                threshold = max(240.0, noise_floor * 2.4)

                if not speaking:
                    pre_roll.append(frame)
                    if level >= threshold:
                        speaking = True
                        silence_frames = 0
                        utterance = list(pre_roll)
                        self.on_state("듣는 중 · 음성 구간 감지")
                    else:
                        # Slowly track ambient noise while idle.
                        noise_floor = (noise_floor * 0.98) + (level * 0.02)
                    continue

                utterance.append(frame)
                if level < threshold:
                    silence_frames += 1
                else:
                    silence_frames = 0

                if silence_frames >= silence_frames_required:
                    speaking = False
                    pre_roll.clear()
                    if len(utterance) >= minimum_frames:
                        try:
                            self._transcribe_queue.put_nowait(np.concatenate(utterance))
                        except queue.Full:
                            self.on_state("음성 처리 대기열이 가득 찼어 · 잠시 뒤 다시 말해 줘.")
                    utterance = []
                    silence_frames = 0
                    self._on_utterance_end_callback()
                    if not self._stop.is_set():
                        self.on_state("듣는 중 · 다음 문장을 기다리는 중")

        except Exception as exc:
            if not self._stop.is_set():
                self.on_state(f"음성 인식 오류: 직접 음성 처리 실패 · {str(exc)[:160]}")
        finally:
            try:
                self._transcribe_queue.put_nowait(None)
            except queue.Full:
                pass
            stream, self._stream = self._stream, None
            if stream is not None:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
            audio, self._audio = self._audio, None
            if audio is not None:
                try:
                    audio.terminate()
                except Exception:
                    pass
            self.on_state("마이크 꺼짐")

    def _transcription_worker(self, sample_rate: int) -> None:
        while not self._stop.is_set():
            try:
                pcm = self._transcribe_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            if pcm is None:
                return
            self._transcribe(pcm, sample_rate)

    def _transcribe(self, pcm: np.ndarray, sample_rate: int) -> None:
        if self._stop.is_set() or self._model is None:
            return
        try:
            audio = self._resample_to_16k(pcm, sample_rate)
            segments, _info = self._model.transcribe(
                audio,
                language="ko",
                beam_size=5,
                vad_filter=False,
                condition_on_previous_text=False,
            )
            text = " ".join(
                segment.text.strip()
                for segment in segments
                if segment.text and segment.text.strip()
            ).strip()
            if text and not self._stop.is_set():
                self.on_text(text)
        except Exception as exc:
            if not self._stop.is_set():
                self.on_state(f"음성 인식 오류: 한국어 변환 실패 · {str(exc)[:150]}")

    def stop(self) -> None:
        self._stop.set()
        stream = self._stream
        if stream is not None:
            try:
                stream.stop_stream()
                stream.close()
            except Exception:
                pass
