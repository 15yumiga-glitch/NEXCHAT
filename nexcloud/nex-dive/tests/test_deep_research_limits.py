import os
import unittest
from unittest.mock import patch

from deep_research import research_limits, _plan_queries, _page_read_plan


class ResearchLimitTests(unittest.TestCase):
    def test_defaults_allow_broad_but_bounded_research(self):
        with patch.dict(os.environ, {}, clear=True):
            limits = research_limits()
        self.assertEqual(limits["max_queries"], 6)
        self.assertEqual(limits["max_sources"], 30)
        self.assertEqual(limits["max_page_reads"], 24)

    def test_environment_values_are_clamped(self):
        values = {
            "NEX_DIVE_RESEARCH_MAX_QUERIES": "99",
            "NEX_DIVE_RESEARCH_MAX_SOURCES": "1000",
            "NEX_DIVE_RESEARCH_MAX_PAGE_READS": "0",
            "NEX_DIVE_RESEARCH_MAX_PAGES_PER_SITE": "-5",
        }
        with patch.dict(os.environ, values, clear=True):
            limits = research_limits()
        self.assertEqual(limits["max_queries"], 8)
        self.assertEqual(limits["max_sources"], 60)
        self.assertEqual(limits["max_page_reads"], 3)
        self.assertEqual(limits["max_pages_per_site"], 1)

    def test_actual_page_budget_includes_related_site_pages(self):
        site_seeds, seed_urls = _page_read_plan(24, 3)
        self.assertEqual(site_seeds, 6)
        self.assertEqual(seed_urls, 12)
        self.assertLessEqual(site_seeds * 3 + (seed_urls - site_seeds), 24)

    def test_page_budget_handles_small_limits(self):
        site_seeds, seed_urls = _page_read_plan(3, 6)
        self.assertEqual(site_seeds, 0)
        self.assertEqual(seed_urls, 3)

    def test_query_planner_falls_back_to_distinct_angles(self):
        with patch("deep_research.complete", side_effect=RuntimeError("offline")):
            queries = _plan_queries("NEX AI 에이전트 조사", timeout=1, max_queries=6)
        self.assertGreaterEqual(len(queries), 3)
        self.assertEqual(len(queries), len(set(queries)))
        self.assertTrue(all(2 <= len(query) <= 240 for query in queries))


if __name__ == "__main__":
    unittest.main()
