import tempfile
import unittest
from pathlib import Path

from code_workspace import apply_code_proposal


class CodeWorkspaceTests(unittest.TestCase):
    def test_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(PermissionError):
                apply_code_proposal(
                    [{"path": "workspace/hello.py", "content": "print('hi')"}],
                    confirmed=False, workspace_root=tmp,
                )

    def test_creates_only_inside_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = apply_code_proposal(
                [{"path": "workspace/hello.py", "content": "answer = 42\n"}],
                confirmed=True, workspace_root=tmp,
            )
            target = Path(tmp) / "hello.py"
            self.assertTrue(target.is_file())
            self.assertEqual(target.read_text(encoding="utf-8"), "answer = 42\n")
            self.assertEqual(result["count"], 1)
            self.assertEqual(result["execution"], "not_started")

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "hello.py"
            target.write_text("keep me", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                apply_code_proposal(
                    [{"path": "workspace/hello.py", "content": "replace"}],
                    confirmed=True, workspace_root=tmp,
                )
            self.assertEqual(target.read_text(encoding="utf-8"), "keep me")

    def test_rejects_path_traversal_and_absolute_paths(self):
        for path in ("workspace/../outside.txt", "/tmp/outside.txt", "C:/outside.txt"):
            with self.subTest(path=path), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):
                    apply_code_proposal(
                        [{"path": path, "content": "x"}],
                        confirmed=True, workspace_root=tmp,
                    )

    def test_rejects_symlink_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root.parent / (root.name + "-outside.txt")
            outside.write_text("safe", encoding="utf-8")
            try:
                (root / "link.txt").symlink_to(outside)
                with self.assertRaises(FileExistsError):
                    apply_code_proposal(
                        [{"path": "workspace/link.txt", "content": "bad"}],
                        confirmed=True, workspace_root=root,
                    )
                self.assertEqual(outside.read_text(encoding="utf-8"), "safe")
            finally:
                outside.unlink(missing_ok=True)

    def test_rejects_oversized_proposal(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                apply_code_proposal(
                    [{"path": "workspace/large.txt", "content": "x" * 12001}],
                    confirmed=True, workspace_root=tmp,
                )


if __name__ == "__main__":
    unittest.main()
