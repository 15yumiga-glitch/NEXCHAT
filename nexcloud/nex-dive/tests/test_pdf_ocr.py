import sys
import types
import unittest
from unittest.mock import patch

import document_reader


class EmptyPage:
    def extract_text(self):
        return ""


class EmptyReader:
    def __init__(self, _stream, strict=False):
        self.is_encrypted = False
        self.pages = [EmptyPage()]


class OcrTests(unittest.TestCase):
    def test_scanned_page_uses_local_tesseract_ocr(self):
        class Pixmap:
            def tobytes(self, _format):
                return b"fake-png"

        class PdfPage:
            def get_pixmap(self, **_kwargs):
                return Pixmap()

        class PdfDocument:
            def __getitem__(self, _index):
                return PdfPage()

            def close(self):
                pass

        class FakeImage:
            def convert(self, _mode):
                return self

        fake_pil = types.SimpleNamespace(open=lambda _stream: FakeImage())
        fake_tesseract = types.SimpleNamespace(
            pytesseract=types.SimpleNamespace(tesseract_cmd="tesseract"),
            image_to_string=lambda *_args, **_kwargs: "스캔 문서에서 인식한 한국어",
        )
        fake_fitz = types.SimpleNamespace(
            Matrix=lambda *_args: object(),
            open=lambda **_kwargs: PdfDocument(),
        )
        modules = {
            "pypdf": types.SimpleNamespace(PdfReader=EmptyReader),
            "fitz": fake_fitz,
            "pytesseract": fake_tesseract,
            "PIL": types.SimpleNamespace(Image=fake_pil),
        }
        with patch.dict(sys.modules, modules):
            result = document_reader._extract(b"%PDF-test", "scanned.pdf")

        self.assertTrue(result["ok"])
        self.assertEqual(result["reader"], "pypdf+local-ocr")
        self.assertEqual(result["ocrPages"], 1)
        self.assertIn("스캔 문서에서 인식한 한국어", result["text"])

    def test_scanned_pdf_reports_missing_ocr_dependencies(self):
        with patch.dict(sys.modules, {"pypdf": types.SimpleNamespace(PdfReader=EmptyReader),
                                      "fitz": None, "pytesseract": None}):
            with self.assertRaisesRegex(RuntimeError, "Tesseract"):
                document_reader._extract(b"%PDF-test", "scanned.pdf")


if __name__ == "__main__":
    unittest.main()
