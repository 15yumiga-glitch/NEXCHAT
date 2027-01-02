import unittest
from unittest.mock import patch

from diagnostics import collect_diagnostics, _probe


class DiagnosticsTests(unittest.TestCase):
    def test_probe_reports_unreachable_local_model_server(self):
        with patch("diagnostics.urlopen", side_effect=OSError("offline")):
            result = _probe("http://127.0.0.1:8080/v1/chat/completions")
        self.assertFalse(result["available"])
        self.assertEqual(result["error"], "UNREACHABLE")

    def test_diagnostics_lists_all_roles_without_claiming_model_quality(self):
        config = {
            "provider": "nex-dive-local",
            "model": "local-model",
            "url": "http://127.0.0.1:8080/v1/chat/completions",
        }
        with patch("diagnostics.provider_config", return_value=config), \
             patch("diagnostics._probe", return_value={"available": True, "http_status": 200}):
            result = collect_diagnostics()
        self.assertTrue(result["ok"])
        self.assertEqual(set(result["routes"]), {"default", "planner", "researcher", "critic", "synthesis", "vision"})
        self.assertEqual(result["model_server_count"], 1)
        self.assertFalse(result["independent_role_servers"])
        self.assertTrue(all(item["available"] for item in result["routes"].values()))


if __name__ == "__main__":
    unittest.main()
