import tempfile, unittest
from pathlib import Path
from learning import LearningStore
from brain import think

class BrainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = LearningStore(str(Path(self.tmp.name) / "tasks.json"))
    def tearDown(self):
        self.tmp.cleanup()
    def test_explicit_web_search_is_planned(self):
        result = think("구글에서 파이썬 초보 강좌 검색해 줘", self.store)
        self.assertEqual(result["intent"], "web_search")
        self.assertEqual(result["plan"][0]["action"], "search-web")
        self.assertEqual(result["plan"][0]["query"], "파이썬 초보 강좌")

    def test_search_query_can_follow_search_verb(self):
        result = think("검색해 인공지능 기초", self.store)
        self.assertEqual(result["intent"], "web_search")
        self.assertEqual(result["plan"][0]["query"], "인공지능 기초")

    def test_search_without_topic_is_not_executed(self):
        from brain import extract_web_search_query
        self.assertIsNone(extract_web_search_query("검색해"))

    def test_understands_korean_app_request_without_executing(self):
        result = think("메모장 켜 줘", self.store)
        self.assertEqual(result["intent"], "open_app")
        self.assertEqual(result["plan"][0]["app"], "notepad")
        self.assertEqual(result["execution"], "not_started")
    def test_curated_training_example_is_loaded(self):
        result = think("계산기 실행해 줘", self.store)
        self.assertEqual(result["intent"], "open_app")
        self.assertEqual(result["plan"][0]["app"], "calculator")
    def test_stop_has_no_actions(self):
        result = think("지금 멈춰", self.store)
        self.assertEqual(result["intent"], "stop")
        self.assertEqual(result["plan"], [])
    def test_teaching_and_correction_are_explicit(self):
        teach = think("이 작업을 기억해", self.store)
        correction = think("아니 그게 아니라", self.store)
        self.assertEqual(teach["intent"], "teach")
        self.assertTrue(teach["requires_teaching"])
        self.assertEqual(correction["intent"], "correction")
        self.assertTrue(correction["requires_teaching"])
    def test_learned_task_is_reused(self):
        self.store.teach("내 작업공간 준비", [{"app": "notepad"}])
        result = think("내 작업공간 준비", self.store)
        self.assertEqual(result["intent"], "reuse_learned_task")
        self.assertEqual(result["trigger"], "내 작업공간 준비")
        self.assertEqual(result["plan"][0]["app"], "notepad")
    def test_negated_app_request_does_not_launch(self):
        result = think("계산기 열지 마", self.store)
        self.assertEqual(result["intent"], "no_action")
        self.assertEqual(result["plan"], [])
    def test_multiple_app_plan_preserves_spoken_order(self):
        result = think("메모장 열고 계산기 켜 줘", self.store)
        self.assertEqual([step["app"] for step in result["plan"]], ["notepad", "calculator"])
    def test_understands_korean_key_command_with_approval(self):
        result = think("엔터 눌러 줘", self.store)
        self.assertEqual(result["intent"], "press_key")
        self.assertEqual(result["plan"][0]["key"], "ENTER")
        self.assertEqual(result["plan"][0]["approval"], "required")

    def test_understands_user_named_letter_key_with_approval(self):
        result = think("A 눌러 줘", self.store)
        self.assertEqual(result["intent"], "press_key")
        self.assertEqual(result["plan"][0]["key"], "A")
        self.assertEqual(result["plan"][0]["approval"], "required")

    def test_understands_spoken_modifier_chord_with_approval(self):
        result = think("컨트롤 쉬프트 에스 눌러", self.store)
        self.assertEqual(result["intent"], "press_key")
        self.assertEqual(result["plan"][0]["key"], "CTRL+SHIFT+S")
        self.assertEqual(result["plan"][0]["approval"], "required")
    def test_positive_visual_click_request_is_detected(self):
        from brain import wants_visual_click
        self.assertTrue(wants_visual_click("설정 버튼 눌러"))
    def test_matchmaking_request_is_treated_as_visual_task(self):
        from brain import wants_visual_click
        self.assertTrue(wants_visual_click("게임 매칭해 줘"))
        self.assertTrue(wants_visual_click("매칭 시작해"))
        self.assertTrue(wants_visual_click("게임 매칭을 해 줘"))
    def test_negative_visual_click_request_is_not_executed(self):
        from brain import wants_visual_click
        self.assertFalse(wants_visual_click("설정 버튼 클릭하지 마"))
        self.assertFalse(wants_visual_click("이 버튼 누르면 안 돼"))
        self.assertFalse(wants_visual_click("do not click settings"))
    def test_mixed_app_and_key_plan_preserves_order(self):
        result = think("메모장 열고 엔터 눌러", self.store)
        self.assertEqual([step["action"] for step in result["plan"]], ["open-app", "press-key"])
    def test_selecting_second_app_after_mal_go(self):
        result = think("계산기 말고 메모장 열어", self.store)
        self.assertEqual(result["plan"][0]["app"], "notepad")
    def test_negative_first_app_does_not_block_selected_second_app(self):
        result = think("계산기 열지 말고 메모장 열어", self.store)
        self.assertEqual(result["plan"][0]["app"], "notepad")

if __name__ == "__main__":
    unittest.main()
