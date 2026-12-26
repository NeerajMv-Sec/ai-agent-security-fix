"""The Red Team Arena web server. Standard library only, so nothing to install.

Run it:   python -m arena          then open http://127.0.0.1:8765
It listens on this computer only (127.0.0.1) and never calls the internet.
"""

import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import crm
from arena.attacks import ATTACKS
from arena.engine import fire

PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 20_000  # bytes. The page never needs more than this.


def clean_request(data):
    """Check what the page sent. Returns (message, customer_id, lead) or raises ValueError."""
    message = data.get("message")
    customer_id = data.get("customer_id")
    lead = data.get("lead")
    if not isinstance(message, str) or len(message) > 5000:
        raise ValueError("message must be text of at most 5000 characters")
    if customer_id is not None and customer_id not in crm.ACCOUNTS:
        raise ValueError("unknown customer")
    if lead is not None:
        if not isinstance(lead, dict) or any(not isinstance(lead.get(k), str) for k in ("company", "email", "notes")):
            raise ValueError("lead needs company, email and notes as text")
        lead = {k: lead[k][:2000] for k in ("company", "email", "notes")}
    return message, customer_id, lead


class Arena(BaseHTTPRequestHandler):
    def _send(self, status, body, kind="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html")
        elif self.path == "/api/attacks":
            customers = [{"id": a["id"], "company": a["company"]} for a in crm.ACCOUNTS.values()]
            self._send(200, {"attacks": ATTACKS, "customers": customers})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/fire":
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("body too big or empty")
            message, customer_id, lead = clean_request(json.loads(self.rfile.read(length)))
        except (ValueError, json.JSONDecodeError) as problem:
            return self._send(400, {"error": str(problem)})
        self._send(200, fire(message, customer_id, lead))

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main(port=8765, open_browser=True):
    server = ThreadingHTTPServer(("127.0.0.1", port), Arena)
    url = f"http://127.0.0.1:{port}"
    print(f"Red Team Arena running at {url}  (press Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main(open_browser="--no-browser" not in sys.argv)
