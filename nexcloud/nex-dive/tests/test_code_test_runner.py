import tempfile
import unittest
from pathlib import Path

from code_test_runner import run_workspace_tests


class CodeTestRunnerTests(unittest.TestCase):
    def test_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(PermissionError):
                run_workspace_tests(["workspace/tests/test_sample.py"], confirmed=False,
                                    workspace_root=temp)

    def test_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                run_workspace_tests(["workspace/tests/../../outside.py"], confirmed=True,
                                    workspace_root=temp)

    def test_only_test_prefixed_python_files_are_allowed(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                run_workspace_tests(["workspace/tests/helper.py"], confirmed=True,
                                    workspace_root=temp)


if __name__ == "__main__":
    unittest.main()
