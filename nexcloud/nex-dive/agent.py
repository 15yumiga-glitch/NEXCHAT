"""NEX DIVE local Windows agent with bounded learned routines."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json, os, platform, subprocess, webbrowser
from urllib.parse import quote_plus
from datetime import datetime, timezone
from learning import ALLOWED_APPS, LearningStore, interpret, normalize_key
from brain import think
from security import is_allowed_local_request
from practice import PracticeStore, run_self_practice, simulate_plan
from chat import chat_reply
from observation_memory import recent_observations
from planner import plan_user_request
from autonomous_task import run_autonomous_task
from model_router import provider_config
from coding_agent import propose_code
from code_workspace import apply_code_proposal
from code_test_runner import run_workspace_tests
from code_file_editor import edit_workspace_files
from reasoning_memory import add_lesson, list_lessons, clear_lessons
from expert_council import analyze_task
from deep_research import research
from web_search import fetch_search_results, summarize_search_results
from diagnostics import collect_diagnostics
from model_smoke_test import run_model_smoke_test
from page_reader import read_webpage, read_site_pages
from document_reader import read_pdf_file, read_pdf_url, analyze_pdf
from media_reader import analyze_image_file, analyze_video_file
from browser_session import open_login_browser, profile_path

HOST, PORT, SERVICE, MAX_BODY = "127.0.0.1", 8765, "NEX DIVE AGENT", 64 * 1024
store = LearningStore()
practice_store = PracticeStore()


class Handler(BaseHTTPRequestHandler):
    server_version = "NEX-DIVE/1.2"
    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data))); self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff"); self.end_headers(); self.wfile.write(data)
    def read_payload(self):
        try: length = int(self.headers.get("Content-Length", "0"))
        except ValueError: return None, "INVALID_LENGTH"
        if length < 1 or length > MAX_BODY: return None, "INVALID_BODY_SIZE"
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json": return None, "JSON_REQUIRED"
        try: payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError): return None, "INVALID_JSON"
        return (payload, None) if isinstance(payload, dict) else (None, "JSON_OBJECT_REQUIRED")
    def is_local_request(self):
        return is_allowed_local_request(
            self.client_address[0], self.headers.get("Host"),
            self.headers.get("Origin"), self.headers.get("Referer"),
        )
    def do_GET(self):
        if not self.is_local_request(): return self.send_json(403, {"error":"LOCAL_ONLY"})
        if self.path == "/v1/diagnostics":
            return self.send_json(200, collect_diagnostics())
        if self.path == "/health":
            return self.send_json(200, {"ok": True, "service": SERVICE, "version": "1.6.0", "mode": "local-only", "checkedAt": datetime.now(timezone.utc).isoformat()})
        if self.path == "/v1/capabilities":
            return self.send_json(200, {"service": SERVICE, "capabilities": {"health":"available","localModelSmokeTest":"available-default-and-selected-expert-roles","allowlistedAppLaunch":"available-on-windows","persistentRoutineLearning":"available","curatedKoreanExamples":"available","visibleRoutineTeaching":"guided-ordered-step-editor","textIntentMatching":"available","multiAppPlanning":"available","negativeCommandHandling":"available","routineCorrection":"available","routineManagement":"list-inspect-delete-with-confirmation","voiceRecognition":"local-streaming-ko-stt-auto-start-with-user-mute-and-live-transcript-overlay","voiceReplyInterruption":"new-user-utterance-stops-current-speech","compactAlwaysOnTopOverlay":"live-transcript-or-ai-reply-without-chat-history-in-overlay","voiceRoutineTeaching":"spoken-trigger-with-user-confirmed-teaching-dialog","aiModelReasoning":"NEX-DIVE-local-open-weight-model-with-independent-agent-planner","screenCapture":"manual-local-only","continuousScreenObservation":"explicit-opt-in-local-vision-description-with-repeated-2.5-second-polling-no-actions","localVisionAnalysis":"local-llama-cpp-multimodal-server-loopback-only","visualTargetLocalization":"fresh-local-screen-capture-and-local-model-with-manual-confirmation","spokenMatchmakingUiIntent":"visual-target-search-for-user-requested-matchmaking-with-confirmed-click","mouseControl":"explicit-preview-click-confirmation","keyboardControl":"user-specified-single-keys-ordered-sequences-and-modifier-chords-on-selected-window-with-confirmation","sandboxSelfPractice":"bounded-labelled-phrasing-cases-with-in-memory-desktop-simulation-and-exact-phrase-learning","sandboxPlanRehearsal":"every proposed plan is rehearsed in an in-memory simulator before live execution","persistentObservationMemory":"bounded-local-text-only-no-screenshots","reasoningFeedbackMemory":"explicit-user-feedback-retrieval-memory-local-only","multiPerspectiveAnalysis":"local-parallel-planner-researcher-critic-and-synthesis","iterativeWebResearch":"local-query-planning-multi-search-source-grounded-synthesis-with-provenance-flags", "sourceProvenanceChecks":"https-and-page-read-state-duplicate-host-and-evidence-length-checks-not-factual-truth-guarantees", "confirmedWorkspaceTestRunner":"explicit-confirmation-unittest-runner-with-45-second-timeout-not-an-os-sandbox","hashGuardedTextFileEditing":"explicit-confirmation-workspace-text-edits-with-expected-sha256-and-atomic-per-file-replace","multiStepPlanning":"up-to-12-validated-allowlisted-actions-with-one-repair-attempt","publicWebpageReader":"javascript-rendered-same-origin-multi-page-reading-with-bounded-scrolling-and-private-network-blocking","pdfTextExtraction":"pypdf-file-and-url-reading-with-optional-local-tesseract-korean-english-ocr","localImageAnalysis":"available-through-local-multimodal-model","localVideoAnalysis":"optional-opencv-bounded-frame-sampling-through-local-multimodal-model","dedicatedBrowserLogin":"explicit-user-sign-in-to-dedicated-local-profile-opt-in","adaptivePromptContext":"relevant-feedback-injected-into-chat-and-planner","userTrainingDataset":"user-taught-and-sandbox-verified-phrase-plans-stored-locally","agentApiVersion":"1.6.0","localConversation":"NEX-DIVE-local-model-no-cloud-api","spokenReplies":"optional-offline-windows-sapi","explicitWebSearch":"opens-browser-fetches-rss-and-local-summary","remotePairing":"disabled"}, "allowedApps": sorted(ALLOWED_APPS), "learnedTasks": len(store.list_tasks()), "trainingExamples": practice_store.status()["examples"], "security":{"bindAddress":HOST,"remoteAccess":False,"loopbackAndOriginChecks":True,"arbitraryCommandExecution":False}})
        if self.path == "/v1/tasks": return self.send_json(200, {"tasks": store.list_tasks()})
        if self.path == "/v1/memory/lessons": return self.send_json(200, {"lessons": list_lessons(), "count": len(list_lessons()), "storage": "local-only"})
        if self.path == "/v1/practice/status": return self.send_json(200, practice_store.status())
        if self.path == "/v1/practice/examples": return self.send_json(200, {"examples": practice_store.list_examples()})
        return self.send_json(404, {"error":"NOT_FOUND"})
    def do_POST(self):
        if not self.is_local_request(): return self.send_json(403, {"error":"LOCAL_ONLY"})
        payload, error = self.read_payload()
        if error: return self.send_json(400, {"error":error})
        if self.path == "/v1/model/smoke-test":
            try:
                result = run_model_smoke_test(payload.get("roles"))
            except (ValueError, TypeError) as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
            return self.send_json(200 if result["ok"] else 503, result)
        if self.path == "/v1/browser-session/setup":
            try:
                os.environ["NEX_DIVE_BROWSER_PROFILE"] = str(profile_path())
                os.environ["NEX_DIVE_ENABLE_BROWSER_SESSION"] = "1"
                result = open_login_browser()
            except (RuntimeError, ValueError, OSError) as exc:
                return self.send_json(503, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/analyze-image":
            try:
                result = analyze_image_file(payload.get("path", ""))
            except (RuntimeError, ValueError, OSError) as exc:
                return self.send_json(503 if isinstance(exc, RuntimeError) else 400, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/analyze-video":
            try:
                result = analyze_video_file(payload.get("path", ""))
            except (RuntimeError, ValueError, OSError) as exc:
                return self.send_json(503 if isinstance(exc, RuntimeError) else 400, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/read-document":
            try:
                source = payload.get("source", "")
                if not isinstance(source, str) or not source.strip():
                    raise ValueError("PDF 파일 경로나 URL이 필요해.")
                result = analyze_pdf(source) if payload.get("analyze") else (read_pdf_url(source) if source.lower().startswith(("http://", "https://")) else read_pdf_file(source))
            except (RuntimeError, ValueError, OSError) as exc:
                return self.send_json(502 if isinstance(exc, RuntimeError) else 400, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/read-site":
            try:
                result = read_site_pages(payload.get("url", ""), max_pages=payload.get("max_pages", 6))
            except (RuntimeError, ValueError) as exc:
                return self.send_json(502 if isinstance(exc, RuntimeError) else 400, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/read-webpage":
            try:
                result = read_webpage(payload.get("url", ""))
            except (RuntimeError, ValueError) as exc:
                return self.send_json(502 if isinstance(exc, RuntimeError) else 400, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/research":
            try:
                result = research(payload.get("task", ""))
            except (RuntimeError, ValueError) as exc:
                return self.send_json(503 if isinstance(exc, RuntimeError) else 400, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/auto-task":
            try:
                result = run_autonomous_task(payload.get("task", ""))
            except (RuntimeError, ValueError) as exc:
                return self.send_json(503 if isinstance(exc, RuntimeError) else 400, {"ok": False, "error": str(exc)})
            return self.send_json(200 if result.get("ok") else 422, result)
        if self.path == "/v1/analyze":
            try:
                result = analyze_task(payload.get("task", ""), payload.get("evidence", ""))
            except (RuntimeError, ValueError) as exc:
                return self.send_json(503 if isinstance(exc, RuntimeError) else 400, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/reflect":
            try:
                item = add_lesson(payload.get("task", ""), payload.get("lesson", ""), payload.get("outcome", "correction"))
            except (ValueError, TypeError) as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
            return self.send_json(201, {"ok": True, "lesson": item, "count": len(list_lessons()), "storage": "local-only"})
        if self.path == "/v1/memory/clear":
            removed = clear_lessons()
            return self.send_json(200, {"ok": True, "removed": removed})
        if self.path == "/v1/practice/run":
            report = run_self_practice(store, practice_store)
            return self.send_json(200, {"ok":True,"report":report})
        if self.path == "/v1/think":
            text = payload.get("text", "")
            result = think(text, store, practice_store)
            if not result.get("ok") and result.get("intent") == "unknown":
                try:
                    result = run_autonomous_task(text)
                except (RuntimeError, ValueError):
                    # Keep the deterministic baseline response when the local model or search service is unavailable.
                    pass
            if result.get("ok") and result.get("plan"):
                try:
                    simulate_plan(result["plan"])
                except (ValueError, TypeError) as exc:
                    return self.send_json(422, {"ok": False, "error": str(exc), "intent": "invalid_plan", "plan": []})
            return self.send_json(200 if result.get("ok") else 422, result)
        if self.path == "/v1/code/plan":
            try:
                result = propose_code(payload.get("task", ""))
            except (ValueError, TypeError) as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
            except RuntimeError as exc:
                return self.send_json(503, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/code/apply":
            try:
                result = apply_code_proposal(
                    payload.get("files"),
                    confirmed=payload.get("confirmed") is True,
                )
            except PermissionError as exc:
                return self.send_json(403, {"ok": False, "error": str(exc)})
            except (ValueError, TypeError, OSError) as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
            return self.send_json(201, result)
        if self.path == "/v1/code/test":
            try:
                result = run_workspace_tests(
                    payload.get("tests"),
                    confirmed=payload.get("confirmed") is True,
                    timeout=payload.get("timeout", 45),
                )
            except PermissionError as exc:
                return self.send_json(403, {"ok": False, "error": str(exc)})
            except (ValueError, TypeError, OSError) as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
            return self.send_json(200 if result.get("ok") else 422, result)
        if self.path == "/v1/files/edit":
            try:
                result = edit_workspace_files(
                    payload.get("files"),
                    confirmed=payload.get("confirmed") is True,
                )
            except PermissionError as exc:
                return self.send_json(403, {"ok": False, "error": str(exc)})
            except RuntimeError as exc:
                return self.send_json(409, {"ok": False, "error": str(exc)})
            except (ValueError, TypeError, OSError) as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
            return self.send_json(200, result)
        if self.path == "/v1/chat":
            try:
                answer = chat_reply(
                    payload.get("messages", []),
                    observations=recent_observations(5),
                )
            except (RuntimeError, ValueError) as exc:
                return self.send_json(503, {"ok": False, "error": str(exc)})
            return self.send_json(200, {"ok": True, "reply": answer, "provider": provider_config()["provider"]})
        if self.path == "/v1/learn":
            try:
                trigger = payload.get("trigger", "")
                is_correction = any(
                    normalize_key(item.get("trigger", "")) == normalize_key(trigger)
                    for item in store.list_tasks()
                )
                task = store.teach(trigger, payload.get("steps"))
                # Explicitly taught/corrected routines are saved, but raw audio
                # transcripts and screenshots are never collected.
                source = "user_corrected" if is_correction else "user_taught"
                practice_store.record_user_example(task["trigger"], task["steps"], source=source)
            except (ValueError, TypeError, AttributeError) as exc:
                return self.send_json(400, {"error":str(exc) or "INVALID_TASK"})
            return self.send_json(201, {
                "ok": True,
                "task": task,
                "trainingExamples": practice_store.status()["examples"],
                "trainingSource": source,
            })
        if self.path == "/v1/forget":
            try:
                trigger = payload.get("trigger", "")
                removed = store.forget(trigger)
                training_removed = practice_store.forget_example(trigger)
            except (ValueError, TypeError, AttributeError) as exc:
                return self.send_json(400, {"error":str(exc) or "INVALID_TRIGGER"})
            return self.send_json(200, {
                "ok": True,
                "removed": removed,
                "trainingExampleRemoved": training_removed,
            })
        if self.path == "/v1/interpret":
            result = interpret(payload.get("text", ""), store)
            return self.send_json(200 if result.get("ok") else 422, result)
        if self.path == "/v1/actions/search-web":
            query = payload.get("query", "")
            if not isinstance(query, str):
                return self.send_json(400, {"error":"SEARCH_QUERY_REQUIRED"})
            query = " ".join(query.split()).strip()
            if len(query) < 2 or len(query) > 240 or any(ord(char) < 32 for char in query):
                return self.send_json(400, {"error":"INVALID_SEARCH_QUERY"})
            url = "https://www.bing.com/search?q=" + quote_plus(query)
            try:
                opened = webbrowser.open_new_tab(url)
            except (OSError, webbrowser.Error):
                opened = False
            if not opened:
                return self.send_json(500, {"ok":False,"error":"BROWSER_OPEN_FAILED"})
            try:
                results = fetch_search_results(query)
            except RuntimeError as exc:
                return self.send_json(502, {"ok":False,"action":"search-web","query":query,"opened":True,"error":str(exc),"results":[]})
            try:
                summary = summarize_search_results(query, results)
                summary_provider = "nex-dive-local"
            except (RuntimeError, ValueError) as exc:
                summary = "로컬 요약 모델을 사용할 수 없어 검색 발췌만 보여 줄게. " + str(exc)
                summary_provider = "snippets-only"
            return self.send_json(200, {"ok":True,"action":"search-web","query":query,"provider":"Bing RSS","opened":True,"results":results,"summary":summary,"summaryProvider":summary_provider})
        if self.path == "/v1/actions/open-app":
            if platform.system() != "Windows": return self.send_json(501, {"error":"WINDOWS_ONLY"})
            app = payload.get("app")
            if app not in ALLOWED_APPS: return self.send_json(400, {"error":"APP_NOT_ALLOWED","allowedApps":sorted(ALLOWED_APPS)})
            try:
                process = subprocess.Popen(ALLOWED_APPS[app], shell=False, close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError: return self.send_json(500, {"error":"LAUNCH_FAILED","app":app})
            return self.send_json(200, {"ok":True,"action":"open-app","app":app,"pid":process.pid})
        return self.send_json(404, {"error":"NOT_FOUND"})
    def log_message(self, fmt, *args): print("[NEX DIVE] " + (fmt % args))

def main():
    if platform.system() != "Windows": print("Desktop actions require Windows 11.")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"{SERVICE} v1.6.0 listening at http://{HOST}:{PORT} (loopback only)")
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nStopping NEX DIVE...")
    finally: server.server_close()

if __name__ == "__main__": main()
