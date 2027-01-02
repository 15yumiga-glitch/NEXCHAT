"""Bounded PDF text extraction for NEX DIVE. Scanned-image OCR is intentionally separate."""
from __future__ import annotations
from pathlib import Path
from urllib.request import Request, build_opener
from page_reader import _SafeRedirect
from urllib.error import HTTPError, URLError
from page_reader import _validate_url

MAX_PDF_BYTES = 30 * 1024 * 1024
MAX_PAGES = 200
MAX_CHARS = 100_000

def _extract(data: bytes, source: str) -> dict:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("PDF 읽기 패키지가 없어. requirements-pdf.txt를 설치해 줘.") from exc
    import io
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ValueError("암호화된 PDF는 현재 지원하지 않아.")
        if len(reader.pages) > MAX_PAGES:
            raise ValueError(f"PDF는 최대 {MAX_PAGES}페이지까지 읽을 수 있어.")
        chunks = []
        for index, page in enumerate(reader.pages, 1):
            text = (page.extract_text() or "").strip()
            if text:
                chunks.append(f"[페이지 {index}]\\n{text}")
        combined = "\\n\\n".join(chunks)
        if not combined:
            raise RuntimeError("텍스트가 없는 스캔 PDF일 수 있어. OCR은 아직 지원하지 않아.")
        return {"ok": True, "source": source, "pageCount": len(reader.pages),
                "text": combined[:MAX_CHARS], "characters": min(len(combined), MAX_CHARS),
                "truncated": len(combined) > MAX_CHARS, "reader": "pypdf"}
    except (ValueError, RuntimeError):
        raise
    except Exception as exc:
        raise RuntimeError(f"PDF를 해석하지 못했어: {type(exc).__name__}") from exc

def read_pdf_file(path: str) -> dict:
    file = Path(path).expanduser().resolve(strict=True)
    if not file.is_file() or file.suffix.lower() != ".pdf":
        raise ValueError("PDF 파일 경로를 선택해 줘.")
    if file.stat().st_size > MAX_PDF_BYTES:
        raise ValueError("PDF 파일은 30MB 이하만 읽을 수 있어.")
    return _extract(file.read_bytes(), str(file))

def read_pdf_url(url: str, timeout: int = 30) -> dict:
    safe_url = _validate_url(url)
    request = Request(safe_url, headers={"User-Agent": "NEXDIVE-Reader/1.0", "Accept": "application/pdf"})
    try:
        with build_opener(_SafeRedirect()).open(request, timeout=timeout) as response:
            _validate_url(response.geturl())
            if response.headers.get_content_type() != "application/pdf":
                raise ValueError("주소가 PDF 파일을 반환하지 않았어.")
            data = response.read(MAX_PDF_BYTES + 1)
    except HTTPError as exc:
        raise RuntimeError(f"PDF 서버가 HTTP {exc.code}을 반환했어.") from exc
    except (URLError, OSError, TimeoutError) as exc:
        raise RuntimeError("PDF에 연결하지 못했어.") from exc
    if len(data) > MAX_PDF_BYTES:
        raise ValueError("PDF 파일은 30MB 이하만 읽을 수 있어.")
    return _extract(data, safe_url)
