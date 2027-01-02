"""Explicitly confirmed, create-only application of NEX DIVE code proposals.

Files are confined to the local workspace. Existing files are never overwritten,
symlinks are rejected, and generated code is never executed.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

MAX_FILES = 5
MAX_FILE_CHARS = 12000
MAX_TOTAL_CHARS = 40000


def _safe_relative_path(value: object) -> str:
    if not isinstance(value, str) or not value or len(value) > 180:
        raise ValueError("파일 경로가 올바르지 않아.")
    if "\\" in value or value.startswith("/") or re.match(r"^[A-Za-z]:", value):
        raise ValueError("workspace 내부의 상대 경로만 허용해.")
    parts = value.split("/")
    if parts[0] != "workspace" or any(part in {"", ".", ".."} for part in parts):
        raise ValueError("모든 파일은 workspace/ 내부에 있어야 해.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", parts[-1]):
        raise ValueError("파일 이름에 허용되지 않는 문자가 있어.")
    return value


def apply_code_proposal(files: object, *, confirmed: bool, workspace_root: str | Path | None = None) -> dict:
    if confirmed is not True:
        raise PermissionError("파일 생성은 사용자의 명시적 확인이 필요해.")
    if not isinstance(files, list) or not files or len(files) > MAX_FILES:
        raise ValueError("1~5개의 파일 제안이 필요해.")

    root = Path(workspace_root) if workspace_root is not None else Path(__file__).parent / "workspace"
    root.mkdir(parents=True, exist_ok=True)
    root = root.resolve()
    prepared, total = [], 0
    for item in files:
        if not isinstance(item, dict):
            raise ValueError("파일 제안 형식이 올바르지 않아.")
        relative = _safe_relative_path(item.get("path"))
        content = item.get("content")
        if not isinstance(content, str) or len(content) > MAX_FILE_CHARS:
            raise ValueError("파일 내용은 문자열이며 파일당 12000자 이하여야 해.")
        total += len(content)
        if total > MAX_TOTAL_CHARS:
            raise ValueError("전체 파일 내용이 40000자를 초과했어.")
        destination = root.joinpath(*relative.split("/")[1:])
        parent = destination.parent
        parent.mkdir(parents=True, exist_ok=True)
        resolved_parent = parent.resolve()
        if resolved_parent != root and root not in resolved_parent.parents:
            raise ValueError("workspace 밖으로 나가는 경로는 허용하지 않아.")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"기존 파일은 덮어쓰지 않아: {relative}")
        prepared.append((relative, destination, content.encode("utf-8")))

    created = []
    try:
        for relative, destination, data in prepared:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            fd = os.open(destination, flags, 0o600)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
            except Exception:
                try:
                    destination.unlink(missing_ok=True)
                finally:
                    raise
            created.append({"path": relative, "bytes": len(data)})
    except Exception:
        for item in created:
            (root / Path(*item["path"].split("/")[1:])).unlink(missing_ok=True)
        raise

    return {
        "ok": True,
        "created": created,
        "count": len(created),
        "workspace": str(root),
        "execution": "not_started",
        "overwrites": False,
        "notice": "확인된 파일만 workspace에 생성했어. 코드는 실행하지 않았어.",
    }
