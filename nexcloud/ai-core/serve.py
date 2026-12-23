"""Local OpenAI-compatible inference server for the original NEX AI checkpoint.

Bind to loopback by default. If exposed on a non-loopback interface, require
NEXAI_SERVE_TOKEN and keep the service behind a private network/reverse proxy.
"""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import torch

from model import ModelConfig, NEXLanguageModel
from tokenizer import NEXTokenizer, BOS_ID, EOS_ID


def load_engine(checkpoint_path, tokenizer_path, device="auto"):
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    tokenizer = NEXTokenizer.load(tokenizer_path)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    config = ModelConfig(**checkpoint["config"])
    expected = {"format": "nex-bpe-v1", "merges": tokenizer.merges}
    if checkpoint.get("tokenizer") != expected:
        raise ValueError("Checkpoint tokenizer does not match tokenizer.json")
    model = NEXLanguageModel(config).to(device)
    model.load_state_dict(checkpoint["model"])
    model.eval()
    return model, tokenizer, device


def format_prompt(messages):
    lines = []
    for message in messages:
        role = message["role"]
        content = message["content"].strip()
        if content:
            speaker = {"system": "시스템 지침", "user": "사용자", "assistant": "NEX AI"}[role]
        lines.append(speaker + ": " + content)
    lines.append("NEX AI:")
    return "\n".join(lines)


def create_handler(model, tokenizer, device, token, max_output_tokens):
    class Handler(BaseHTTPRequestHandler):
        server_version = "NEX-AI/0.1"

        def send_json(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if urlparse(self.path).path == "/health":
                return self.send_json(200, {"ok": True, "service": "nex-ai-inference", "device": device})
            return self.send_json(404, {"error": {"message": "Not found"}})

        def do_POST(self):
            if urlparse(self.path).path != "/v1/chat/completions":
                return self.send_json(404, {"error": {"message": "Not found"}})
            if token and self.headers.get("Authorization", "") != "Bearer " + token:
                return self.send_json(401, {"error": {"message": "Unauthorized"}})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self.send_json(400, {"error": {"message": "Invalid content length"}})
            if length < 1 or length > 65536:
                return self.send_json(413, {"error": {"message": "Request body must be 1-65536 bytes"}})
            try:
                body = json.loads(self.rfile.read(length))
                messages = body.get("messages")
                if not isinstance(messages, list) or not 1 <= len(messages) <= 12:
                    raise ValueError("messages must contain 1-12 items")
                normalized = []
                for item in messages:
                    if not isinstance(item, dict) or item.get("role") not in ("user", "assistant", "system") or not isinstance(item.get("content"), str):
                        raise ValueError("invalid message")
                    content = item["content"].strip()
                    if not content or len(content) > 6000:
                        raise ValueError("message content must contain 1-6000 characters")
                    normalized.append({"role": item["role"], "content": content})
                prompt = format_prompt([m for m in normalized if m["role"] != "system"])
                ids = tokenizer.encode(prompt)
                max_new = body.get("max_tokens", 64)
                if not isinstance(max_new, int) or isinstance(max_new, bool):
                    raise ValueError("max_tokens must be an integer")
                max_new = max(1, min(max_new, max_output_tokens, model.config.block_size - 2))
                ids = ids[-max(1, model.config.block_size - max_new):]
                input_ids = torch.tensor([ids], dtype=torch.long, device=device)
                with torch.inference_mode():
                    generated = model.generate(input_ids, max_new_tokens=max_new, temperature=0.8, top_k=32)
                answer = tokenizer.decode(generated[0, len(ids):].tolist()).strip()
                if not answer:
                    answer = "학습된 답변을 생성하지 못했습니다. 승인된 학습 데이터와 모델 학습 상태를 확인해 주세요."
                return self.send_json(200, {
                    "id": "nexai-local",
                    "object": "chat.completion",
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "length"}],
                    "model": "nex-ai-scratch",
                })
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                return self.send_json(400, {"error": {"message": str(error)}})
            except Exception:
                return self.send_json(500, {"error": {"message": "Inference failed"}})

        def log_message(self, *_args):
            return

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Serve a trained NEX AI checkpoint")
    parser.add_argument("--checkpoint", default="checkpoints/nex-ai-0.2.pt")
    parser.add_argument("--tokenizer", default="tokenizer.json")
    parser.add_argument("--host", default=os.environ.get("NEXAI_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8090")))
    parser.add_argument("--device", choices=("auto", "cpu", "cuda", "mps"), default="auto")
    parser.add_argument("--max-output-tokens", type=int, default=128)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or not 1 <= args.max_output_tokens <= 128:
        parser.error("port or max-output-tokens is outside the supported range")
    token = os.environ.get("NEXAI_SERVE_TOKEN", "")
    if args.host not in ("127.0.0.1", "localhost", "::1") and len(token) < 32:
        parser.error("NEXAI_SERVE_TOKEN (at least 32 characters) is required on non-loopback interfaces")
    torch.set_num_threads(max(1, min(4, torch.get_num_threads())))
    model, tokenizer, device = load_engine(args.checkpoint, args.tokenizer, args.device)
    server = ThreadingHTTPServer((args.host, args.port),
                                 create_handler(model, tokenizer, device, token, args.max_output_tokens))
    print(f"NEX AI inference ready on {args.host}:{args.port} ({device})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
