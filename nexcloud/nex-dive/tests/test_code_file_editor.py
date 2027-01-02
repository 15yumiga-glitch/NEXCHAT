import hashlib
import tempfile
import unittest
from pathlib import Path

from code_file_editor import edit_workspace_files


class WorkspaceFileEditorTests(unittest.TestCase):
    def test_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(PermissionError):
                edit_workspace_files([], confirmed=False, workspace_root=root)

    def test_edits_only_when_hash_matches(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "tests" / "sample.py"
            target.parent.mkdir()
            target.write_text("value = 1\n", encoding="utf-8")
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            result = edit_workspace_files([{
                "path": "workspace/tests/sample.py",
                "content": "value = 2\n",
                "expected_sha256": digest,
            }], confirmed=True, workspace_root=root)
            self.assertEqual(target.read_text(encoding="utf-8"), "value = 2\n")
            self.assertEqual(result["count"], 1)
            self.assertNotEqual(result["edited"][0]["sha256"], digest)

    def test_rejects_stale_hash(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "tests" / "sample.py"
            target.parent.mkdir()
            target.write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "파일이 변경됐어"):
                edit_workspace_files([{
                    "path": "workspace/tests/sample.py",
                    "content": "new",
                    "expected_sha256": "0" * 64,
                }], confirmed=True, workspace_root=root)

    def test_rejects_path_traversal_and_binary_files(self):
        with tempfile.TemporaryDirectory() as root:
            for path in ("workspace/../secret.py", "workspace\\\\secret.py", "workspace/image.png"):
                with self.assertRaises(ValueError):
                    edit_workspace_files([{
                        "path": path, "content": "x",
                        "expected_sha256": "0" * 64,
                    }], confirmed=True, workspace_root=root)


if __name__ == "__main__":
    unittest.main()
