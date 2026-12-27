# NEX DIVE — local-first desktop agent

NEX DIVE is an experimental, user-controlled desktop automation agent for Windows.
This first foundation release is intentionally local-only: it binds to 127.0.0.1,
has no remote-control endpoint, and does not execute shell commands or arbitrary code.

## Components

- `agent.py`: loopback-only local agent with health and capability-preview endpoints.
- `requirements.txt`: no third-party dependencies.
- Future phases: explicit pairing, authenticated dashboard relay, screen preview,
  and narrowly-scoped UI actions with per-action confirmation.

## Run on Windows 11

Install Python 3.11 or newer, then:

```powershell
cd nexcloud\nex-dive
py agent.py
```

Open `http://127.0.0.1:8765/health`.

## Safety boundaries

- The server binds only to loopback; do not change it to 0.0.0.0.
- No arbitrary command execution, file deletion, password entry, or unattended
  external messaging is implemented.
- Any future action endpoint must require an authenticated local session and
  visible user confirmation for consequential actions.
- Never expose this local agent directly to the public internet.
