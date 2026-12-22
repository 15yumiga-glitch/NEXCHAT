# NEX AI 0.2 — original model core

NEX AI is a small decoder-only Transformer initialized with random weights. It does not load GPT, Astra, or another pretrained model. It learns next-token prediction from permitted UTF-8 text and saves its own checkpoint.

## Included
- Causal Transformer with configurable vocabulary size.
- Byte-level BPE tokenizer trained from the supplied corpus (base 256 byte IDs plus BOS/EOS/PAD).
- Separate tokenizer fitting on the first 90% of the corpus and a held-out final 10% for language-model validation.
- Next-token training, gradient clipping, periodic train/validation loss, and checkpoint saving.
- Smoke tests for Korean/English tokenizer round-trip, tokenizer save/load, model forward/loss, and generation.

## Run locally
Use Python 3.10+ and install the dependencies:

    python -m pip install -r requirements.txt
    python smoke_test.py
    python train_tokenizer.py --data ./your-permitted-training-corpus.txt --out ./tokenizer.json --vocab-size 512
    python train.py --data ./your-permitted-training-corpus.txt --tokenizer ./tokenizer.json --steps 500

The corpus must be UTF-8 text and large enough for separate training and validation windows. The BPE tokenizer is intentionally dependency-free and designed for this early prototype, not production throughput. Its training implementation scans the corpus repeatedly, so start with a modest corpus and vocabulary. Only use text you created, have permission to use, or that is clearly licensed for this purpose. Do not include private conversations, credentials, or personal information without permission.

## Honest limitations
This is a research prototype, not a GPT/Astra-level assistant. Random weights know no language or facts before training. A small corpus only teaches patterns present in that corpus; a better tokenizer alone does not create intelligence. Useful conversational quality requires a much larger and diverse licensed corpus, substantially more model capacity, instruction/dialogue training, careful evaluation, and significant compute. CPU training is suitable only for small experiments. Adding this code does not launch training or create a hosted model automatically.

Checkpoints include model weights, architecture config, step, tokenizer merge data, and a trained-from-scratch marker. Keep checkpoints private until dataset rights and evaluation are reviewed.
