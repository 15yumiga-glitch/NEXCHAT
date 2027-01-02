import unittest
from unittest.mock import patch
from deep_research import research


class DeepResearchTests(unittest.TestCase):
    @patch("deep_research.analyze_task", return_value={"answer": "교차 검토 결과", "mode": "local-multi-perspective", "provider": "nex-dive-local"})
    @patch("deep_research.fetch_search_results")
    @patch("deep_research.read_site_pages", side_effect=lambda url, max_pages, timeout: {
        "pages": [{"ok": True, "url": url, "title": "본문 제목", "text": "실제 본문 내용"}],
        "pageCount": 1,
    })
    @patch("deep_research.complete")
    def test_plans_multiple_queries_reads_pages_deduplicates_sources_and_synthesizes(self, complete, read_site, search, analyze):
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
        self.assertIn("실제 본문 내용", analyze.call_args.kwargs["evidence"])
        self.assertEqual(result["pageReadCount"], 2)
        self.assertEqual(read_site.call_count, 2)


    @patch("deep_research.analyze_task", return_value={"answer": "근거 기반 답변", "mode": "local-multi-perspective", "provider": "nex-dive-local"})
    @patch("deep_research.fetch_search_results")
    @patch("deep_research.read_site_pages")
    @patch("deep_research.read_webpage")
    @patch("deep_research.complete")
    def test_evidence_budget_includes_later_sources_and_requires_citations(self, complete, read_page, read_site, search, analyze):
        complete.return_value = ('{"queries":["독립 출처 조사"]}', "nex-dive-local")
        search.return_value = [
            {"title": f"출처 {i}", "snippet": f"발췌 {i}", "url": f"https://host{i}.example/article"}
            for i in range(1, 7)
        ]
        read_site.side_effect = [
            {"pages": [{"ok": True, "url": f"https://host{i}.example/article",
                        "title": f"본문 {i}", "text": (f"UNIQUE_EVIDENCE_{i} " * 700)}]}
            for i in range(1, 4)
        ]
        read_page.side_effect = [
            {"title": f"본문 {i}", "text": (f"UNIQUE_EVIDENCE_{i} " * 700)}
            for i in range(4, 7)
        ]
        result = research("여러 출처를 비교해 줘")
        evidence = analyze.call_args.kwargs["evidence"]
        for i in range(1, 7):
            self.assertIn(f"UNIQUE_EVIDENCE_{i}", evidence)
        self.assertIn("핵심 사실 주장마다 [출처 번호]", evidence)
        self.assertEqual(result["pageReadCount"], 6)

    def test_rejects_empty_research_topic(self):
        with self.assertRaises(ValueError):
            research("")


if __name__ == "__main__":
    unittest.main()
