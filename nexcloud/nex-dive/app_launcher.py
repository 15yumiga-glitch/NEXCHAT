"""One-click, no-console Windows bootstrap for NEX DIVE."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

BASE = Path(__file__).resolve().parent
AGENT_URL = "http://127.0.0.1:8765/health"
MODEL_URL = "http://127.0.0.1:8080/health"
EXPECTED_AGENT_VERSION = "1.6.0"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DETACHED_PROCESS = getattr(subprocess, "DETACHED_PROCESS", 0)
LOG_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NEXDIVE" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def get_json(url: str, timeout: float = 1.0) -> dict | None:
    try:
        request = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            import json
            value = json.loads(response.read().decode("utf-8"))
            return value if isinstance(value, dict) else None
    except (OSError, ValueError, urllib.error.URLError):
        return None


def http_up(url: str, timeout: float = 1.0) -> bool:
    try:
        request = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return 200 <= response.status < 300
    except (OSError, urllib.error.URLError):
        return False


def wait_for(url: str, seconds: float, expected_version: str | None = None) -> dict | None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = get_json(url)
        if result and result.get("ok"):
            if expected_version is None or result.get("version") == expected_version:
                return result
        time.sleep(0.35)
    return None


def hidden_popen(args: list[str], log_name: str) -> subprocess.Popen:
    log = (LOG_DIR / log_name).open("a", encoding="utf-8", errors="replace")
    try:
        return subprocess.Popen(
            args,
            cwd=BASE,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS,
            close_fds=True,
        )
    finally:
        # The child has its own duplicated handle on Windows.
        log.close()


def ensure_core_dependency(root: tk.Tk) -> bool:
    if importlib.util.find_spec("PIL") is not None:
        return True
    if not messagebox.askyesno(
        "NEX DIVE 설치",
        "화면 표시 모듈(Pillow)이 없어. 필요한 기본 구성요소를 자동 설치할까?",
        parent=root,
    ):
        return False
    status = tk.Toplevel(root)
    status.title("NEX DIVE 준비 중")
    status.geometry("390x110")
    status.resizable(False, False)
    status.transient(root)
    ttk.Label(status, text="기본 구성요소를 설치하고 있어.\n인터넷 연결에 따라 잠시 걸릴 수 있어.").pack(padx=18, pady=16)
    status.update()
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--user", "-r", str(BASE / "requirements.txt")],
            cwd=BASE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, timeout=600,
            creationflags=CREATE_NO_WINDOW,
        )
        (LOG_DIR / "setup.log").write_text(result.stdout or "", encoding="utf-8")
        if result.returncode != 0 or importlib.util.find_spec("PIL") is None:
            messagebox.showerror(
                "설치 실패",
                "기본 구성요소 설치에 실패했어.\n로그 위치:\n" + str(LOG_DIR / "setup.log"),
                parent=root,
            )
            return False
        return True
    except (OSError, subprocess.SubprocessError) as exc:
        messagebox.showerror("설치 실패", str(exc), parent=root)
        return False
    finally:
        status.destroy()


def ensure_voice_dependency(root: tk.Tk) -> None:
    missing = [name for name in ("pyaudio", "numpy", "scipy", "faster_whisper")
               if importlib.util.find_spec(name) is None]
    if not missing:
        return
    if sys.version_info[:2] not in {(3, 11), (3, 12)}:
        messagebox.showinfo(
            "NEX DIVE 음성 입력",
            "현재 Python 버전에서는 음성 패키지 자동 설치를 건너뛰었어.\n"
            "실시간 음성 입력은 Python 3.11 또는 3.12 환경에서 설치할 수 있어.",
            parent=root,
        )
        return
    if not messagebox.askyesno(
        "NEX DIVE 음성 기능",
        "실시간 마이크 입력 패키지가 아직 없어.\n"
        "음성 인식 구성요소를 설치할까? (다운로드 용량이 클 수 있어.)",
        parent=root,
    ):
        return
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--user", "-r", str(BASE / "requirements-voice.txt")],
        cwd=BASE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, timeout=1800,
        creationflags=CREATE_NO_WINDOW,
    )
    (LOG_DIR / "voice-setup.log").write_text(result.stdout or "", encoding="utf-8")
    if result.returncode != 0:
        messagebox.showwarning(
            "NEX DIVE 음성 설치",
            "음성 패키지 설치가 완료되지 않았어. 텍스트 기능은 계속 사용할 수 있어.\n"
            "로그 위치:\n" + str(LOG_DIR / "voice-setup.log"),
            parent=root,
        )


def ensure_local_ai_assets(root: tk.Tk) -> tuple[bool, dict]:
    """Offer a first-run download, then install/repair the local engine and model."""
    server = Path(os.environ.get("NEX_DIVE_LLAMA_SERVER", str(BASE / "llama-server.exe")))
    model = Path(os.environ.get("NEX_DIVE_MODEL_PATH", str(BASE / "models" / "model.gguf")))
    mmproj = Path(os.environ.get("NEX_DIVE_MMProj_PATH", str(BASE / "models" / "mmproj.gguf")))
    if server.is_file() and model.is_file() and mmproj.is_file():
        return True, {}

    if not messagebox.askyesno(
        "NEX DIVE 로컬 AI 첫 설치",
        "NEX AI가 실제로 대화하고 화면을 이해하도록 로컬 AI를 준비할게.\n\n"
        "• llama.cpp 실행 엔진\n• Qwen3-VL 4B 언어·화면 모델\n"
        "• 모델 파일 약 3.5GB 이상 + 실행 파일\n\n"
        "인터넷 연결과 최소 6GB의 여유 저장 공간이 필요해. 지금 다운로드할까?",
        parent=root,
    ):
        return False, {"error": "사용자가 로컬 AI 설치를 나중으로 미뤘어."}

    status = tk.Toplevel(root)
    status.title("NEX DIVE 로컬 AI 준비")
    status.geometry("480x150")
    status.resizable(False, False)
    status.transient(root)
    ttk.Label(status, text="로컬 AI 구성요소를 준비하고 있어.", wraplength=440).pack(padx=18, pady=(22, 10))
    detail = ttk.Label(status, text="다운로드 중에는 창을 닫지 말아 줘.", wraplength=440)
    detail.pack(padx=18, pady=8)
    status.update()
    try:
        from local_ai_setup import ensure_local_ai

        def progress(message: str) -> None:
            detail.configure(text=message[-110:])
            status.update_idletasks()

        return True, ensure_local_ai(BASE, progress)
    except Exception as exc:
        error = str(exc)
        try:
            (LOG_DIR / "local-ai-setup.log").write_text(error, encoding="utf-8")
        except OSError:
            pass
        return False, {"error": error, "log": str(LOG_DIR / "local-ai-setup.log")}
    finally:
        status.destroy()


def _smoke_test_local_model(timeout: int = 75) -> tuple[bool, str]:
    try:
        from model_smoke_test import run_model_smoke_test
        result = run_model_smoke_test(timeout=timeout)
        if result.get("ok"):
            reply = result.get("results", [{}])[0].get("reply", "")
            return True, reply
        failure = result.get("results", [{}])[0].get("error", "모델이 정상적인 응답을 반환하지 않았어.")
        return False, str(failure)
    except Exception as exc:
        return False, str(exc)


def start_model_server(root: tk.Tk) -> tuple[subprocess.Popen | None, str]:
    process = None
    args: list[str] = []
    if not http_up(MODEL_URL, timeout=0.8):
        ready, setup = ensure_local_ai_assets(root)
        if not ready:
            return None, "로컬 AI 설치가 완료되지 않았어. " + setup.get("error", "") + " 로그: " + setup.get("log", str(LOG_DIR / "local-ai-setup.log"))
        server = Path(os.environ.get("NEX_DIVE_LLAMA_SERVER", str(BASE / "llama-server.exe")))
        model = Path(os.environ.get("NEX_DIVE_MODEL_PATH", str(BASE / "models" / "model.gguf")))
        mmproj = Path(os.environ.get("NEX_DIVE_MMProj_PATH", str(BASE / "models" / "mmproj.gguf")))
        config_path = BASE / "models" / "runtime.json"
        try:
            import json
            config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
        except (OSError, ValueError):
            config = {}
        if not server.is_file() or not model.is_file() or not mmproj.is_file():
            return None, "로컬 AI 실행 파일 또는 언어·화면 모델 파일이 없어. 복구 설치를 실행해 줘."
        context = int(config.get("context_size", 4096))
        threads = int(config.get("threads", max(1, (os.cpu_count() or 4) - 1)))
        gpu_layers = os.environ.get("NEX_DIVE_GPU_LAYERS", str(config.get("gpu_layers", 0)))
        args = [
            str(server), "-m", str(model), "--mmproj", str(mmproj),
            "--host", "127.0.0.1", "--port", "8080", "-c", str(context),
            "-t", str(threads), "-ngl", gpu_layers, "--alias", "local-model",
        ]
        process = hidden_popen(args, "llama-server.log")
        if not wait_for(MODEL_URL, 100):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
            if gpu_layers != "0":
                fallback_args = list(args)
                fallback_args[fallback_args.index("-ngl") + 1] = "0"
                process = hidden_popen(fallback_args, "llama-server-cpu-fallback.log")
                if not wait_for(MODEL_URL, 120):
                    return process, "로컬 AI 서버가 GPU 및 CPU 실행 모두 시작되지 않았어. llama-server.log와 llama-server-cpu-fallback.log를 확인해 줘."
            else:
                return process, "로컬 AI 서버가 시작되지 않았어. llama-server.log를 확인해 줘."

    ok, detail = _smoke_test_local_model()
    if ok:
        return process, "NEX AI 로컬 모델 연결 및 실제 질문 응답 테스트 통과. 응답: " + detail[:100]
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
        if "-ngl" in args and args[args.index("-ngl") + 1] != "0":
            fallback_args = list(args)
            fallback_args[fallback_args.index("-ngl") + 1] = "0"
            process = hidden_popen(fallback_args, "llama-server-cpu-fallback.log")
            if wait_for(MODEL_URL, 120):
                ok, detail = _smoke_test_local_model(timeout=120)
                if ok:
                    return process, "GPU 설정 대신 안정적인 CPU 모드로 전환했고 실제 AI 응답 테스트를 통과했어."
    return process, "로컬 모델 서버는 켜졌지만 실제 추론 테스트에 실패했어: " + detail[:260] + " 로그를 확인해 줘."

def bootstrap_python_environment(root: tk.Tk) -> bool:
    """Create a private Python 3.12/3.11 environment and install runtime + voice deps."""
    if os.environ.get("NEX_DIVE_BOOTSTRAPPED") == "1":
        return True

    venv_python = BASE / ".venv" / "Scripts" / "python.exe"
    venv_pythonw = BASE / ".venv" / "Scripts" / "pythonw.exe"
    if venv_python.is_file() and venv_pythonw.is_file():
        probe = subprocess.run(
            [str(venv_python), "-c", "import sys; print(sys.version_info.major, sys.version_info.minor)"],
            capture_output=True, text=True, creationflags=CREATE_NO_WINDOW,
        )
        if probe.returncode == 0 and probe.stdout.strip() in {"3 11", "3 12"}:
            return _relaunch_in_venv(venv_pythonw)

    py_launcher = shutil.which("py")
    if not py_launcher:
        messagebox.showerror(
            "NEX DIVE 설치",
            "Python Launcher(py.exe)를 찾지 못했어. Python 3.11 또는 3.12를 설치할 때 Python Launcher도 함께 설치해 줘.",
            parent=root,
        )
        return False

    if not messagebox.askyesno(
        "NEX DIVE 첫 설치",
        "NEX DIVE 전용 Python 3.12 환경을 만들고 텍스트·음성 실행 패키지를 설치할게. 인터넷 연결과 몇 분의 시간이 필요해. 계속할까?",
        parent=root,
    ):
        return False

    status = tk.Toplevel(root)
    status.title("NEX DIVE 구성요소 설치")
    status.geometry("430x130")
    status.resizable(False, False)
    status.transient(root)
    label = ttk.Label(status, text="Python 3.12 환경을 준비하고 있어.\n설치가 끝날 때까지 창을 닫지 말아 줘.")
    label.pack(padx=18, pady=18)
    status.update()
    setup_log = LOG_DIR / "bootstrap.log"
    try:
        create = subprocess.run(
            [py_launcher, "-3.12", "-m", "venv", str(BASE / ".venv")],
            cwd=BASE, capture_output=True, text=True, timeout=180,
            creationflags=CREATE_NO_WINDOW,
        )
        if create.returncode != 0:
            create = subprocess.run(
                [py_launcher, "-3.11", "-m", "venv", str(BASE / ".venv")],
                cwd=BASE, capture_output=True, text=True, timeout=180,
                creationflags=CREATE_NO_WINDOW,
            )
        if create.returncode != 0 or not venv_python.is_file():
            setup_log.write_text((create.stdout or "") + "\n" + (create.stderr or ""), encoding="utf-8")
            messagebox.showerror("NEX DIVE 설치 실패", "Python 3.11/3.12 가상환경을 만들지 못했어. Python 3.11 또는 3.12 설치가 필요해.\n로그: " + str(setup_log), parent=root)
            return False

        commands = [
            [str(venv_python), "-m", "pip", "install", "--upgrade", "pip"],
            [str(venv_python), "-m", "pip", "install", "-r", str(BASE / "requirements.txt")],
            [str(venv_python), "-m", "pip", "install", "-r", str(BASE / "requirements-voice.txt")],
        ]
        logs = []
        for index, command in enumerate(commands, 1):
            label.configure(text=f"구성요소 설치 중 ({index}/3)\n네트워크 속도에 따라 시간이 걸릴 수 있어.")
            status.update()
            result = subprocess.run(
                command, cwd=BASE, capture_output=True, text=True, timeout=2400,
                creationflags=CREATE_NO_WINDOW,
            )
            logs.append("$ " + " ".join(command) + "\n" + (result.stdout or "") + "\n" + (result.stderr or ""))
            if result.returncode != 0:
                setup_log.write_text("\n\n".join(logs), encoding="utf-8")
                messagebox.showerror("NEX DIVE 설치 실패", f"패키지 설치 단계 {index}/3에서 실패했어.\n로그: {setup_log}", parent=root)
                return False
        setup_log.write_text("\n\n".join(logs), encoding="utf-8")
        return _relaunch_in_venv(venv_pythonw)
    except (OSError, subprocess.SubprocessError) as exc:
        setup_log.write_text(str(exc), encoding="utf-8")
        messagebox.showerror("NEX DIVE 설치 실패", f"{exc}\n로그: {setup_log}", parent=root)
        return False
    finally:
        status.destroy()


def _relaunch_in_venv(pythonw: Path) -> bool:
    env = os.environ.copy()
    env["NEX_DIVE_BOOTSTRAPPED"] = "1"
    subprocess.Popen(
        [str(pythonw), str(BASE / "app_launcher.py")],
        cwd=BASE, env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS, close_fds=True,
    )
    return False

def run() -> int:
    if os.name != "nt":
        return 1
    if sys.version_info < (3, 11):
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("NEX DIVE", "Python 3.11 이상이 필요해.")
        root.destroy()
        return 1

    root = tk.Tk()
    root.withdraw()
    if os.environ.get("NEX_DIVE_BOOTSTRAPPED") != "1":
        bootstrapped = bootstrap_python_environment(root)
        root.destroy()
        return 0 if not bootstrapped else 1
    if not ensure_core_dependency(root):
        root.destroy()
        return 1
    try:
        ensure_voice_dependency(root)
    except (OSError, subprocess.SubprocessError) as exc:
        messagebox.showwarning("NEX DIVE 음성 설치", str(exc), parent=root)

    model_process = None
    agent_process = None
    desktop_process = None
    agent_started_here = False
    try:
        model_process, model_note = start_model_server(root)

        existing = get_json(AGENT_URL)
        if existing and existing.get("version") != EXPECTED_AGENT_VERSION:
            messagebox.showerror(
                "NEX DIVE",
                "다른 버전의 NEX DIVE 에이전트가 이미 실행 중이야.\n"
                "기존 창을 완전히 종료한 뒤 다시 실행해 줘.",
                parent=root,
            )
            return 1
        if not existing:
            agent_process = hidden_popen([sys.executable, str(BASE / "agent.py")], "agent.log")
            agent_started_here = True
            if not wait_for(AGENT_URL, 20, EXPECTED_AGENT_VERSION):
                messagebox.showerror(
                    "NEX DIVE",
                    "로컬 에이전트를 시작하지 못했어.\n로그 위치:\n" + str(LOG_DIR / "agent.log"),
                    parent=root,
                )
                return 1

        with (LOG_DIR / "desktop.log").open("a", encoding="utf-8", errors="replace") as desktop_log:
            desktop_process = subprocess.Popen(
                [sys.executable, str(BASE / "desktop.py")],
                cwd=BASE,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=desktop_log,
                creationflags=CREATE_NO_WINDOW,
                close_fds=True,
            )
        if model_note:
            # Show the notice after the desktop has appeared so the user can still use it.
            root.after(900, lambda: messagebox.showinfo("NEX DIVE 로컬 AI", model_note, parent=root))
        while desktop_process.poll() is None:
            root.update()
            time.sleep(0.25)
        return int(desktop_process.returncode or 0)
    except tk.TclError:
        return 1
    except (OSError, subprocess.SubprocessError) as exc:
        messagebox.showerror("NEX DIVE 실행 오류", str(exc), parent=root)
        return 1
    finally:
        for process in (agent_process if agent_started_here else None, model_process):
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.kill()
        try:
            root.destroy()
        except tk.TclError:
            pass


if __name__ == "__main__":
    raise SystemExit(run())
