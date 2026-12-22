"""Conservative NEX AI self-training loop over explicitly approved local datasets.

This worker never scrapes the web, reads chats, or accepts user messages as training data.
A human must add sources to data/approved/manifest.json and mark each entry approved.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

def load_approved_corpus(root):
    root = root.resolve()
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("files")
    if not isinstance(entries, list) or not entries:
        raise ValueError("manifest.json must contain a non-empty 'files' array")
    pieces = []
    sources = []
    total = 0
    for item in entries:
        if not isinstance(item, dict) or item.get("approved") is not True:
            continue
        rel = item.get("path")
        license_name = item.get("license")
        source = item.get("source")
        if not all(isinstance(v, str) and v.strip() for v in (rel, license_name, source)):
            raise ValueError("Every approved file needs path, license, and source fields")
        candidate = (root / rel).resolve()
        if not candidate.is_relative_to(root) or candidate == root:
            raise ValueError("Dataset path escapes the approved dataset folder")
        if candidate.suffix.lower() != ".txt" or not candidate.is_file():
            raise ValueError(f"Approved dataset must be an existing .txt file: {rel}")
        size = candidate.stat().st_size
        if size > 10 * 1024 * 1024:
            raise ValueError(f"Dataset file exceeds 10 MiB: {rel}")
        text = candidate.read_text(encoding="utf-8")
        if not text.strip():
            continue
        total += size
        if total > 50 * 1024 * 1024:
            raise ValueError("Combined approved corpus exceeds 50 MiB")
        pieces.append(text)
        sources.append({"path": rel, "license": license_name, "source": source,
                        "sha256": hashlib.sha256(candidate.read_bytes()).hexdigest()})
    if not pieces:
        raise ValueError("No approved non-empty text files were found")
    corpus = "\n\n".join(pieces)
    if len(corpus.encode("utf-8")) < 1000:
        raise ValueError("Approved corpus is too small; add more permitted training text")
    fingerprint = hashlib.sha256(json.dumps(sources, sort_keys=True).encode("utf-8")).hexdigest()
    return corpus, sources, fingerprint

def run_cycle(args):
    root = Path(args.data_dir)
    corpus, sources, fingerprint = load_approved_corpus(root)
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    state_path = work / "cycle-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    if state.get("corpus_fingerprint") == fingerprint:
        print("No new approved dataset revision; waiting.")
        return False
    corpus_path = work / "approved-corpus.txt"
    corpus_path.write_text(corpus, encoding="utf-8")
    checkpoint = Path(args.checkpoint)
    command = [sys.executable, str(Path(__file__).with_name("train.py")),
               "--data", str(corpus_path), "--tokenizer", args.tokenizer,
               "--out", str(checkpoint), "--steps", str(args.steps_per_cycle),
               "--eval-interval", str(args.eval_interval), "--save-interval", str(args.eval_interval),
               "--device", args.device]
    if checkpoint.exists():
        command.append("--resume")
    print("Starting approved-data training cycle:", json.dumps(sources, ensure_ascii=False))
    subprocess.run(command, check=True)
    new_state = {"corpus_fingerprint": fingerprint, "sources": sources,
                 "checkpoint": str(checkpoint), "last_cycle_steps": args.steps_per_cycle,
                 "updated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    temp = state_path.with_suffix(".tmp")
    temp.write_text(json.dumps(new_state, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(state_path)
    print("Training cycle completed and checkpoint saved.")
    return True

def main():
    p = argparse.ArgumentParser(description="NEX AI approved-data self-training worker")
    p.add_argument("--data-dir", default="data/approved")
    p.add_argument("--tokenizer", default="tokenizer.json")
    p.add_argument("--checkpoint", default="checkpoints/nex-ai-0.2.pt")
    p.add_argument("--work-dir", default="training-work")
    p.add_argument("--steps-per-cycle", type=int, default=50)
    p.add_argument("--eval-interval", type=int, default=25)
    p.add_argument("--device", choices=("auto","cpu","cuda","mps"), default="auto")
    p.add_argument("--watch", action="store_true", help="Poll for newly approved dataset revisions")
    p.add_argument("--poll-seconds", type=int, default=300)
    a = p.parse_args()
    if a.steps_per_cycle < 1 or a.eval_interval < 1 or a.poll_seconds < 10:
        p.error("steps and eval interval must be positive; poll interval must be at least 10 seconds")
    while True:
        try:
            run_cycle(a)
        except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError) as error:
            print(f"Training cycle stopped safely: {error}", file=sys.stderr)
            if not a.watch:
                raise
        if not a.watch:
            break
        time.sleep(a.poll_seconds)

if __name__ == "__main__":
    main()
