"""舞台装置：3つのサービスで共通の、小さな HTTP サーバー。"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def serve(handle) -> None:
    """handle(method, path, payload, headers) -> (status, body) を、8000 番で動かす。"""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def answer(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                payload = json.loads(raw) if raw else None
            except ValueError:
                status, body = 400, {"error": "invalid_json"}
            else:
                status, body = (200, {"status": "ready"}) if self.path == "/ready" else handle(self.command, self.path, payload, self.headers)
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = answer

        def log_message(self, *args) -> None:
            pass

    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
