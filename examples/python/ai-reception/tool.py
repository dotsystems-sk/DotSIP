"""tool.py: DotSIP POSTs here each time the agent uses a tool.

"tool" says which tool, "arguments" holds what the model filled in.
Hanging up needs nothing here: DotSIP confirms end_call itself.

Run:  python tool.py         listens on http://127.0.0.1:8098/
      PORT=9002 python tool.py
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8098"))

# In a real system these come from your database.
HOURS = {
    "monday": "8:00 to 16:00", "tuesday": "8:00 to 16:00", "wednesday": "8:00 to 18:00",
    "thursday": "8:00 to 16:00", "friday": "8:00 to 14:00",
    "saturday": "closed", "sunday": "closed",
}


def answer(call):
    if not isinstance(call, dict):
        call = {}
    tool = call.get("tool")
    args = call.get("arguments")
    if not isinstance(args, dict):
        args = {}

    if tool == "check_opening_hours":
        day = args.get("day")
        day = day.strip(" \n\r\t\v\x00").lower() if isinstance(day, str) else ""

        # Never trust the arguments: the model filled them from what a stranger said.
        if day not in HOURS:
            return {
                "ok": False,
                "message": "I can tell you the opening hours for any day of the week, Monday to Sunday. Which day do you mean?",
            }

        hours = HOURS[day]
        return {
            "ok": True,
            "result": {"day": day, "hours": hours},
            "message": f"On {day} we are closed." if hours == "closed" else f"On {day} we are open from {hours}.",
        }

    # A tool this endpoint does not know.
    return {"ok": False, "error": "unknown tool"}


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
        body = json.dumps(answer(read_json(self))).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST


if __name__ == "__main__":
    print(f"tool endpoint: http://{HOST}:{PORT}/", flush=True)
    try:
        ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
