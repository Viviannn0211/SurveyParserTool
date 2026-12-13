import csv
import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from xml.etree import ElementTree as ET

from .session import Session

ASSETS = Path(__file__).resolve().parent


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, content, mime="application/json"):
        payload = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path not in ("/", "/gui.js"):
            return self.send_error(404)
        name, mime = (
            ("gui.html", "text/html") if self.path == "/" else ("gui.js", "text/javascript")
        )
        self.reply(200, (ASSETS / name).read_text(encoding="utf-8-sig"), mime)

    def do_POST(self):
        session = self.server.session
        if self.headers.get("X-Session") != session.token:
            return self.send_error(403)
        try:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            with session.lock:
                if self.path in ("/load", "/upload"):
                    result = session.load(body if self.path == "/upload" else None)
                else:
                    result = session.action(self.path, json.loads(body))
            self.reply(200, json.dumps(result, ensure_ascii=False))
        except (ValueError, OSError, csv.Error, KeyError, TypeError, ET.ParseError) as error:
            self.reply(400, json.dumps(dict(error=str(error))))


def create_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.session = Session()
    server.url = f"http://127.0.0.1:{server.server_port}/#{server.session.token}"
    return server


def run_web():
    with create_server() as server:
        url = server.url
        print(f"問卷檢核　{url}\n按 Ctrl+C 結束服務", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
