# NEX DIVE — local-first learning desktop agent

NEX DIVE is an experimental Windows desktop companion. This v1.4 foundation release
runs locally, stores user-taught routines on the PC, and executes allowlisted app
launches plus explicitly confirmed desktop input actions.

## Current MVP
- chat.py: optional local-only Korean conversational replies through Ollama (`llama3.2:3b` by default). NEX DIVE routes ordinary questions and greetings to this chat endpoint when they are not recognized as desktop actions; recent user/assistant turns are kept in memory for the current app session only. No cloud chat service is used.
- agent.py: loopback-only local HTTP agent at 127.0.0.1:8765. Explicit Korean web-search requests open a Google results tab in the default browser; the search phrase is URL-encoded and never passed to a shell.
- brain.py: NEX BRAIN Korean intent classification and safe action planning.
- learning.py: persistent routine memory, thread-safe writes, deterministic intent matching, and explicit routine removal.
- training/basic_ko.json: inspectable starter examples for Korean intents.
- desktop.py: a small always-on-top floating capsule shown by default, with one-click microphone and expand controls; the expanded workspace contains text interaction, a manually refreshed local screen preview, local-AI target finding with marked preview and confirmation-gated clicks, user-specified keyboard keys/chords sent only to a user-selected window after confirmation, optional live microphone control, a sandbox-practice button, background task handling, and a stop control. Agent status is checked against the local /health endpoint instead of showing a fixed connection label.
- screen_control.py: primary-screen capture, guarded mouse clicks, and selected-window keyboard input; screenshots stay in memory and are not saved.
- requirements.txt: Pillow for screen preview rendering.
- security.py: loopback client, Host, Origin, and Referer checks for the local HTTP agent.
- vision.py: optional screenshot description and target localization through a local Ollama vision model; screenshots are sent only to 127.0.0.1:11434 when analysis is explicitly requested.
- voice.py: optional Korean streaming speech recognition through local RealtimeSTT, dispatching stabilized complete commands immediately without a fixed post-speech delay.
- requirements-voice.txt: optional RealtimeSTT recommended local speech-recognition and CPU VAD dependencies for microphone input.
- practice.py: bounded self-practice against base examples, verified Korean phrase variations, and an in-memory desktop simulator. The desktop schedules another sandbox-only evaluation every 15 minutes while it is open and idle; it never explores or controls the live desktop autonomously. It never launches real apps or sends real keyboard/mouse input. Verified phrase variations are stored in the local dataset and can be reused only on an exact normalized phrase match.
- tests/: unit and local API integration tests, including local conversation payload validation covering intent planning, flexible keyboard input, learning, sandbox practice, screen controls, local request security, and local vision target validation.
- The desktop window includes a guided routine editor: add allowlisted app/key steps individually, reorder or remove them, and save the exact sequence. Unknown actions are rejected instead of guessed. Saved routines can be inspected, executed after a confirmation prompt, edited, and deleted. Saying “기억해” or correcting NEX BRAIN opens the teaching dialog automatically; correction pre-fills the last matched routine so its steps can be replaced.

NEX BRAIN classifies a starter set of Korean requests, avoids launching apps for clear negative or prohibited commands, handles “A 말고 B” alternatives and ordered multi-app commands, and reuses
user-taught routines. It returns a structured plan through POST /v1/think.
The starter examples are transparent rule-based examples, not neural-network
fine-tuning. Learning stores user-defined routines as structured steps, tolerates Korean spacing differences, and prefers the most specific matching trigger. The guided editor accepts user-specified single keys and modifier chords, such as A, F5, Space, Backspace, and Ctrl+Shift+S. A single voice or typed command can contain multiple ordered key presses and common key-entry verbs such as “눌러”, “입력해”, or “타이핑해”; negative phrases such as “입력하지 마” are suppressed. Every key press still requires confirmation and goes only to the selected visible target window. The self-practice engine runs a finite set of known commands and labelled Korean phrasing variants against an in-memory desktop simulator. When the rule parser does not understand a curated variant, its pre-labelled plan is first validated against the same safe app/key simulator; the phrase-to-plan example is then stored locally and reused by NEX BRAIN only on an exact normalized phrase match. User-taught routines take priority over synthetic examples. User-taught routines and examples are also stored locally; forgetting a routine removes its matching training example. This is deterministic example-based adaptation, not neural-network fine-tuning. Automatic observation/replay of arbitrary screen demonstrations, screen-coordinate action recording, autonomous exploration of the live desktop, and online neural fine-tuning are not implemented yet. Web search supports explicit phrases such as “구글에서 파이썬 초보 강좌 검색해 줘”; it opens a browser search tab but does not yet read or summarize result pages automatically. Recurring self-practice evaluates only the bounded in-memory simulator; it is not autonomous game play or live-app training. Optional in-app streaming Korean speech recognition is implemented through RealtimeSTT; it listens only while the user explicitly enables the microphone button. The “AI 클릭 위치 찾기” control or a spoken/typed request such as “설정 버튼 눌러” can locate a requested visible element using the local vision model, mark its estimated coordinates, and click only after the user confirms. Local visual description is available only when the optional Ollama vision model is installed. The “음성 입력” button starts an optional local RealtimeSTT microphone session. Stabilized partial transcripts are analyzed while the user is still speaking; a clear supported command is dispatched as soon as its action phrase is recognized, without waiting for a fixed 2.5-second pause or for the whole utterance to finish. Only complete imperative endings or an exact user-taught trigger are dispatched; incomplete fragments and clear negative commands are ignored. Saying “기억해” or “가르쳐” pauses the microphone and opens the routine-teaching dialog. Saying “멈춰”, “중지”, “취소”, or “그만” interrupts the active routine immediately and clears queued voice commands. Additional commands recognized in the same growing utterance are separated and queued in order, up to five pending commands. The microphone is opened only after the user presses the button and is closed when the button is toggled off, Stop is pressed, or the app closes. Audio transcription runs locally with the faster-whisper backend; no audio is sent to a cloud speech service, and NEX DIVE disables the speech engine's log-file output. The
first screen-control step is manual: the user clicks “화면 새로 보기” to capture the
primary display locally with Windows DPI awareness (captures expire after 120 seconds), then optionally clicks “로컬 AI 분석” or “AI 클릭 위치 찾기” (requires a local Ollama vision model) and explicitly enables control; every preview click, AI-suggested click, and each supported user-specified key or key chord requires a separate confirmation. Keyboard input is sent only to a visible window the user explicitly selected from the window list. The microphone is opened only after the user explicitly enables live voice input, and is stopped by the voice toggle, Stop button, or app close. Captures are not stored or sent to the agent server. If the user requests AI analysis, the screenshot is sent only to the local Ollama service on 127.0.0.1:11434; no cloud vision API is used. The stop control prevents remaining steps in a multi-app routine from starting; it cannot close apps that have already launched.

## Run on Windows 11
Install the screen-preview dependency with: `py -m pip install -r requirements.txt`. Double-click `start_nex_dive.bat` to start the agent and compact floating UI. The small capsule has a microphone toggle and an expand button; press ↗ to open the full workspace, or “작게 접기” to return to the capsule. The header and capsule show the real local-agent health status. If live voice is not installed, the launcher reports that voice is unavailable while allowing the basic UI to start. You can also install it separately by double-clicking `install_voice.bat`, or run `py -m pip install -r requirements-voice.txt`. Live voice requires Python 3.11 or 3.12; the first microphone start downloads local Whisper model files and can take a while.
Optional local conversation: install Ollama, run `ollama pull llama3.2:3b`, and keep Ollama running. Ordinary questions and greetings are sent only to Ollama at 127.0.0.1:11434; the recent conversation context is held in memory until NEX DIVE closes. Optional local visual analysis: run `ollama pull qwen2.5vl:3b` as well, then capture the screen and click “로컬 AI 분석”.
In PowerShell, start the agent with: py agent.py
Or double-click start_nex_dive.bat to start both components; it reuses an already-running local agent or starts one, then waits for its health check before opening the desktop window. Live voice recognition is optional and starts only after pressing “음성 입력”; if the optional package is missing, the UI reports the install command.
For manual startup, in a second PowerShell window run: py desktop.py
Type a supported command such as "계산기 열어" or "메모장 열고 계산기 켜 줘". The "중지" button prevents the remaining steps of a multi-app routine from starting.

## Teach a routine
POST JSON to http://127.0.0.1:8765/v1/learn:
{"trigger":"작업공간 준비해","steps":[{"app":"notepad"},{"app":"calculator"}]}
Then use the desktop window's "가르치기" button to open the guided editor. Add app/key steps one at a time, change their order with the move buttons, remove mistakes, and save the trigger plus ordered sequence. For keyboard steps, enter any supported key or chord such as A, F5, Space, Backspace, or Ctrl+Shift+S. Spoken commands such as "에이 눌러", "F5 눌러", or "컨트롤 쉬프트 에스 눌러" are interpreted as key requests. Keys go only to a visible window that you selected and every key/chord requires confirmation.
The "배운 작업" button lists saved routines and lets you inspect, run after confirmation, edit, or delete the selected routine. Then say the trigger in the window.

## NEX BRAIN
POST JSON to http://127.0.0.1:8765/v1/think with {"text":"메모장 켜 줘"}.
This returns an intent and a plan; it does not execute the plan. The current
desktop app still uses the bounded action endpoint for supported app launches.

GitHub Actions runs the unit tests automatically when this branch changes.

## Safety boundaries
- The agent binds only to loopback, checks local Host/Origin/Referer values, and must never be exposed directly to the internet.
- Only calculator, Notepad, Paint, and Explorer can be launched.
- No shell strings, arbitrary scripts, file deletion, password entry, purchases,
  or unattended external messaging are supported.
- App steps are validated against the app allowlist. Keyboard input accepts user-specified single keys and modifier chords, rejects system-critical chords such as Ctrl+Alt+Delete and Win+L, targets only a selected visible window, and requires per-action confirmation. Free-form text typing, passwords, shell commands, and arbitrary scripts are not supported.
- Self-practice is finite and sandbox-only. It does not explore or click the real desktop without the user's explicit actions.


## Explicit web search and recurring sandbox practice
Say or type “구글에서 파이썬 초보 강좌 검색해 줘” or “검색해 인공지능 기초”. NEX BRAIN extracts the topic and opens a Google results tab in the default browser. The query is encoded into a fixed Google search URL; it is not executed as a shell command. The desktop repeats bounded in-memory self-practice every 15 minutes while the app is open and idle. This scheduled practice never sends input to live apps or games.
