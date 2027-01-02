import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from train_lora import _supported_kwargs
from export_lora_gguf import build_command


class TrainingToolingTests(unittest.TestCase):
    def test_trainer_kwargs_follow_installed_signature(self):
        class LegacyTrainer:
            def __init__(self, model=None, tokenizer=None):
                pass

        values = {"model": "base", "tokenizer": "tok", "processing_class": "tok", "unused": 1}
        self.assertEqual(_supported_kwargs(LegacyTrainer, values),
                         {"model": "base", "tokenizer": "tok"})

    def test_lora_conversion_command_uses_argument_list(self):
        command = build_command(
            "python", Path("llama.cpp/convert_lora_to_gguf.py"),
            Path("base model"), Path("adapter"), Path("adapter.gguf"), "f16",
        )
        self.assertEqual(command[0], "python")
        self.assertIn("base model", command)
        self.assertEqual(command[-1], "adapter")
        self.assertNotIn("shell", command)

    def test_lora_conversion_command_selects_requested_precision(self):
        command = build_command(
            "python", Path("convert_lora_to_gguf.py"),
            Path("base"), Path("adapter"), Path("out.gguf"), "q8_0",
        )
        self.assertEqual(command[command.index("--outtype") + 1], "q8_0")


if __name__ == "__main__":
    unittest.main()
