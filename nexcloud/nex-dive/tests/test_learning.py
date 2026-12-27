import tempfile, unittest
from pathlib import Path
from learning import LearningStore, interpret

class LearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=LearningStore(str(Path(self.tmp.name)/"tasks.json"))
    def tearDown(self): self.tmp.cleanup()
    def test_teach_and_reuse(self):
        self.store.teach("작업공간 준비해",[{"app":"notepad"},{"app":"calculator"}])
        result=interpret("작업공간 준비해 줘",self.store)
        self.assertEqual(result["kind"],"learned_task")
        self.assertEqual(len(result["steps"]),2)
    def test_reject_arbitrary_action(self):
        with self.assertRaises(ValueError): self.store.teach("위험한 작업",[{"app":"shell"}])
    def test_reteach_updates_existing_trigger(self):
        self.store.teach("작업공간 준비", [{"app": "notepad"}])
        updated = self.store.teach("작업공간 준비", [{"app": "calculator"}])
        self.assertEqual(len(self.store.list_tasks()), 1)
        self.assertEqual(updated["steps"][0]["app"], "calculator")

    def test_empty_steps_are_rejected(self):
        with self.assertRaises(ValueError):
            self.store.teach("빈 작업", [])

    def test_builtin_intent(self):
        self.assertEqual(interpret("계산기 열어",self.store)["steps"][0]["app"],"calculator")

if __name__ == "__main__": unittest.main()
