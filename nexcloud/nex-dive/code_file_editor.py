"""Explicitly confirmed, hash-guarded edits to text files in the NEX DIVE workspace."""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path

MAX_FILES = 5
MAX_FILE_CHARS = 12000
MAX_TOTAL_CHARS = 40000
TEXT_EXTENSIONS = {
    ".py", ".txt", ".md", ".json", ".yaml", ".yml", ".toml", ".ini",
    ".csv", ".html", ".htm", ".css", ".js", ".ts", ".tsx", ".jsx",
    ".xml", ".sql", ".ps1", ".bat", ".vbs", ".sh", ".cfg", ".log",
}


def _safe_edit_path(value: object) -> str:
    if not isinstance(value, str) or not value or len(value) > 180:
        raise ValueError("파일 경로가 올바르지 않아.")
    if "\\\\" in value or value.startswith("/") or re.match(r"^[A-Za-z]:", value):
        raise ValueError("workspace 내부의 상대 경로만 허용해.")
    parts = value.split("/")
    if parts[0] != "workspace" or any(part in {"", ".", ".."} for part in parts):
        raise ValueError("모든 파일은 workspace/ 내부에 있어야 해.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", parts[-1]):
        raise ValueError("파일 이름에 허용되지 않는 문자가 있어.")
    if Path(parts[-1]).suffix.lower() not in TEXT_EXTENSIONS:
        raise ValueError("지원하지 않는 바이너리 또는 파일 형식이야.")
    return value


def edit_workspace_files(files: object, *, confirmed: bool,
                         workspace_root: str | Path | None = None) -> dict:
    if confirmed is not True:
        raise PermissionError("파일 편집은 사용자의 명시적 확인이 필요해.")
    if not isinstance(files, list) or not files or len(files) > MAX_FILES:
        raise ValueError("1~5개의 파일 편집 제안이 필요해.")

    root = Path(workspace_root) if workspace_root is not None else Path(__file__).parent / "workspace"
    root.mkdir(parents=True, exist_ok=True)
    root = root.resolve()
    prepared, total, seen = [], 0, set()

    for item in files:
        if not isinstance(item, dict):
            raise ValueError("파일 편집 제안 형식이 올바르지 않아.")
        relative = _safe_edit_path(item.get("path"))
        if relative in seen:
            raise ValueError("중복된 파일 경로가 있어.")
        seen.add(relative)
        content = item.get("content")
        expected = item.get("expected_sha256")
        if not isinstance(content, str) or len(content) > MAX_FILE_CHARS:
            raise ValueError("파일 내용은 문자열이며 파일당 12000자 이하여야 해.")
        if not isinstance(expected, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", expected):
            raise ValueError("기존 파일의 SHA-256 확인값이 필요해.")
        total += len(content)
        if total > MAX_TOTAL_CHARS:
            raise ValueError("전체 파일 내용이 40000자를 초과했어.")

        destination = root.joinpath(*relative.split("/")[1:])
        if destination.is_symlink() or not destination.is_file():
            raise FileNotFoundError(f"편집할 일반 파일을 찾을 수 없어: {relative}")
        resolved = destination.resolve(strict=True)
        if root not in resolved.parents:
            raise ValueError("workspace 밖의 파일은 편집할 수 없어.")
        original = resolved.read_bytes()
        actual = hashlib.sha256(original).hexdigest()
        if actual.lower() != expected.lower():
            raise RuntimeError(f"파일이 변경됐어. 최신 내용을 다시 읽고 편집해야 해: {relative}")
        try:
            original.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"UTF-8 텍스트 파일만 편집할 수 있어: {relative}") from exc
        prepared.append((relative, resolved, content.encode("utf-8"), actual))

    # Stage all replacements first. os.replace is atomic per file; this is not a
    # multi-file transaction, so a later OS-level failure may leave earlier edits.
    staged = []
    try:
        for relative, destination, data, old_hash in prepared:
            fd, temp_name = tempfile.mkstemp(prefix=".nex-edit-", dir=str(destination.parent))
            temp_path = Path(temp_name)
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            staged.append((relative, destination, temp_path, old_hash, data))
        edited = []
        for relative, destination, temp_path, old_hash, data in staged:
            current_hash = hashlib.sha256(destination.read_bytes()).hexdigest()
            if current_hash != old_hash:
                raise RuntimeError(f"편집 직전에 파일이 바뀌었어: {relative}")
            os.replace(temp_path, destination)
            edited.append({"path": relative, "bytes": len(data),
                           "previous_sha256": old_hash,
                           "sha256": hashlib.sha256(data).hexdigest()})
    finally:
        for _relative, _destination, temp_path, _old_hash, _data in staged:
            temp_path.unlink(missing_ok=True)

    return {
        "ok": True, "edited": edited, "count": len(edited),
        "workspace": str(root), "execution": "not_started",
        "notice": "SHA-256이 일치한 UTF-8 텍스트 파일만 교체했어. 파일은 실행하지 않았어.",
    }
