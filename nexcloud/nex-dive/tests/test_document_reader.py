import sys
import types
import unittest
from unittest.mock import patch

import document_reader


class FakePage:
    def __init__(self, value):
        self.value = value

    def extract_text(self):
        return self.value


class FakeReader:
    def __init__(self, _stream, strict=False):
        self.is_encrypted = False
        self.pages = [FakePage("첫 페이지 내용"), FakePage("둘째 페이지 내용")]


class DocumentReaderTests(unittest.TestCase):
    def test_extract_joins_pages_with_real_newlines(self):
        fake_module = types.SimpleNamespace(PdfReader=FakeReader)
        with patch.dict(sys.modules, {"pypdf": fake_module}):
            result = document_reader._extract(b"%PDF-test", "sample.pdf")

        self.assertTrue(result["ok"])
        self.assertEqual(result["pageCount"], 2)
        self.assertIn("[페이지 1]\n첫 페이지 내용", result["text"])
        self.assertIn("[페이지 2]\n둘째 페이지 내용", result["text"])
        self.assertNotIn("\\n", result["text"])

    def test_analyze_pdf_uses_local_model_for_chunk_summaries_and_synthesis(self):
        source_text = "A" * 9500
        with patch.object(document_reader, "read_pdf_file", return_value={
            "ok": True, "source": "sample.pdf", "pageCount": 2,
            "text": source_text, "characters": len(source_text),
            "truncated": False, "reader": "pypdf",
        }), patch.object(document_reader, "complete", side_effect=[
            ("첫 구간 요약", "local"),
            ("둘째 구간 요약", "local"),
            ("전체 종합", "local"),
        ]) as complete:
            result = document_reader.analyze_pdf("sample.pdf")

        self.assertEqual(result["analysis"], "전체 종합")
        self.assertEqual(result["analyzedChunks"], 2)
        self.assertEqual(complete.call_count, 3)
        synthesis_messages = complete.call_args.args[0]
        self.assertIn("첫 구간 요약", synthesis_messages[1]["content"])
        self.assertIn("둘째 구간 요약", synthesis_messages[1]["content"])


if __name__ == "__main__":
    unittest.main()
