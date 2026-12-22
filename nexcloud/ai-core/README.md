# NEX AI 0.1 — original model core

This folder contains a small decoder-only Transformer whose weights start from random initialization. It does not load GPT, Astra, or another pretrained model. It learns next-byte prediction from UTF-8 text and saves its own checkpoint.

## Included
- A trainable PyTorch Transformer with causal self-attention.
- A simple byte tokenizer (UTF-8 bytes plus BOS/EOS/PAD IDs).
- Next-token training, separate validation split, gradient clipping, and checkpoint saving.
- A CPU smoke test for forward pass, finite loss, generation, and Korean UTF-8 round-trip.

## First experiment
Use Python 3.10+ and PyTorch 2.4+. Install requirements.txt, then run:

    python smoke_test.py
    python train.py --data ./your-permitted-training-corpus.txt --steps 500

The corpus must be UTF-8 text and large enough for separate training and validation windows (roughly 300 bytes minimum with this initial configuration). Only use text you created, have permission to use, or that is clearly licensed for this purpose. Do not include private conversations, credentials, or personal information without permission.

## Honest limitations
This is a research prototype, not a GPT/Astra-level assistant. Random weights know no language or facts before training. A small corpus only teaches patterns present in that corpus. The byte tokenizer is intentionally simple and inefficient for Korean. CPU training can be slow; larger useful models need substantial licensed data and GPU compute. Adding this code does not launch training or create a hosted model automatically.

Checkpoints contain model weights, architecture config, step, tokenizer identifier, and a trained-from-scratch marker. Keep checkpoints private until dataset rights and evaluation are reviewed.