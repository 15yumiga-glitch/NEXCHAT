"""Explicitly confirmed, bounded unittest runner for the NEX DIVE workspace.

This is a convenience runner, NOT a security sandbox. Only run code you trust.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

MAX_TESTS = 5
MAX_SECONDS = 45
MAX_OUTPUT = 12000


def _test_path(value: object) -> str:
    if not isinstance(value, str) or len(value) > 180 or "\\" in value:
        raise ValueError("테스트 경로가 올바르지 않아.")
    parts = value.split("/")
    if len(parts) < 3 or parts[0] != "workspace" or parts[1] != "tests":
        raise ValueError("workspace/tests 내부의 테스트 파일만 실행할 수 있어.")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("상위 폴더 이동은 허용하지 않아.")
    if not re.fullmatch(r"test_[A-Za-z0-9_.-]+\.py", parts[-1]):
        raise ValueError("test_*.py 형식의 파일만 실행할 수 있어.")
    return value


def run_workspace_tests(paths: object, *, confirmed: bool, workspace_root: str | Path | None = None,
                        timeout: int = MAX_SECONDS) -> dict:
    if confirmed is not True:
        raise PermissionError("코드 실행 테스트는 실행 대상과 위험을 확인한 뒤 명시적으로 승인해야 해.")
    if not isinstance(paths, list) or not paths or len(paths) > MAX_TESTS:
        raise ValueError("1~5개의 테스트 파일 경로가 필요해.")
    if not isinstance(timeout, int) or not 1 <= timeout <= MAX_SECONDS:
        raise ValueError("테스트 제한 시간은 1~45초여야 해.")

    root = Path(workspace_root) if workspace_root is not None else Path(__file__).parent / "workspace"
    root = root.resolve()
    selected = []
    for raw in paths:
        relative = _test_path(raw)
        target = root.joinpath(*relative.split("/")[1:])
        resolved = target.resolve(strict=True)
        if root not in resolved.parents or not resolved.is_file() or target.is_symlink():
            raise ValueError("테스트 파일은 workspace 내부의 일반 파일이어야 해.")
        selected.append(resolved)
    if len(set(selected)) != len(selected):
        raise ValueError("중복된 테스트 파일이 있어.")

    env = {"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"}
    reports = []
    for test_file in selected:
        command = [
            sys.executable, "-I", "-c",
            "import runpy,sys; sys.path.insert(0,sys.argv[1]); runpy.run_path(sys.argv[2],run_name='__main__')",
            str(root), str(test_file),
        ]
        try:
            completed = subprocess.run(
                command, cwd=str(root), env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                timeout=timeout, check=False, shell=False,
            )
            reports.append({
                "path": str(test_file.relative_to(root)).replace("\\", "/"),
                "ok": completed.returncode == 0,
                "returnCode": completed.returncode,
                "timedOut": False,
                "output": completed.stdout[-MAX_OUTPUT:],
            })
        except subprocess.TimeoutExpired as exc:
            output = exc.stdout or ""
            if isinstance(output, bytes):
                output = output.decode("utf-8", errors="replace")
            reports.append({
                "path": str(test_file.relative_to(root)).replace("\\", "/"),
                "ok": False, "returnCode": None, "timedOut": True,
                "output": str(output)[-MAX_OUTPUT:],
            })
    return {
        "ok": all(item["ok"] for item in reports),
        "reports": reports,
        "execution": "completed" if all(not item["timedOut"] for item in reports) else "timed_out",
        "notice": "파일별 시간 제한은 최대 45초야. 이 실행기는 OS 보안 샌드박스가 아니므로 신뢰할 수 있는 코드만 승인해서 실행해.",
    }
