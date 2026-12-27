import tempfile
import unittest
from pathlib import Path

from learning import LearningStore
from practice import PracticeStore, run_self_practice, simulate_plan


class PracticeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.learning = LearningStore(str(root / "tasks.json"))
        self.practice = PracticeStore(str(root / "practice.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_self_practice_runs_only_sandbox_cases(self):
        report = run_self_practice(self.learning, self.practice)
        self.assertEqual(report["mode"], "sandbox-only")
        self.assertEqual(report["failed"], 0)
        self.assertGreater(report["new_training_examples"], 0)
        self.assertGreater(report["learned_from_practice"], 0)
        self.assertEqual(report["real_desktop_actions"], 0)
        self.assertGreater(report["simulated_desktop_steps"], 0)
        self.assertEqual(report["passed"], report["total"])
        self.assertGreaterEqual(report["total"], 10)
        self.assertEqual(self.practice.status()["runs"], 1)

    def test_builtin_practice_is_not_overridden_by_a_personal_routine(self):
        self.learning.teach("메모장 열어", [{"app": "calculator"}])
        report = run_self_practice(self.learning, self.practice)
        self.assertEqual(report["failed"], 0)

    def test_user_taught_examples_accumulate_in_local_dataset(self):
        task = self.learning.teach(
            "문서 저장 준비",
            [{"key": "CTRL+SHIFT+S"}, {"key": "ENTER"}],
        )
        example = self.practice.record_user_example(task["trigger"], task["steps"])
        self.assertEqual(example["source"], "user_taught")
        self.assertEqual(len(self.practice.list_examples()), 1)
        self.assertEqual(self.practice.list_examples()[0]["steps"][0]["key"], "CTRL+SHIFT+S")

    def test_self_practice_saves_only_verified_phrase_variants(self):
        report = run_self_practice(self.learning, self.practice)
        self.assertGreater(report["new_training_examples"], 0)
        verified = [
            item for item in self.practice.list_examples()
            if item["source"] == "self_practice_verified"
        ]
        self.assertGreater(len(verified), 0)

    def test_verified_example_lookup_requires_exact_phrase(self):
        self.practice.record_user_example(
            "내가 정한 키 명령",
            [{"action": "press-key", "key": "CTRL+SHIFT+S"}],
            source="self_practice_verified",
        )
        self.assertIsNotNone(self.practice.match_exact("내가 정한 키 명령"))
        self.assertIsNone(self.practice.match_exact("내가 정한 키 명령 비슷하게"))


    def test_self_practice_learns_unrecognized_phrase_by_exact_example(self):
        report = run_self_practice(self.learning, self.practice)
        self.assertIsNotNone(self.practice.match_exact("메모장 오픈해 줘"))
        self.assertGreater(report["learned_from_practice"], 0)

    def test_reteaching_same_phrase_updates_dataset_instead_of_duplicating(self):
        self.practice.record_user_example(
            "작업 시작", [{"action": "open-app", "app": "notepad"}]
        )
        self.practice.record_user_example(
            "작업 시작", [{"action": "open-app", "app": "calculator"}]
        )
        examples = self.practice.list_examples()
        self.assertEqual(len(examples), 1)
        self.assertEqual(examples[0]["steps"][0]["app"], "calculator")

    def test_sandbox_rehearses_visual_and_search_actions_without_execution(self):
        state = simulate_plan([
            {"action": "visual-click", "target": "매칭 시작 버튼"},
            {"action": "search-web", "query": "파이썬 기초"},
        ])
        self.assertEqual(state["visual_targets"], ["매칭 시작 버튼"])
        self.assertEqual(state["search_queries"], ["파이썬 기초"])

    def test_sandbox_rejects_unrecognized_action(self):
        with self.assertRaises(ValueError):
            simulate_plan([{"action": "run-shell", "command": "not allowed"}])

    def test_dataset_rejects_unapproved_actions(self):
        with self.assertRaises(ValueError):
            self.practice.record_user_example(
                "위험한 작업", [{"action": "run-shell", "command": "anything"}]
            )

    def test_dataset_rejects_unknown_apps_and_system_chords(self):
        with self.assertRaises(ValueError):
            self.practice.record_user_example(
                "알 수 없는 앱", [{"action": "open-app", "app": "browser"}]
            )
        with self.assertRaises(ValueError):
            self.practice.record_user_example(
                "시스템 키", [{"action": "press-key", "key": "CTRL+ALT+DELETE"}]
            )


if __name__ == "__main__":
    unittest.main()
