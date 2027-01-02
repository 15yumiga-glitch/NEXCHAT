import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import local_ai_setup


class LocalAISetupTests(unittest.TestCase):
    def test_runtime_config_uses_conservative_memory_settings(self):
        with patch.object(local_ai_setup, "_memory_bytes", return_value=8 * 1024**3), \
             patch.object(local_ai_setup.os, "cpu_count", return_value=8):
            config = local_ai_setup._runtime_config()
        self.assertEqual(config["context_size"], 4096)
        self.assertEqual(config["threads"], 7)

    def test_runtime_config_allows_larger_context_with_more_ram(self):
        with patch.object(local_ai_setup, "_memory_bytes", return_value=32 * 1024**3), \
             patch.object(local_ai_setup.os, "cpu_count", return_value=16):
            config = local_ai_setup._runtime_config()
        self.assertEqual(config["context_size"], 8192)
        self.assertEqual(config["threads"], 15)

    def test_safe_extract_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../outside.txt", "not allowed")
            with self.assertRaises(local_ai_setup.LocalAISetupError):
                local_ai_setup._safe_extract_server(archive, root / "extract")

    def test_safe_extract_finds_server_executable(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "runtime.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("bin/llama-server.exe", "fake executable")
            result = local_ai_setup._safe_extract_server(archive, root / "extract")
            self.assertEqual(result.name, "llama-server.exe")
            self.assertTrue(result.is_file())


if __name__ == "__main__":
    unittest.main()
