import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from socketserver import ThreadingMixIn

if __package__ in {None, ""}:
    root_dir = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root_dir))

from services.model.gpt_adapter import process_chore_input  # noqa: E402


HOST = os.getenv("ASSISTANT_API_HOST", "127.0.0.1")
PORT = int(os.getenv("ASSISTANT_API_PORT", "8080"))


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        self._send_empty(204)

    def do_GET(self):
        if self.path == "/health":
            self._send_json({"ok": True, "service": "choredeck-api"})
            return
        self._send_json({"error": "not found"}, status=404)

    def do_POST(self):
        if self.path != "/api/process":
            self._send_json({"error": "not found"}, status=404)
            return
        try:
            payload = self._read_json()
            result = process_chore_input(payload)
            self._send_json(result)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def _send_empty(self, status):
        self.send_response(status)
        self._cors_headers()
        self.end_headers()

    def _send_json(self, body, status=200):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type,Authorization")

    def log_message(self, format, *args):
        print(f"{self.address_string()} - {format % args}")


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"ChoreDeck API running at http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
