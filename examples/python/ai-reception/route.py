"""route.py: DotSIP asks this endpoint what to do with each call.

Every incoming call is answered and handed to one agent, with the right "right-1".

Run:  python route.py        listens on http://127.0.0.1:8099/
      PORT=9001 python route.py
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Who answers. This one line is the whole choice of the voice:
#   "agent-desk"    OpenAI
#   "agent-eleven"  ElevenLabs
#   "agent-gemini"  Google Gemini
#   "agent-grok"    xAI Grok
AGENT = "agent-desk"

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8099"))


def decide(ask):
    # The call is over. DotSIP only reports it; the answer is discarded.
    if isinstance(ask, dict) and ask.get("event") == "ended":
        return {"format_version": 1, "action": "reject"}

    # A new call: answer it and hand it to the agent.
    return {
        "format_version": 2,
        "commands": [
            {"do": "answer"},
            {"do": "agent", "agent": AGENT, "rights": "right-1"},
        ],
    }


def not_json(name):
    # NaN and Infinity are not JSON.
    raise ValueError(name)


def read_json(handler):
    # A body that is not JSON is treated as an empty request.
    try:
        length = max(0, int(handler.headers.get("Content-Length") or 0))
        return json.loads(handler.rfile.read(length).decode("utf-8"), parse_constant=not_json)
    except (ValueError, RecursionError):
        return {}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.dumps(decide(read_json(self))).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST


if __name__ == "__main__":
    print(f"route endpoint: http://{HOST}:{PORT}/", flush=True)
    try:
        ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
