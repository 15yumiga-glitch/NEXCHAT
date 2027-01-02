# NEX DIVE AI provider setup

NEX DIVE can use its local Ollama model by default, or an optional remote
OpenAI-compatible chat-completions endpoint. The provider adapter is
replaceable; it does not lock the project to one vendor.

## Local-first default

No API key is required. Start Ollama and select a model:

- `NEX_DIVE_AI_PROVIDER=ollama`
- `NEX_DIVE_CHAT_MODEL=llama3.2:3b`

## Optional higher-capability provider

Set these variables in the Windows user environment or in the launcher
environment before starting NEX DIVE:

- `NEX_DIVE_AI_PROVIDER=openai-compatible`
- `NEX_DIVE_API_BASE_URL=https://your-provider.example/v1/chat/completions`
- `NEX_DIVE_API_KEY=your-secret-key`
- `NEX_DIVE_CHAT_MODEL=the-model-id-enabled-for-your-account`

Use the exact endpoint and model ID documented by the provider you choose.
Never commit an API key, paste it into source code, or put it in a GitHub issue.
A remote provider may have usage fees, account eligibility requirements,
rate limits, and data-handling terms. Check those before enabling it.

The current adapter supports text chat and JSON-mode planning. It does not
magically add browser control, image input, or tool execution to a model;
those capabilities must be implemented in NEX DIVE's local tool layer.
Ollama remains the default and no remote request is made unless explicitly
configured.
