# NEX AI research source register

Research reviewed on 2027-01-03. This register records primary documentation, project repositories, and research references used to shape NEX LANGUAGE. A source being listed does not mean its content is automatically suitable for training; licenses, terms, privacy, and provenance must be checked before ingestion.

## Language-model training and adapters

1. Hugging Face TRL — SFT Trainer: https://huggingface.co/docs/trl/main/sft_trainer  
   Supervised fine-tuning, dataset formatting, tokenization, and loss.
2. Hugging Face TRL — PEFT integration: https://huggingface.co/docs/trl/peft_integration  
   LoRA/QLoRA integration and parameter-efficient adaptation.
3. LLaMA-Factory: https://github.com/hiyouga/LLaMA-Factory  
   Broad training-method coverage: pretraining, SFT, preference optimization, and model support.
4. Meta PyTorch torchtune: https://github.com/meta-pytorch/torchtune  
   Training recipes and LoRA workflows. Its repository notes that active development wound down in 2025, so it is a reference rather than a default dependency.
5. Unsloth documentation: https://docs.unsloth.ai/  
   Efficient fine-tuning workflows; hardware and model compatibility must be checked per release.
6. Axolotl documentation: https://docs.axolotl.ai/  
   Configuration-driven fine-tuning workflows and reproducible training recipes.

## Evaluation and agent behavior

7. EleutherAI LM Evaluation Harness: https://github.com/EleutherAI/lm-evaluation-harness  
   Reproducible model evaluation across many academic tasks and model backends.
8. BrowserGym: https://github.com/ServiceNow/BrowserGym  
   Browser-agent benchmark environments including WebArena, VisualWebArena, AssistantBench, and others.
9. AgentLab: https://github.com/ServiceNow/AgentLab  
   Experiment and evaluation framework for browser agents.
10. Stanford AI Measurement Science: https://aims.stanford.edu/textbook/AI-Measurement-Science.pdf  
    Benchmark taxonomy spanning web, OS, mobile, tool-use, and research tasks.
11. Agent evaluation benchmark guide: https://www.philschmid.de/benchmark-compedium  
    Survey of practical agent benchmarks; use as a map to primary benchmark papers, not as a replacement for them.
12. Review of agentic AI evaluation: https://link.springer.com/article/10.1007/s10462-026-11571-0  
    Review of benchmark families and evaluation methods.
13. Catastrophic forgetting in spoken language model adaptation: https://arxiv.org/abs/2505.17496  
    Reports experience replay as an effective mitigation in the studied setting.
14. GeRe continual-learning paper: https://arxiv.org/abs/2508.04676  
    Studies general-sample replay to reduce forgetting during sequential LLM adaptation.
15. Modular continual learning paper: https://arxiv.org/abs/2404.00790  
    Studies modular and compositional adaptation as an alternative continual-learning approach.

## Korean language evaluation

16. KLUE benchmark: https://github.com/KLUE-benchmark/KLUE  
    Korean topic classification, semantic similarity, NLI, NER, relation extraction, parsing, reading comprehension, and dialogue-state tasks. Review its CC BY-SA 4.0 terms before redistributing derived material.

## Web discovery and document extraction

17. Trafilatura crawling guide: https://trafilatura.readthedocs.io/en/latest/crawls.html  
    Focused crawling, frontier management, duplicate handling, and crawl politeness.
18. Trafilatura corpus tutorial: https://trafilatura.readthedocs.io/en/latest/tutorial-corpus.html  
    Sitemap, feed, and crawl-based corpus discovery.
19. Trafilatura CLI guide: https://trafilatura.readthedocs.io/en/stable/usage-cli.html  
    Sitemap/feed/crawl exploration and URL filtering.
20. Scrapy extraction docs: https://doc.scrapy.org/en/master/topics/extraction.html  
    Clean-content extraction for search, summarization, and RAG pipelines.
21. Firecrawl crawl docs: https://docs.firecrawl.dev/features/crawl  
    Sitemap and recursive link discovery, JavaScript rendering, path filters, and crawl limits.
22. Firecrawl crawl overview: https://www.firecrawl.dev/crawl  
    Domain crawling and crawl configuration concepts.

## Runtime and hardware

23. llama.cpp OpenVINO backend: https://github.com/ggml-org/llama.cpp/blob/master/docs/backend/OPENVINO.md  
    Intel CPU/GPU/NPU backend support and device selection.
24. llama.cpp build guide: https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md  
    Backend build choices, including OpenVINO and Vulkan.
25. vLLM GPU installation guide: https://docs.vllm.ai/en/stable/getting_started/installation/gpu/  
    Backend support matrix, including Intel XPU.

## Engineering conclusions for NEX AI

- Separate the agent system from the base language model. NEX AI owns orchestration, memory, retrieval, provenance, validation, and tool execution; inference backends remain replaceable.
- Treat SFT/LoRA as an explicit training operation, not as a side effect of browsing or saving chat history.
- Keep train, validation, and test splits separate; detect duplicates and leakage before training.
- Evaluate language understanding and agent task completion separately. Include Korean NLU, factual grounding, tool selection, browser interaction, code changes, and desktop workflows.
- For continuous improvement, preserve a replay set and rerun old evaluations after every training round to detect regressions and catastrophic forgetting.
- Web research should discover pages from search results, sitemaps, feeds, and permitted internal links; extract original content, deduplicate by URL and content, retain citations, and respect site policies and rate limits.
- Do not train on private user data or third-party material without rights and appropriate consent. Web accessibility is not a training license.
- Hardware choices must be verified on the actual device. Intel OpenVINO support is relevant to this user's Intel system; CUDA-only assumptions are not.
