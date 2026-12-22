import argparse
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from android_bridge import AndroidBridge


MODEL = "interviewer-hr-1"
DEMO = "dev.interview2api.demo"


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        if isinstance(data, str):
            data = {"error": {"message": data}}
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.respond(404, "Unknown endpoint")
        auth = self.headers.get("Authorization", "").encode()
        if not secrets.compare_digest(auth, self.server.auth):
            return self.respond(401, "Invalid API key")
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                return self.respond(400, "Expected 1 to 65536 bytes of JSON")
            data = json.loads(self.rfile.read(size).decode())
            messages = data["messages"]
            if data["model"] != MODEL or data.get("stream", False) is not False:
                return self.respond(400, f"Use model {MODEL} with streaming disabled")
            last = messages[-1]
            prompt = last["content"]
            if last["role"] != "user" or not isinstance(prompt, str) or not prompt.strip():
                raise ValueError
            prompt.encode("utf-8")
        except (ValueError, TypeError, KeyError, IndexError, RecursionError):
            return self.respond(400, "Expected model and a final user message with text")

        if not self.server.busy.acquire(blocking=False):
            return self.respond(429, "Interview already in progress")
        try:
            answer = self.server.bridge.ask(prompt)
        except TimeoutError:
            return self.respond(504, "No stable new reply. Check the screen before retrying.")
        except Exception as exc:
            return self.respond(502, f"Android bridge failed ({type(exc).__name__}). Check device, app and IDs.")
        finally:
            self.server.busy.release()

        self.respond(200, {
            "id": "chatcmpl-" + secrets.token_hex(8),
            "object": "chat.completion",
            "created": int(time.time()),
            "model": MODEL,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": answer},
                         "finish_reason": "stop"}],
        })


def make_server(bridge, key, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.auth = f"Bearer {key}".encode()
    server.bridge = bridge
    server.busy = threading.Lock()
    return server


def main():
    parser = argparse.ArgumentParser(description="Expose a foreground Android interview as a local chat API.")
    parser.add_argument("--serial", required=True, help="Device serial from adb devices")
    parser.add_argument("--package", default=DEMO)
    parser.add_argument("--input-id", default="question")
    parser.add_argument("--send-id", default="send")
    parser.add_argument("--reply-id", default="reply")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    ids = [s if ":" in s else f"{args.package}:id/{s}"
           for s in (args.input_id, args.send_id, args.reply_id)]
    key = os.getenv("INTERVIEW_API_KEY")
    if key and (not key.isascii() or not key.isprintable() or " " in key):
        parser.error("INTERVIEW_API_KEY must contain printable ASCII without spaces")
    bridge = AndroidBridge(args.serial, args.package, *ids)
    if not key:
        key = "sk-local-" + secrets.token_urlsafe(24)
        print("Temporary API key:", key, flush=True)
    with make_server(bridge, key, args.port) as server:
        print(f"http://127.0.0.1:{server.server_port}/v1  ->  {args.serial} / {args.package}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
