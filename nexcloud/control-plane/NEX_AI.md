# NEX AI

NEX AI is the AI workspace embedded in the standalone NEXCLOUD control plane.

## Current implementation

- AI CHAT and AI CODER modes.
- Server-side OpenAI-compatible chat-completions adapter.
- Supabase access-token verification before a configured model is called.
- Bounded request size, message count, per-message length, output size, and request timeouts.
- Provider credentials are read only from server environment variables. They are never sent to browser code.
- Chat history currently stays in the browser tab memory and is not written to the database.
- AI ADMIN and AI SECURITY are UI placeholders only; they do not perform cloud or security actions.

## Required server environment

Set these values on the NEXCLOUD server only:

- `SUPABASE_URL`: Supabase project URL.
- `SUPABASE_ANON_KEY`: Supabase publishable/anon key used to validate the signed-in user.
- `NEXAI_API_URL`: HTTPS endpoint compatible with OpenAI's `/v1/chat/completions` request format.
- `NEXAI_API_KEY`: secret credential for that AI provider.
- `NEXAI_MODEL`: model identifier accepted by that provider.

Do not put `NEXAI_API_KEY` in HTML, browser JavaScript, a public repository, or a client-side environment variable. Configure it only in the hosting provider's encrypted server-side environment settings. Never paste secrets into chat or commit them to Git.

## Availability

The UI and API are implemented, but the model is not bundled or trained by this repository. Until all required server settings are present, `GET /v1/ai/status` reports `not-configured` and chat requests return `NEXAI_NOT_CONFIGURED`. When settings are present, status remains `configured-not-verified` until a real model response is successfully checked.

A compatible external model endpoint is required for inference in this first phase. Building and hosting an independent NEX AI foundation model is a separate, much larger compute and data project. No paid provider or compute service is enabled by this change.
