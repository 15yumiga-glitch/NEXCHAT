"""NEX DIVE local Windows agent with bounded learned routines."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json, platform, subprocess
from datetime import datetime, timezone
from learning import ALLOWED_APPS, LearningStore, interpret
from brain import think
from security import is_allowed_local_request
from practice import PracticeStore, run_self_practice

HOST, PORT, SERVICE, MAX_BODY = "127.0.0.1", 8765, "NEX DIVE AGENT", 8192
store = LearningStore()
practice_store = PracticeStore()


class Handler(BaseHTTPRequestHandler):
    server_version = "NEX-DIVE/1.0"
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
        if self.path == "/health":
            return self.send_json(200, {"ok": True, "service": SERVICE, "version": "1.1.0", "mode": "local-only", "checkedAt": datetime.now(timezone.utc).isoformat()})
        if self.path == "/v1/capabilities":
            return self.send_json(200, {"service": SERVICE, "capabilities": {"health":"available","allowlistedAppLaunch":"available-on-windows","persistentRoutineLearning":"available","curatedKoreanExamples":"available","visibleRoutineTeaching":"guided-ordered-step-editor","textIntentMatching":"available","multiAppPlanning":"available","negativeCommandHandling":"available","routineCorrection":"available","routineManagement":"list-inspect-delete-with-confirmation","voiceRecognition":"optional-local-streaming-ko-stt-with-immediate-stable-command-dispatch","voiceRoutineTeaching":"spoken-trigger-with-user-confirmed-teaching-dialog","aiModelReasoning":"symbolic-baseline-available","screenCapture":"manual-local-only","localVisionAnalysis":"optional-ollama-loopback-only","visualTargetLocalization":"local-model-with-manual-confirmation","mouseControl":"explicit-preview-click-confirmation","keyboardControl":"user-specified-keys-and-modifier-chords-on-selected-window-with-confirmation","sandboxSelfPractice":"local-synthetic-cases-no-desktop-actions","userTrainingDataset":"explicitly-taught-phrases-and-action-plans-stored-locally","remotePairing":"disabled"}, "allowedApps": sorted(ALLOWED_APPS), "learnedTasks": len(store.list_tasks()), "security":{"bindAddress":HOST,"remoteAccess":False,"loopbackAndOriginChecks":True,"arbitraryCommandExecution":False}})
        if self.path == "/v1/tasks": return self.send_json(200, {"tasks": store.list_tasks()})
        if self.path == "/v1/practice/status": return self.send_json(200, practice_store.status())
        if self.path == "/v1/practice/examples": return self.send_json(200, {"examples": practice_store.list_examples()})
        return self.send_json(404, {"error":"NOT_FOUND"})
    def do_POST(self):
        if not self.is_local_request(): return self.send_json(403, {"error":"LOCAL_ONLY"})
        payload, error = self.read_payload()
        if error: return self.send_json(400, {"error":error})
        if self.path == "/v1/practice/run":
            report = run_self_practice(store, practice_store)
            return self.send_json(200, {"ok":True,"report":report})
        if self.path == "/v1/think":
            result = think(payload.get("text", ""), store)
            return self.send_json(200 if result.get("ok") else 422, result)
        if self.path == "/v1/learn":
            try:
                task = store.teach(payload.get("trigger", ""), payload.get("steps"))
                # Only explicit user-taught examples are added; microphone transcripts
                # and screenshots are never collected into the dataset.
                practice_store.record_user_example(task["trigger"], task["steps"], source="user_taught")
            except (ValueError, TypeError, AttributeError) as exc:
                return self.send_json(400, {"error":str(exc) or "INVALID_TASK"})
            return self.send_json(201, {"ok":True,"task":task,"trainingExamples":practice_store.status()["examples"]})
        if self.path == "/v1/forget":
            try: removed = store.forget(payload.get("trigger", ""))
            except (ValueError, TypeError, AttributeError) as exc: return self.send_json(400, {"error":str(exc) or "INVALID_TRIGGER"})
            return self.send_json(200, {"ok":True,"removed":removed})
        if self.path == "/v1/interpret":
            result = interpret(payload.get("text", ""), store)
            return self.send_json(200 if result.get("ok") else 422, result)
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
    # One bounded practice round runs at startup in a pure in-memory sandbox.
    # It never launches apps or sends keyboard/mouse events.
    report = run_self_practice(store, practice_store)
    print(f"[NEX DIVE] Self-practice: {report['passed']}/{report['total']} passed; "
          f"{report['dataset_examples']} user training examples.")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"{SERVICE} v1.1 listening at http://{HOST}:{PORT} (loopback only)")
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nStopping NEX DIVE...")
    finally: server.server_close()

if __name__ == "__main__": main()
