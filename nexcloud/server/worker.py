"""NEX SERVER: bounded Supabase-queue worker. Never executes user-supplied shell commands."""
import json
import os
import signal
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

BASE = os.environ.get("SUPABASE_URL", "").rstrip("/")
KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
WORKER_ID = os.environ.get("NEXCLOUD_WORKER_ID", "worker-" + uuid.uuid4().hex[:12])
POLL_SECONDS = max(2, min(60, int(os.environ.get("NEXCLOUD_POLL_SECONDS", "5"))))
STOP = False

def request_rpc(name, payload):
    if not BASE.startswith("https://") or not KEY:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required")
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE + "/rest/v1/rpc/" + name, data=data, method="POST",
        headers={"apikey": KEY, "Authorization": "Bearer " + KEY,
                 "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise RuntimeError("Queue response exceeded 1 MiB")
            return json.loads(raw.decode("utf-8")) if raw else None
    except urllib.error.HTTPError as error:
        detail = error.read(2048).decode("utf-8", "replace")
        raise RuntimeError("Queue API returned HTTP " + str(error.code) + ": " + detail) from error

def run_job(job):
    kind = job.get("kind")
    payload = job.get("payload") or {}
    if kind == "health_check":
        return {"ok": True, "worker": WORKER_ID,
                "checked_at": datetime.now(timezone.utc).isoformat()}
    if kind == "ai_training_cycle":
        steps = payload.get("steps_per_cycle", 25)
        if isinstance(steps, bool) or not isinstance(steps, int) or not 1 <= steps <= 100:
            raise ValueError("steps_per_cycle must be an integer from 1 to 100")
        root = Path(__file__).resolve().parents[1] / "ai-core"
        script = root / "self_training.py"
        if not script.is_file():
            raise RuntimeError("NEX AI training script is missing")
        import subprocess
        command = [sys.executable, str(script), "--data-dir", str(root / "data" / "approved"),
                   "--tokenizer", str(root / "tokenizer.json"),
                   "--checkpoint", str(root / "checkpoints" / "nex-ai-0.2.pt"),
                   "--work-dir", str(root / "training-work"),
                   "--steps-per-cycle", str(steps), "--eval-interval", str(max(1, min(25, steps))),
                   "--device", "auto"]
        completed = subprocess.run(command, cwd=str(root), capture_output=True,
                                   text=True, timeout=1800, check=False)
        output = (completed.stdout + "\n" + completed.stderr)[-12000:]
        if completed.returncode:
            raise RuntimeError("Training cycle failed: " + output[-3000:])
        return {"ok": True, "kind": kind, "steps": steps, "output_tail": output[-3000:]}
    raise ValueError("Unsupported job kind: " + str(kind))

def handle_once():
    job = request_rpc("nexcloud_claim_job", {"p_worker_id": WORKER_ID})
    if not job:
        return False
    job_id = job.get("id")
    if not job_id:
        raise RuntimeError("Claimed job has no id")
    try:
        result = run_job(job)
        request_rpc("nexcloud_complete_job", {
            "p_job_id": job_id, "p_worker_id": WORKER_ID, "p_result": result})
        print("Completed job", job_id, flush=True)
    except Exception as error:
        message = (str(error) or error.__class__.__name__)[:3000]
        request_rpc("nexcloud_fail_job", {
            "p_job_id": job_id, "p_worker_id": WORKER_ID, "p_error": message})
        print("Job failed", job_id, message, file=sys.stderr, flush=True)
    return True

def stop_handler(_signum, _frame):
    global STOP
    STOP = True

def main():
    signal.signal(signal.SIGTERM, stop_handler)
    signal.signal(signal.SIGINT, stop_handler)
    print("NEX SERVER worker online:", WORKER_ID, flush=True)
    while not STOP:
        try:
            worked = handle_once()
            if not worked:
                time.sleep(POLL_SECONDS)
        except Exception as error:
            print("Worker loop error:", str(error)[:1000], file=sys.stderr, flush=True)
            time.sleep(min(30, POLL_SECONDS * 2))
    print("NEX SERVER worker stopped cleanly", flush=True)

if __name__ == "__main__":
    main()
