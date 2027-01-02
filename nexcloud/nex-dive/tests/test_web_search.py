import unittest
from unittest.mock import patch
from io import BytesIO

from web_search import fetch_search_results, summarize_search_results


class WebSearchTests(unittest.TestCase):
    def test_rss_results_are_parsed_and_links_are_http_only(self):
        rss = b"""<?xml version="1.0"?><rss><channel>
        <item><title>Python basics</title><description>Beginner guide</description><link>https://example.com/python</link></item>
        <item><title>Bad link</title><description>Ignore</description><link>javascript:alert(1)</link></item>
        </channel></rss>"""
        with patch("web_search.urlopen", return_value=BytesIO(rss)):
            results = fetch_search_results("python basics")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Python basics")
        self.assertEqual(results[0]["url"], "https://example.com/python")

    def test_search_query_is_validated_before_network(self):
        with patch("web_search.urlopen") as opened:
            with self.assertRaises(ValueError):
                fetch_search_results(" ")
        opened.assert_not_called()

    def test_summary_uses_local_chat_and_includes_sources(self):
        results = [{"title":"Result title","snippet":"Result excerpt","url":"https://example.com"}]
        with patch("web_search.chat_reply", return_value="요약") as chat, \
             patch("web_search.read_webpage", return_value={"title": "실제 페이지 제목", "text": "실제 페이지 본문"}) as reader:
            summary = summarize_search_results("테스트", results)
        self.assertEqual(summary, "요약")
        prompt = chat.call_args.args[0][0]["content"]
        self.assertIn("실제 페이지 제목", prompt)
        self.assertIn("실제 페이지 본문", prompt)
        self.assertIn("https://example.com", prompt)
        self.assertEqual(results[0]["pageRead"], "full-html-text")
        reader.assert_called_once_with("https://example.com", timeout=10)


if __name__ == "__main__":
    unittest.main()
