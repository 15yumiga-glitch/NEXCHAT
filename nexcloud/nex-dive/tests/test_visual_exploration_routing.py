import unittest

from exploration import is_visual_exploration_request


class VisualExplorationRoutingTests(unittest.TestCase):
    def test_game_location_request_is_routed_to_visual_exploration(self):
        self.assertTrue(is_visual_exploration_request("게임에서 사격장을 찾아줘"))

    def test_map_exit_request_is_routed_to_visual_exploration(self):
        self.assertTrue(is_visual_exploration_request("맵에서 출구를 찾아봐"))

    def test_unrelated_file_search_is_not_routed(self):
        self.assertFalse(is_visual_exploration_request("파일에서 사진 찾아줘"))

    def test_general_question_is_not_routed(self):
        self.assertFalse(is_visual_exploration_request("사격장은 무슨 뜻이야?"))


if __name__ == "__main__":
    unittest.main()
