# NEX AI 0.2 — original model core

NEX AI is a small decoder-only Transformer initialized with random weights. It does not load GPT, Astra, or another pretrained model. It learns next-token prediction from permitted UTF-8 text and saves its own checkpoint.

## Included
- Causal Transformer with configurable vocabulary size.
- Byte-level BPE tokenizer trained from an approved corpus.
- Training with validation metrics, gradient clipping, atomic periodic checkpoints (including optimizer state), and resumable training after interruption.
- Local OpenAI-compatible inference HTTP server with bearer-token protection when bound beyond loopback.
- Guarded self-training worker that notices revisions to a human-approved dataset manifest and continues training automatically.
- Smoke tests for tokenizer round-trip, model forward/loss, checkpoint recovery, inference HTTP/auth/validation, and approved-data safeguards.

## Run locally
Use Python 3.10+ and install dependencies:

    python -m pip install -r requirements.txt
    python smoke_test.py
    python pipeline_test.py  # tokenizer, training, checkpoint recovery, and HTTP inference

First prepare a UTF-8 corpus containing only text you created, have permission to use, or that is clearly licensed for model training. Fit the tokenizer once and keep it fixed for subsequent resumed training:

    python train_tokenizer.py --data ./initial-approved-corpus.txt --out ./tokenizer.json --vocab-size 512
    python train.py --data ./initial-approved-corpus.txt --tokenizer ./tokenizer.json --steps 500 --save-interval 25

After training, start the local model API:

    python serve.py --checkpoint ./checkpoints/nex-ai-0.2.pt --tokenizer ./tokenizer.json --host 127.0.0.1 --port 8090

The API exposes GET /health and POST /v1/chat/completions. It uses the checkpoint produced by this project; no external pretrained model is downloaded. For a private cloud deployment, set a random NEXAI_SERVE_TOKEN of at least 32 characters and keep the service on a private network. Do not expose an unauthenticated model endpoint to the public internet.

To enable guarded automatic training cycles, create data/approved/manifest.json:

    {
      "files": [
        {
          "path": "intro.txt",
          "approved": true,
          "license": "CC BY 4.0",
          "source": "Exact source or permission record"
        }
      ]
    }

Place the matching UTF-8 text file at data/approved/intro.txt. Replace the example license/source with accurate details; do not claim a license you do not have. Start one cycle:

    python self_training.py --tokenizer ./tokenizer.json --steps-per-cycle 50

Or keep the worker watching for new approved manifest revisions:

    python self_training.py --tokenizer ./tokenizer.json --watch --poll-seconds 300

The worker checks the approved manifest, rejects paths outside the dataset folder, limits file sizes, fingerprints source files, and skips a dataset revision it has already trained on. It resumes the previous checkpoint rather than reinitializing the model. Stop a watch process with Ctrl+C. The tokenizer is intentionally fixed during resumed training; if it changes, start a new checkpoint lineage.

## What “self-training” means here
The worker automates training on new data that a person has explicitly reviewed and approved. It does not autonomously browse or scrape the internet, read private chats, collect personal data, or decide that its own generated answers are correct training targets. A future feedback-learning system must add consent, privacy filtering, source/license review, held-out evaluation, and human approval before feedback can become training data. Running this script continuously requires a machine or hosted worker that remains available.

## Honest limitations
This is a research prototype, not a GPT/Astra-level assistant. Random weights know no language or facts before training. A small corpus only teaches patterns present in that corpus; a better tokenizer or automated loop does not create intelligence by itself. Useful conversational quality requires a much larger and diverse licensed corpus, substantially more model capacity, instruction/dialogue training, careful evaluation, and significant compute. CPU training is suitable only for small experiments. This code does not start a cloud worker or deploy a model automatically.

Checkpoints contain model weights, optimizer state, architecture config, step, tokenizer merge data, and a trained-from-scratch marker. Keep datasets and checkpoints private until data rights and evaluation are reviewed.
