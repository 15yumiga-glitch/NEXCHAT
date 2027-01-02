import unittest
from io import BytesIO
from email.message import Message
from unittest.mock import patch

from page_reader import read_webpage, _validate_url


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
