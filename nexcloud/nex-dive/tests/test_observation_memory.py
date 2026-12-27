import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import observation_memory


class ObservationMemoryTests(unittest.TestCase):
    def test_records_only_text_descriptions_and_returns_recent_items(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(observation_memory, "memory_path", return_value=Path(tmp) / "observations.json"):
            observation_memory.record_observation("바탕 화면과 메모장 창이 보여.")
            observation_memory.record_observation("계산기 창이 열려 있어.")
            recent = observation_memory.recent_observations(1)
            self.assertEqual(len(recent), 1)
            self.assertEqual(recent[0]["description"], "계산기 창이 열려 있어.")
            saved = json.loads((Path(tmp) / "observations.json").read_text(encoding="utf-8"))
            self.assertNotIn("image", saved[0])
            self.assertEqual(len(saved), 2)

    def test_observation_limit_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(observation_memory, "memory_path", return_value=Path(tmp) / "observations.json"):
            for index in range(observation_memory.MAX_ITEMS + 5):
                observation_memory.record_observation(f"관찰 {index}")
            self.assertEqual(len(observation_memory.recent_observations(200)), observation_memory.MAX_ITEMS)


if __name__ == "__main__":
    unittest.main()
