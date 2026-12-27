# NEX DIVE — local-first learning desktop agent

NEX DIVE is an experimental Windows desktop companion. This foundation release
runs locally, stores user-taught routines on the PC, and executes only a short
allowlist of desktop app launches.

## Current MVP
- agent.py: loopback-only local HTTP agent at 127.0.0.1:8765.
- learning.py: persistent routine memory and deterministic intent matching.
- desktop.py: small always-on-top companion window with text interaction.
- tests/test_learning.py: tests for learning, reuse, and action allowlisting.

Learning currently stores user-defined routines as structured steps. It is not
neural-network fine-tuning and does not silently observe the screen. Speech
recognition, continuous voice conversation, screen demonstration capture,
general-purpose AI planning, and visual UI control are not implemented yet.

## Run on Windows 11
In PowerShell, start the agent with: py agent.py
In a second PowerShell window, start the window with: py desktop.py
Type a supported command such as "계산기 열어".

## Teach a routine
POST JSON to http://127.0.0.1:8765/v1/learn:
{"trigger":"작업공간 준비해","steps":[{"app":"notepad"},{"app":"calculator"}]}
Then send "작업공간 준비해" to the interpret endpoint or desktop window.

## Safety boundaries
- The agent binds only to loopback; never expose it directly to the internet.
- Only calculator, Notepad, Paint, and Explorer can be launched.
- No shell strings, arbitrary scripts, file deletion, password entry, purchases,
  or unattended external messaging are supported.
- Routine steps are validated against the allowlist before storage and execution.
