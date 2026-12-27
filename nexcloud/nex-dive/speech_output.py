"""Optional offline Windows speech output through the built-in SAPI voice."""
from __future__ import annotations
import base64
import platform
import subprocess

def build_powershell_command(text: str) -> list[str]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("읽을 문장이 비어 있어.")
    safe_text = text.strip()[:3000]
    encoded_text = base64.b64encode(safe_text.encode("utf-8")).decode("ascii")
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$bytes=[Convert]::FromBase64String('" + encoded_text + "'); "
        "$text=[Text.Encoding]::UTF8.GetString($bytes); "
        "$speaker=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$speaker.Speak($text); $speaker.Dispose()"
    )
    encoded_script = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-EncodedCommand", encoded_script]

def speak_text(text: str):
    """Start offline speech and return its process so a new user utterance can interrupt it."""
    if platform.system() != "Windows":
        raise OSError("음성 출력은 Windows에서만 지원해.")
    command = build_powershell_command(text)
    try:
        return subprocess.Popen(
            command, shell=False, close_fds=True, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        raise RuntimeError("Windows 음성 출력 프로그램을 시작하지 못했어.") from exc


def stop_speech(process=None) -> None:
    """Stop a currently spoken reply when the user starts talking."""
    if process is None or process.poll() is not None:
        return
    try:
        process.terminate()
        process.wait(timeout=0.5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=0.5)
    except OSError:
        pass
