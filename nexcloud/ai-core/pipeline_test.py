"""End-to-end CPU test for tokenizer, training, checkpoint recovery, and inference."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from tokenizer import NEXTokenizer


def run(*args):
    env = os.environ.copy()
    env.update({"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
    subprocess.run([sys.executable, *map(str, args)], check=True, timeout=180, env=env)


def main():
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="nex-ai-pipeline-") as temp:
        root = Path(temp)
        corpus = root / "corpus.txt"
        sentence = "NEX AI pipeline test. 넥스 인공지능 학습 검증 문장입니다. "
        corpus.write_text(sentence * 500, encoding="utf-8")
        tokenizer_path = root / "tokenizer.json"
        checkpoint = root / "checkpoint.pt"

        run(here / "train_tokenizer.py", "--data", corpus,
            "--out", tokenizer_path, "--vocab-size", "275")
        tokenizer = NEXTokenizer.load(tokenizer_path)
        assert tokenizer.decode(tokenizer.encode("한국어 round trip!")) == "한국어 round trip!"

        common = ["--data", corpus, "--tokenizer", tokenizer_path,
                  "--out", checkpoint, "--batch-size", "2",
                  "--eval-interval", "2", "--save-interval", "1", "--device", "cpu"]
        run(here / "train.py", *common, "--steps", "2")
        assert checkpoint.is_file() and checkpoint.stat().st_size > 0
        run(here / "train.py", *common, "--steps", "1", "--resume")

        import torch
        saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
        assert saved["step"] == 3
        assert saved["trained_from_scratch"] is True
        assert saved["config"]["vocab_size"] == tokenizer.vocab_size

        run(here / "serve_test.py", "--checkpoint", checkpoint, "--tokenizer", tokenizer_path)
        print("NEX AI tokenizer, training, checkpoint recovery, and local inference pipeline passed.")


if __name__ == "__main__":
    main()
