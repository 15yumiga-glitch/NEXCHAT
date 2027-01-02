import unittest

from source_verification import inspect_sources


class SourceVerificationTests(unittest.TestCase):
    def test_marks_http_and_snippet_only_sources(self):
        result = inspect_sources([{
            "url": "http://example.org/article",
            "title": "Example",
            "snippet": "A sufficiently long search excerpt that is still not the full page body.",
            "pageRead": "snippet-fallback",
        }])
        item = result["sources"][0]
        self.assertFalse(item["https"])
        self.assertIn("not_https", item["flags"])
        self.assertIn("not_full_page_read", item["flags"])

    def test_marks_duplicate_and_aggregator_sources(self):
        source = {
            "url": "https://www.bing.com/search?q=example",
            "title": "Search result",
            "snippet": "A search excerpt with enough text to be useful for a quick preview.",
            "pageRead": "snippet-fallback",
        }
        result = inspect_sources([source, source])
        self.assertIn("search_or_aggregator_page", result["sources"][0]["flags"])
        self.assertIn("duplicate_url", result["sources"][1]["flags"])

    def test_https_is_not_claimed_as_truth(self):
        result = inspect_sources([{
            "url": "https://example.org/article",
            "title": "Example",
            "pageText": "x" * 300,
            "pageRead": "full-html-text",
        }])
        self.assertTrue(result["sources"][0]["https"])
        self.assertTrue(any("not factual accuracy" in x for x in result["limitations"]))

    def test_rejects_non_list(self):
        with self.assertRaises(ValueError):
            inspect_sources("not a list")


if __name__ == "__main__":
    unittest.main()
