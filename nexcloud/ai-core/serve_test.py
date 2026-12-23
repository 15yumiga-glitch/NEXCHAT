"""HTTP smoke test for the local NEX AI inference server."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import torch

from serve import create_handler, load_engine


def request(url, token, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--tokenizer", required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    model, tokenizer, device = load_engine(args.checkpoint, args.tokenizer, "cpu")
    token = "test-token-that-is-long-enough-for-local-inference"
    server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(model, tokenizer, device, token, 8))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        status, health = request(base + "/health", token)
        assert status == 200 and health["service"] == "nex-ai-inference"
        status, denied = request(base + "/v1/chat/completions", "wrong-token", {"messages": [{"role": "user", "content": "안녕"}]})
        assert status == 401 and "error" in denied
        status, invalid = request(base + "/v1/chat/completions", token, {"messages": []})
        assert status == 400 and "error" in invalid
        status, result = request(base + "/v1/chat/completions", token, {
            "model": "nex-ai-scratch",
            "messages": [{"role": "user", "content": "안녕하세요"}],
            "max_tokens": 4,
        })
        assert status == 200
        assert result["choices"][0]["message"]["role"] == "assistant"
        assert isinstance(result["choices"][0]["message"]["content"], str)
        print("NEX AI local inference HTTP, auth, validation, and response tests passed.")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


if __name__ == "__main__":
    main()
