"""Compatibility interface: NEX DIVE uses direct PyAudio + faster-whisper."""
from voice_common import (
    ACTION_ENDINGS,
    NEGATIVE_ENDINGS,
    is_action_ready,
    normalize_live_text,
    next_action_segment,
    next_learned_trigger,
)
from voice_direct import RealtimeVoiceListener

__all__ = [
    "ACTION_ENDINGS",
    "NEGATIVE_ENDINGS",
    "is_action_ready",
    "normalize_live_text",
    "next_action_segment",
    "next_learned_trigger",
    "RealtimeVoiceListener",
]
