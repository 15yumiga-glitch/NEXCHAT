import unittest
from unittest.mock import patch
from deep_research import research


class DeepResearchTests(unittest.TestCase):
    @patch("deep_research.analyze_task", return_value={"answer": "교차 검토 결과", "mode": "local-multi-perspective", "provider": "nex-dive-local"})
    @patch("deep_research.fetch_search_results")
    @patch("deep_research.complete")
    def test_plans_multiple_queries_deduplicates_sources_and_synthesizes(self, complete, search, analyze):
        complete.return_value = ('{"queries":["첫 검색 질문","두 번째 검색 질문"]}', "nex-dive-local")
        search.side_effect = [
            [{"title": "출처 A", "snippet": "근거 A", "url": "https://example.com/a"}],
            [{"title": "출처 A 중복", "snippet": "근거 A", "url": "https://example.com/a"},
             {"title": "출처 B", "snippet": "근거 B", "url": "https://example.com/b"}],
        ]
        result = research("주제 조사해 줘")
        self.assertEqual(result["answer"], "교차 검토 결과")
        self.assertEqual(len(result["queries"]), 2)
        self.assertEqual([x["url"] for x in result["sources"]], ["https://example.com/a", "https://example.com/b"])
        self.assertEqual(analyze.call_count, 1)
        self.assertIn("https://example.com/b", analyze.call_args.kwargs["evidence"])

    def test_rejects_empty_research_topic(self):
        with self.assertRaises(ValueError):
            research("")


if __name__ == "__main__":
    unittest.main()
