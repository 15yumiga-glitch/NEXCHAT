"""NEX DIVE local-first Windows agent foundation.

Only binds to loopback and exposes health/capability preview. No computer
control or command execution is available in this foundation release.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from datetime import datetime, timezone

HOST = "127.0.0.1"
PORT = 8765
SERVICE = "NEX DIVE AGENT"


class Handler(BaseHTTPRequestHandler):
    server_version = "NEX-DIVE/0.1"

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
                "ok": True,
                "service": SERVICE,
                "version": "0.1.0",
                "mode": "local-only",
                "checkedAt": datetime.now(timezone.utc).isoformat()
            })
        if self.path == "/v1/capabilities":
            return self.send_json(200, {
                "service": SERVICE,
                "capabilities": {
                    "health": "available",
                    "screenCapture": "not-implemented",
                    "mouseControl": "not-implemented",
                    "keyboardControl": "not-implemented",
                    "applicationControl": "not-implemented",
                    "remotePairing": "disabled"
                },
                "security": {
                    "bindAddress": HOST,
                    "remoteAccess": False,
                    "arbitraryCommandExecution": False
                }
            })
        return self.send_json(404, {"error": "NOT_FOUND"})

    def do_POST(self):
        return self.send_json(405, {
            "error": "ACTIONS_NOT_AVAILABLE",
            "message": "This foundation release does not execute computer actions."
        })

    def log_message(self, fmt, *args):
        print("[NEX DIVE] " + (fmt % args))


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"{SERVICE} listening at http://{HOST}:{PORT}")
    print("Local-only foundation. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping NEX DIVE...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
