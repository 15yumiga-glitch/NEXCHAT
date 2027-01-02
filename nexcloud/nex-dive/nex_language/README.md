# NEX LANGUAGE — trainable language capability layer

NEX LANGUAGE is NEX AI's model-agnostic language training and evaluation package. The agent owns dialogue policy, memory, retrieval, tool routing, provenance, verification, and user-facing behavior. A base model is a replaceable language engine, not the entire NEX AI system.

## Implemented foundation

- JSONL conversation schema and dataset validation, including turn ordering and size limits.
- Exact duplicate checks and normalized prompt-overlap checks between training and held-out evaluation splits.
- Optional supervised fine-tuning with Transformers + TRL + PEFT LoRA.
- Optional held-out evaluation during training and a separate generation evaluation runner.
- TRL API parameter compatibility checks for supported tokenizer/sequence-length argument variants.
- PEFT LoRA to GGUF conversion wrapper for the llama.cpp runtime.
- A local llama.cpp startup option to load the converted adapter.
- A small Korean starter corpus for pipeline smoke tests only.
- Research notes documenting the sources used for architecture decisions.

## Important distinction

The starter corpus verifies that the pipeline works; it is not enough to make a capable assistant. Capability improvements require a much larger, diverse, rights-cleared corpus and repeated held-out evaluation. Browsing or storing webpages alone does not update model weights. The training command performs actual adapter training only when explicitly run on suitable hardware.

A LoRA adapter is tied to the exact base model it was trained against. Do not attach an adapter to a different base GGUF. Training success alone does not prove improved language quality; compare held-out results and check for regressions before activation.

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

Only system, user, and assistant roles are accepted. A system message may appear only first; dialogue turns must alternate user and assistant. Each record needs at least one user and assistant message. Keep private data, credentials, and material without training rights out of datasets.

## Validate

```powershell
python nex_language/validate_dataset.py --input nex_language/data/train.jsonl --eval nex_language/data/eval.jsonl
```

The validator checks malformed records, turn ordering, message/record size limits, exact duplicate training rows, and normalized prompt overlap between train and evaluation sets. Prompt overlap is rejected even when the reference answers differ.

## Train a LoRA adapter

Training-only smoke test:

```powershell
python nex_language/train_lora.py --model MODEL_ID_OR_LOCAL_PATH --dataset nex_language/data/starter_ko.jsonl --output-dir "$env:LOCALAPPDATA/NEXDIVE/models/nex-language-smoke"
```

With a separate held-out split:

```powershell
python nex_language/train_lora.py --model MODEL_ID_OR_LOCAL_PATH --dataset nex_language/data/train.jsonl --eval-dataset nex_language/data/eval.jsonl --output-dir "$env:LOCALAPPDATA/NEXDIVE/models/nex-language-v1"
```

The model is not hard-coded to Qwen. Select a model whose license permits your intended use and which fits available memory. Training is opt-in and runs on the user's machine; it does not silently download or train large models. The output directory must be empty or new.

## Evaluate

```powershell
python nex_language/evaluate_dataset.py --model MODEL_ID_OR_LOCAL_PATH --dataset nex_language/data/test.jsonl --output eval-results.jsonl
```

For meaningful evaluation, maintain separate train/dev/test files and never train on the test split. Add task-specific suites for Korean understanding, factuality, tool selection, browser tasks, coding, and desktop workflows. See `research/SOURCES.md`.

## Measure Korean language behavior

Run the same smoke suite against the base model, save the report, then repeat after enabling the trained adapter:

```powershell
python nex_language/benchmark_language.py --output "$env:LOCALAPPDATA/NEXDIVE/eval/base-ko.json"
# Restart the server with NEX_DIVE_LORA_ADAPTER set, then:
python nex_language/benchmark_language.py --output "$env:LOCALAPPDATA/NEXDIVE/eval/lora-ko.json"
```

The report includes an overall pass rate, per-category results, and every generated answer. This is a small keyword-based smoke test, not a comprehensive standardized benchmark; inspect answers manually and use larger held-out datasets before claiming improvement.

## Activate a trained adapter in NEX DIVE

1. Keep the exact local Hugging Face base-model directory used during training.
2. Use a local llama.cpp checkout that contains `convert_lora_to_gguf.py`.
3. Convert the PEFT adapter:

```powershell
python nex_language/export_lora_gguf.py --llama-cpp-dir C:\path\to\llama.cpp --base-model-dir C:\path\to\base-model --adapter-dir "$env:LOCALAPPDATA\NEXDIVE\models\nex-language-v1" --output "$env:LOCALAPPDATA\NEXDIVE\models\nex-language-v1.gguf"
```

4. Set the adapter path before starting the local model server:

```powershell
$env:NEX_DIVE_LORA_ADAPTER = "$env:LOCALAPPDATA\NEXDIVE\models\nex-language-v1.gguf"
.\start_local_ai_server.ps1
```

The server loads the adapter with llama.cpp's `--lora` option. Leave the variable unset to run the base model without the adapter. The base GGUF and adapter must match exactly. Conversion and inference compatibility depend on the model architecture supported by the installed llama.cpp version.
