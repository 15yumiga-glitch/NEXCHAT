"""NEX DIVE local Windows agent.

This first action-enabled build exposes a tiny, loopback-only allowlisted app
launcher. It deliberately does not accept shell commands, arbitrary paths,
scripts, or remote requests.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import platform
import subprocess
from datetime import datetime, timezone

HOST = "127.0.0.1"
PORT = 8765
SERVICE = "NEX DIVE AGENT"
MAX_BODY = 4096

# Fixed commands only: never concatenate user text into a shell command.
APP_COMMANDS = {
    "calculator": ["calc.exe"],
    "notepad": ["notepad.exe"],
    "paint": ["mspaint.exe"],
    "explorer": ["explorer.exe"],
}


class Handler(BaseHTTPRequestHandler):
    server_version = "NEX-DIVE/0.2"

    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self.send_json(200, {
                "ok": True, "service": SERVICE, "version": "0.2.0",
                "mode": "local-only",
                "checkedAt": datetime.now(timezone.utc).isoformat()
            })
        if self.path == "/v1/capabilities":
            return self.send_json(200, {
                "service": SERVICE,
                "capabilities": {
                    "health": "available",
                    "allowlistedAppLaunch": "available-on-windows",
                    "voiceRecognition": "not-implemented",
                    "aiReasoning": "not-connected",
                    "screenCapture": "not-implemented",
                    "mouseControl": "not-implemented",
                    "keyboardControl": "not-implemented",
                    "remotePairing": "disabled"
                },
                "allowedApps": sorted(APP_COMMANDS),
                "security": {
                    "bindAddress": HOST, "remoteAccess": False,
                    "arbitraryCommandExecution": False
                }
            })
        return self.send_json(404, {"error": "NOT_FOUND"})

    def do_POST(self):
        if self.path != "/v1/actions/open-app":
            return self.send_json(404, {"error": "NOT_FOUND"})
        if platform.system() != "Windows":
            return self.send_json(501, {"error": "WINDOWS_ONLY"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_json(400, {"error": "INVALID_LENGTH"})
        if length < 1 or length > MAX_BODY:
            return self.send_json(413, {"error": "INVALID_BODY_SIZE"})
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            return self.send_json(415, {"error": "JSON_REQUIRED"})
        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self.send_json(400, {"error": "INVALID_JSON"})
        app = payload.get("app") if isinstance(payload, dict) else None
        if not isinstance(app, str) or app not in APP_COMMANDS:
            return self.send_json(400, {
                "error": "APP_NOT_ALLOWED",
                "allowedApps": sorted(APP_COMMANDS)
            })
        try:
            process = subprocess.Popen(
                APP_COMMANDS[app],
                shell=False,
                close_fds=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            return self.send_json(500, {"error": "LAUNCH_FAILED", "app": app})
        return self.send_json(200, {
            "ok": True, "action": "open-app", "app": app,
            "pid": process.pid
        })

    def log_message(self, fmt, *args):
        print("[NEX DIVE] " + (fmt % args))


def main():
    if platform.system() != "Windows":
        print("NEX DIVE desktop actions currently require Windows 11.")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"{SERVICE} listening at http://{HOST}:{PORT}")
    print("Loopback only. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\\nStopping NEX DIVE...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
