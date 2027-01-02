import unittest
from io import BytesIO
from email.message import Message
from unittest.mock import patch

from page_reader import read_webpage, read_site_pages, _validate_url


class _Response(BytesIO):
    def __init__(self, data, url="https://example.com/page"):
        super().__init__(data)
        self.headers = Message()
        self.headers["Content-Type"] = "text/html; charset=utf-8"
        self.url = url
    def geturl(self):
        return self.url


class PageReaderTests(unittest.TestCase):
    @patch("page_reader.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))])
    @patch("page_reader.build_opener")
    def test_reads_visible_page_text_and_skips_script_and_navigation(self, opener, _dns):
        html = b"""<html><head><title>Example title</title><script>secret()</script></head>
        <body><nav>Menu item</nav><main><h1>Heading</h1><p>Readable article text.</p>
        <script>ignore this</script></main></body></html>"""
        fake = _Response(html)
        opener.return_value.open.return_value.__enter__.return_value = fake
        result = read_webpage("https://example.com/page")
        self.assertEqual(result["title"], "Example title")
        self.assertIn("Readable article text.", result["text"])
        self.assertNotIn("ignore this", result["text"])
        self.assertNotIn("Menu item", result["text"])

    @patch("page_reader._read_with_browser", return_value={
        "ok": True, "url": "https://example.com/app", "title": "Rendered app",
        "text": "Loaded after JavaScript and scrolling.", "truncated": False,
        "characters": 39, "reader": "playwright-rendered-dom", "scrollRounds": 3,
    })
    @patch("page_reader.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))])
    @patch("page_reader.build_opener")
    def test_uses_browser_fallback_for_javascript_app_shell(self, opener, _dns, browser_reader):
        fake = _Response(b"<html><head><title>App</title></head><body><div id='root'></div></body></html>")
        opener.return_value.open.return_value.__enter__.return_value = fake
        result = read_webpage("https://example.com/app")
        self.assertEqual(result["reader"], "playwright-rendered-dom")
        self.assertIn("Loaded after JavaScript", result["text"])
        browser_reader.assert_called_once()


    def test_rendered_content_prefers_main_and_removes_hidden_chrome(self):
        from page_reader import _extract_rendered_content
        class FakePage:
            def evaluate(self, _script):
                return {"title": "Rendered", "text": "Article body only\\nImportant paragraph"}
        title, text = _extract_rendered_content(FakePage())
        self.assertEqual(title, "Rendered")
        self.assertIn("Article body only", text)
        self.assertNotIn("Navigation", text)


    @patch("page_reader.read_webpage")
    def test_site_reader_only_follows_same_origin_and_caps_pages(self, read_page):
        read_page.side_effect = [
            {"ok": True, "url": "https://example.com/", "title": "home", "text": "home", "links": ["/a", "https://other.example/x"]},
            {"ok": True, "url": "https://example.com/a", "title": "a", "text": "page a", "links": ["/b"]},
        ]
        with patch("page_reader._validate_url", side_effect=lambda value: value):
            result = read_site_pages("https://example.com/", max_pages=2)
        self.assertEqual(result["pageCount"], 2)
        self.assertEqual(read_page.call_count, 2)
        self.assertEqual(result["pagesRead"], 2)

    def test_rejects_localhost_and_non_http_schemes(self):
        with self.assertRaises(ValueError):
            _validate_url("http://127.0.0.1/private")
        with self.assertRaises(ValueError):
            _validate_url("file:///etc/passwd")

    @patch("page_reader.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("192.168.1.5", 0))])
    def test_rejects_private_dns_destinations(self, _dns):
        with self.assertRaises(ValueError):
            _validate_url("https://internal.example/page")


if __name__ == "__main__":
    unittest.main()
