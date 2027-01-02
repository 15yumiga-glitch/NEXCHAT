import tempfile, unittest, threading
from pathlib import Path
from learning import LearningStore, interpret, parse_routine_steps

class LearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=LearningStore(str(Path(self.tmp.name)/"tasks.json"))
    def tearDown(self): self.tmp.cleanup()
    def test_guided_step_parser_keeps_order(self):
        self.assertEqual(
            parse_routine_steps("메모장, Enter, 계산기, Tab"),
            [{"app": "notepad"}, {"key": "ENTER"}, {"app": "calculator"}, {"key": "TAB"}],
        )

    def test_guided_step_parser_rejects_unknown_action(self):
        with self.assertRaisesRegex(ValueError, "UNKNOWN_STEP"):
            parse_routine_steps("메모장, 임의 명령")

    def test_guided_step_parser_enforces_step_limit(self):
        with self.assertRaisesRegex(ValueError, "STEP_COUNT"):
            parse_routine_steps("메모장, 계산기, 그림판, 파일 탐색기, Enter, Tab, Esc, 위쪽, 아래쪽")

    def test_guided_step_parser_rejects_empty_sequence(self):
        with self.assertRaisesRegex(ValueError, "STEP_SEQUENCE_REQUIRED"):
            parse_routine_steps(" , ")

    def test_guided_step_parser_accepts_user_defined_keys_and_chords(self):
        self.assertEqual(
            parse_routine_steps("메모장, A, Ctrl+Shift+S, F5, 스페이스바"),
            [
                {"app": "notepad"},
                {"key": "A"},
                {"key": "CTRL+SHIFT+S"},
                {"key": "F5"},
                {"key": "SPACE"},
            ],
        )

    def test_musescore_app_alias_is_understood(self):
        result = interpret("뮤즈스코어 열어", self.store)
        self.assertEqual(result["steps"], [{"action": "open-app", "app": "musescore"}])

    def test_musescore_is_an_allowlisted_app_for_taught_routines(self):
        self.store.teach("악보 작업 시작", [{"app": "musescore"}])
        result = interpret("악보 작업 시작", self.store)
        self.assertEqual(result["kind"], "learned_task")
        self.assertEqual(result["steps"], [{"action": "open-app", "app": "musescore"}])

    def test_spoken_single_letter_key_is_understood(self):
        result = interpret("A 눌러 줘", self.store)
        self.assertEqual(result["steps"], [{"action": "press-key", "key": "A"}])

    def test_spoken_korean_letter_name_is_understood(self):
        result = interpret("에스 눌러 줘", self.store)
        self.assertEqual(result["steps"], [{"action": "press-key", "key": "S"}])

    def test_spoken_function_key_is_understood(self):
        result = interpret("F5 눌러", self.store)
        self.assertEqual(result["steps"], [{"action": "press-key", "key": "F5"}])

    def test_spoken_korean_function_key_is_understood(self):
        result = interpret("에프 5 눌러", self.store)
        self.assertEqual(result["steps"], [{"action": "press-key", "key": "F5"}])

    def test_spoken_numpad_key_is_understood(self):
        result = interpret("NumPad 7 눌러", self.store)
        self.assertEqual(result["steps"], [{"action": "press-key", "key": "NUMPAD7"}])

    def test_attached_korean_key_suffix_is_understood(self):
        self.assertEqual(
            interpret("A키 눌러", self.store)["steps"],
            [{"action": "press-key", "key": "A"}],
        )
        self.assertEqual(
            interpret("F5를 눌러 줘", self.store)["steps"],
            [{"action": "press-key", "key": "F5"}],
        )

    def test_attached_korean_key_suffix_with_spoken_chord_is_understood(self):
        self.assertEqual(
            interpret("컨트롤 쉬프트 에스키 눌러", self.store)["steps"],
            [{"action": "press-key", "key": "CTRL+SHIFT+S"}],
        )

    def test_two_spoken_keys_are_kept_in_order(self):
        result = interpret("Ctrl+Shift+S 누르고 A 눌러", self.store)
        self.assertEqual(
            result["steps"],
            [
                {"action": "press-key", "key": "CTRL+SHIFT+S"},
                {"action": "press-key", "key": "A"},
            ],
        )

    def test_key_entry_verbs_are_understood(self):
        self.assertEqual(
            interpret("F5 입력해 줘", self.store)["steps"],
            [{"action": "press-key", "key": "F5"}],
        )
        self.assertEqual(
            interpret("A 입력하지 마", self.store)["kind"],
            "no_action",
        )

    def test_app_and_multiple_spoken_keys_keep_order(self):
        result = interpret("메모장 열고 Ctrl+Shift+S 누르고 에프 5 눌러", self.store)
        self.assertEqual(
            result["steps"],
            [
                {"action": "open-app", "app": "notepad"},
                {"action": "press-key", "key": "CTRL+SHIFT+S"},
                {"action": "press-key", "key": "F5"},
            ],
        )

    def test_direct_key_sequences_are_bounded_to_eight_steps(self):
        result = interpret(
            "A 누르고 B 누르고 C 누르고 D 누르고 E 누르고 F 누르고 G 누르고 H 누르고 I 눌러",
            self.store,
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], "too_many_steps")

    def test_spoken_modifier_chord_is_understood(self):
        result = interpret("Ctrl+Shift+S 눌러 줘", self.store)
        self.assertEqual(result["steps"], [{"action": "press-key", "key": "CTRL+SHIFT+S"}])

    def test_spoken_korean_modifier_chord_is_understood(self):
        result = interpret("컨트롤 쉬프트 에스 눌러", self.store)
        self.assertEqual(result["steps"], [{"action": "press-key", "key": "CTRL+SHIFT+S"}])

    def test_mixed_app_then_custom_key_keeps_order(self):
        result = interpret("메모장 열고 A 눌러", self.store)
        self.assertEqual(
            [(step["action"], step.get("app") or step.get("key")) for step in result["steps"]],
            [("open-app", "notepad"), ("press-key", "A")],
        )

    def test_mixed_key_then_app_keeps_order(self):
        result = interpret("엔터 누르고 메모장 열어", self.store)
        self.assertEqual(
            [(step["action"], step.get("app") or step.get("key")) for step in result["steps"]],
            [("press-key", "ENTER"), ("open-app", "notepad")],
        )

    def test_teach_and_reuse(self):
        self.store.teach("작업공간 준비해",[{"app":"notepad"},{"app":"calculator"}])
        result=interpret("작업공간 준비해 줘",self.store)
        self.assertEqual(result["kind"],"learned_task")
        self.assertEqual(len(result["steps"]),2)
    def test_reject_arbitrary_action(self):
        with self.assertRaises(ValueError): self.store.teach("위험한 작업",[{"app":"shell"}])
    def test_forget_removes_only_matching_trigger(self):
        self.store.teach("작업공간 준비", [{"app": "notepad"}])
        self.store.teach("게임 준비", [{"app": "calculator"}])
        self.assertTrue(self.store.forget("작업 공간 준비"))
        self.assertFalse(self.store.forget("없는 작업"))
        self.assertEqual([task["trigger"] for task in self.store.list_tasks()], ["게임 준비"])

    def test_forget_rejects_empty_trigger(self):
        with self.assertRaises(ValueError):
            self.store.forget(" ")

    def test_reteach_with_spacing_variation_updates_same_routine(self):
        self.store.teach("작업공간 준비", [{"app": "notepad"}])
        updated = self.store.teach("작업 공간 준비", [{"app": "calculator"}])
        self.assertEqual(len(self.store.list_tasks()), 1)
        self.assertEqual(updated["steps"][0]["app"], "calculator")

    def test_reteach_updates_existing_trigger(self):
        self.store.teach("작업공간 준비", [{"app": "notepad"}])
        updated = self.store.teach("작업공간 준비", [{"app": "calculator"}])
        self.assertEqual(len(self.store.list_tasks()), 1)
        self.assertEqual(updated["steps"][0]["app"], "calculator")
    def test_empty_steps_are_rejected(self):
        with self.assertRaises(ValueError): self.store.teach("빈 작업", [])
    def test_builtin_intent(self):
        self.assertEqual(interpret("계산기 열어",self.store)["steps"][0]["app"],"calculator")
    def test_multi_app_command_keeps_spoken_order(self):
        result = interpret("메모장 열고 계산기 켜 줘", self.store)
        self.assertEqual([step["app"] for step in result["steps"]], ["notepad", "calculator"])
    def test_negated_app_is_skipped_when_another_is_requested(self):
        result = interpret("메모장 열지 말고 계산기 켜 줘", self.store)
        self.assertEqual([step["app"] for step in result["steps"]], ["calculator"])
    def test_all_negated_apps_create_no_action(self):
        result = interpret("계산기 열지 마", self.store)
        self.assertEqual(result["kind"], "no_action")
        self.assertEqual(result["steps"], [])
    def test_executing_not_is_respected(self):
        result = interpret("계산기 실행하지 마", self.store)
        self.assertEqual(result["kind"], "no_action")
        self.assertEqual(result["steps"], [])
    def test_not_allowed_to_open_is_respected(self):
        result = interpret("메모장 열면 안 돼", self.store)
        self.assertEqual(result["kind"], "no_action")
        self.assertEqual(result["steps"], [])
    def test_keyboard_step_is_validated_and_saved(self):
        task = self.store.teach("폼 이동", [{"key": "enter"}, {"key": "TAB"}])
        self.assertEqual(task["steps"], [{"action": "press-key", "key": "ENTER"}, {"action": "press-key", "key": "TAB"}])
    def test_arbitrary_key_is_rejected_in_routine(self):
        with self.assertRaises(ValueError): self.store.teach("임의 키", [{"key": "CTRL+ALT+DELETE"}])
    def test_korean_enter_command_creates_key_action(self):
        result = interpret("엔터 눌러 줘", self.store)
        self.assertEqual(result["steps"], [{"action": "press-key", "key": "ENTER"}])
    def test_app_then_key_command_preserves_spoken_order(self):
        result = interpret("메모장 열고 엔터 눌러", self.store)
        self.assertEqual([step["action"] for step in result["steps"]], ["open-app", "press-key"])
    def test_key_then_app_command_preserves_spoken_order(self):
        result = interpret("엔터 누르고 메모장 열어", self.store)
        self.assertEqual([step["action"] for step in result["steps"]], ["press-key", "open-app"])
    def test_negative_key_command_creates_no_action(self):
        result = interpret("엔터 누르지 마", self.store)
        self.assertEqual(result["kind"], "no_action")
    def test_matching_ignores_korean_spacing_variations(self):
        self.store.teach("작업공간 준비해", [{"app": "notepad"}])
        result = interpret("작업 공간 준비해 줘", self.store)
        self.assertEqual(result["kind"], "learned_task")
    def test_longest_matching_trigger_wins(self):
        self.store.teach("작업", [{"app": "calculator"}])
        self.store.teach("작업공간 준비", [{"app": "notepad"}])
        result = interpret("내 작업공간 준비해 줘", self.store)
        self.assertEqual(result["steps"][0]["app"], "notepad")
    def test_concurrent_teaching_keeps_all_tasks(self):
        errors = []
        def add(index):
            try: self.store.teach(f"작업 {index}", [{"app": "notepad"}])
            except Exception as exc: errors.append(exc)
        threads = [threading.Thread(target=add, args=(i,)) for i in range(20)]
        for thread in threads: thread.start()
        for thread in threads: thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(self.store.list_tasks()), 20)

if __name__ == "__main__": unittest.main()
