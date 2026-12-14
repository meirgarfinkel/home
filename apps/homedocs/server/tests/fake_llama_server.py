# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stand-in for llama.cpp's llama-server, for the tests: /health, and /v1/chat/completions streaming a canned
reply a word at a time as server-sent events. Takes llama-server's arguments (only --host and --port are used)
and these of its own: --reply TEXT, --delay S (between words), --die-after N (exit after N words),
--slow-start S (before listening), --pid-file PATH (appends its pid), --args-file PATH (writes its arguments)."""

import argparse
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--reply", default="Hello there.")
    p.add_argument("--delay", type=float, default=0.0)
    p.add_argument("--die-after", type=int, default=None)
    p.add_argument("--slow-start", type=float, default=0.0)
    p.add_argument("--pid-file", default=None)
    p.add_argument("--args-file", default=None)
    a, _ = p.parse_known_args()
    if a.pid_file:
        with open(a.pid_file, "a") as f:
            f.write(f"{os.getpid()}\n")
    if a.args_file:
        with open(a.args_file, "w") as f:
            json.dump(sys.argv[1:], f)
    time.sleep(a.slow_start)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200 if self.path == "/health" else 404)
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            if a.args_file:
                with open(a.args_file + ".request", "w") as f:
                    json.dump(body, f)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            words = a.reply.split(" ")
            try:
                for i, w in enumerate(words):
                    if a.die_after is not None and i >= a.die_after:
                        self.wfile.flush()
                        os._exit(1)
                    piece = w if i == len(words) - 1 else w + " "
                    data = {"choices": [{"delta": {"content": piece}}]}
                    self.wfile.write(f"data: {json.dumps(data)}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(a.delay)
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass

    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
