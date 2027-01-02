"""First-run installer for the NEX DIVE local inference runtime and model.

Downloads official llama.cpp Windows release assets and Qwen's published GGUF
weights. All artifacts are stored under the NEX DIVE folder; no cloud inference
or API key is used.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

MODEL_REPO = "Qwen/Qwen3-VL-4B-Instruct-GGUF"
MODEL_FILE = "Qwen3VL-4B-Instruct-Q4_K_M.gguf"
MMPROJ_FILE = "mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf"
MODEL_URL = f"https://huggingface.co/{MODEL_REPO}/resolve/main/{MODEL_FILE}?download=true"
MMPROJ_URL = f"https://huggingface.co/{MODEL_REPO}/resolve/main/{MMPROJ_FILE}?download=true"
GITHUB_RELEASE_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
USER_AGENT = "NEX-DIVE-local-installer/1.0"
MIN_MODEL_BYTES = 1_000_000_000
MIN_MMPROJ_BYTES = 100_000_000
MIN_SERVER_BYTES = 1_000_000


class LocalAISetupError(RuntimeError):
    """A recoverable local model installation or configuration failure."""


def _request(url: str, timeout: int = 30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def _download(url: str, destination: Path, progress: Callable[[str], None]) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            if partial.exists():
                partial.unlink()
            progress(f"다운로드 중: {destination.name} (시도 {attempt}/3)")
            with _request(url, timeout=90) as response, partial.open("wb") as output:
                total = int(response.headers.get("Content-Length", "0") or 0)
                received = 0
                while True:
                    chunk = response.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
                    received += len(chunk)
                    if total:
                        progress(f"{destination.name}: {received / total:.0%}")
            if total and partial.stat().st_size != total:
                raise LocalAISetupError(
                    f"{destination.name} 다운로드 크기가 맞지 않아. "
                    f"예상 {total:,}바이트 / 실제 {partial.stat().st_size:,}바이트"
                )
            if partial.stat().st_size < 1024:
                raise LocalAISetupError(f"{destination.name} 다운로드 파일이 비어 있거나 너무 작아.")
            partial.replace(destination)
            return
        except Exception as exc:
            last_error = exc
            try:
                partial.unlink(missing_ok=True)
            except OSError:
                pass
    raise LocalAISetupError(f"{destination.name} 다운로드 3회 실패: {last_error}") from last_error


def _release_asset() -> tuple[str, str]:
    try:
        with _request(GITHUB_RELEASE_API) as response:
            release = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise LocalAISetupError(f"llama.cpp 최신 릴리스 정보를 가져오지 못했어: {exc}") from exc
    assets = release.get("assets", [])
    # Prefer Vulkan on Windows x64 so compatible Intel/AMD GPUs can be used.
    candidates = [
        asset for asset in assets
        if "win-vulkan-x64" in asset.get("name", "").lower()
        and asset.get("name", "").lower().endswith(".zip")
    ]
    if not candidates:
        candidates = [
            asset for asset in assets
            if "win-cpu-x64" in asset.get("name", "").lower()
            and asset.get("name", "").lower().endswith(".zip")
        ]
    if not candidates:
        raise LocalAISetupError("최신 llama.cpp 릴리스에서 Windows x64 Vulkan/CPU 패키지를 찾지 못했어.")
    asset = candidates[0]
    return asset["browser_download_url"], asset["name"]


def _safe_extract_server(archive: Path, destination: Path) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    with zipfile.ZipFile(archive) as bundle:
        members = []
        for info in bundle.infolist():
            target = (destination / info.filename).resolve()
            if target != root and root not in target.parents:
                raise LocalAISetupError("llama.cpp 압축 파일에 안전하지 않은 경로가 있어 설치를 중단했어.")
            members.append(info)
        bundle.extractall(destination, members)
    servers = list(destination.rglob("llama-server.exe"))
    if not servers:
        raise LocalAISetupError("압축을 풀었지만 llama-server.exe를 찾지 못했어.")
    return servers[0]


def _memory_bytes() -> int:
    if os.name == "nt":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
        except Exception:
            pass
    return 0


def _runtime_config() -> dict:
    ram = _memory_bytes()
    cpu_count = os.cpu_count() or 4
    # Conservative defaults: 4K context on <=16GB RAM, 8K only above that.
    context = 4096 if not ram or ram <= 16 * 1024**3 else 8192
    return {
        "context_size": context,
        "threads": max(1, min(16, cpu_count - 1)),
        "gpu_layers": 99,
        "backend": "vulkan",
        "system_ram_bytes": ram,
        "cpu_threads": cpu_count,
        "model_repo": MODEL_REPO,
        "model_file": MODEL_FILE,
        "mmproj_file": MMPROJ_FILE,
    }


def ensure_local_ai(base_dir: str | Path, progress: Callable[[str], None] | None = None) -> dict:
    """Install/repair llama.cpp and Qwen3-VL GGUF files; safe to call repeatedly."""
    if platform.system() != "Windows" or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise LocalAISetupError("자동 설치는 Windows x64 PC에서만 지원해.")
    report = progress or (lambda _message: None)
    base = Path(base_dir).resolve()
    models = base / "models"
    runtime = base / "runtime"
    server_path = Path(os.environ.get("NEX_DIVE_LLAMA_SERVER", str(base / "llama-server.exe")))
    model_path = Path(os.environ.get("NEX_DIVE_MODEL_PATH", str(models / "model.gguf")))
    mmproj_path = Path(os.environ.get("NEX_DIVE_MMProj_PATH", str(models / "mmproj.gguf")))

    ram = _memory_bytes()
    if ram and ram < 8 * 1024**3:
        raise LocalAISetupError("이 모델은 시스템 RAM 8GB 이상이 필요해. 현재 감지된 RAM은 " + f"{ram / 1024**3:.1f}GB야.")

    free = shutil.disk_usage(base).free
    if free < 6 * 1024**3 and (not model_path.exists() or not mmproj_path.exists()):
        raise LocalAISetupError(
            f"설치 공간이 부족해. 최소 6GB 여유 공간이 필요하지만 현재 {free / 1024**3:.1f}GB야."
        )

    backend = "existing"
    if not server_path.is_file() or server_path.stat().st_size < MIN_SERVER_BYTES:
        report("llama.cpp 공식 Windows 실행 파일 찾는 중")
        release_url, archive_name = _release_asset()
        backend = "vulkan" if "vulkan" in archive_name.lower() else "cpu"
        archive = runtime / archive_name
        if not archive.is_file() or archive.stat().st_size < 1_000_000:
            _download(release_url, archive, report)
        extracted = _safe_extract_server(archive, runtime / "llama")
        server_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(extracted, server_path)
        # Copy neighboring DLLs required by the executable.
        for dll in (runtime / "llama").rglob("*.dll"):
            shutil.copy2(dll, server_path.parent / dll.name)
        report("llama.cpp 실행 엔진 설치 완료")

    if not model_path.is_file() or model_path.stat().st_size < MIN_MODEL_BYTES:
        _download(MODEL_URL, model_path, report)
    if not mmproj_path.is_file() or mmproj_path.stat().st_size < MIN_MMPROJ_BYTES:
        _download(MMPROJ_URL, mmproj_path, report)

    config = _runtime_config()
    config["backend"] = backend
    config["gpu_layers"] = 99 if config["backend"] == "vulkan" else 0
    config["server_path"] = str(server_path)
    config["model_path"] = str(model_path)
    config["mmproj_path"] = str(mmproj_path)
    (models / "runtime.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report("모델 파일과 실행 설정 확인 완료")
    return config
