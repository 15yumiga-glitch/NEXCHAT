# NEX LANGUAGE — trainable language capability layer

NEX LANGUAGE is NEX AI's model-agnostic language training and evaluation package. The agent owns dialogue policy, memory, retrieval, tool routing, provenance, verification, and user-facing behavior. A base model is a replaceable language engine, not the entire NEX AI system.

## Implemented foundation

- JSONL conversation schema and dataset validation.
- Duplicate detection across records and train/evaluation split.
- Optional supervised fine-tuning with Transformers + TRL + PEFT LoRA.
- Evaluation runner that records model outputs for a held-out set.
- A small Korean starter corpus for pipeline smoke tests only.
- Research notes documenting the sources used for architecture decisions.

## Important distinction

The starter corpus verifies that the pipeline works; it is not enough to make a capable assistant. Capability improvements require a much larger, diverse, rights-cleared corpus and repeated held-out evaluation. Browsing or storing webpages alone does not update model weights. The training command performs actual adapter training when run on suitable hardware.

## Install

Use Python 3.11 or 3.12 in a dedicated environment:

```powershell
python -m pip install -r nex_language/requirements-training.txt
```

Install a PyTorch build appropriate for your hardware separately. The current Galaxy Book Intel GPU must not be assumed to support CUDA or bitsandbytes. Start with a small compatible base model and CPU mode if necessary.

## Data format

One JSON object per line:

```json
{"messages":[{"role":"user","content":"안녕"},{"role":"assistant","content":"안녕하세요. 무엇을 도와드릴까요?"}]}
```

Only system, user, and assistant roles are accepted. Each record needs at least one user and assistant message. Keep private data, credentials, and material without training rights out of datasets.

## Validate

```powershell
python nex_language/validate_dataset.py --input nex_language/data/starter_ko.jsonl
```

## Train a LoRA adapter

```powershell
python nex_language/train_lora.py --model MODEL_ID_OR_LOCAL_PATH --dataset nex_language/data/starter_ko.jsonl --output-dir "$env:LOCALAPPDATA/NEXDIVE/models/nex-language-v1"
```

The model is not hard-coded to Qwen. Select a model whose license permits your intended use and which fits available memory. Training is opt-in and runs on the user's machine; it does not silently download or train large models.

## Evaluate

```powershell
python nex_language/evaluate_dataset.py --model MODEL_ID_OR_LOCAL_PATH --dataset nex_language/data/starter_ko.jsonl --output eval-results.jsonl
```

For meaningful evaluation, maintain separate train/dev/test files and never train on the test split. Add task-specific suites for Korean understanding, factuality, tool selection, browser tasks, coding, and desktop workflows. See `research/SOURCES.md`.
