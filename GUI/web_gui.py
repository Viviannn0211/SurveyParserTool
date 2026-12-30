import csv
import json
import os
import subprocess
import sys
import threading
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
        if self.path in ("/load", "/upload") and not self.server.page_ready.is_set():
            self.server.page_ready.set()
            print("瀏覽器已連線，請保留此終端機。", flush=True)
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


def create_server(*, test_output=False):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.session = Session(test_output=test_output)
    server.page_ready = threading.Event()
    server.url = f"http://127.0.0.1:{server.server_port}/#{server.session.token}"
    return server


def open_page(server):
    """Wait for the page to contact this session before reporting success."""
    try:
        requested = webbrowser.open(server.url, new=2)
    except (OSError, webbrowser.Error):
        requested = False
    if requested:
        server.page_ready.wait(8)
    if not server.page_ready.is_set() and sys.platform == "win32":
        for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            if not os.environ.get(base):
                continue
            edge = Path(os.environ[base]) / "Microsoft/Edge/Application/msedge.exe"
            if not edge.is_file():
                continue
            print("尚未收到瀏覽器回應，嘗試以 Microsoft Edge 開啟。", flush=True)
            try:
                subprocess.Popen([str(edge), server.url])
            except OSError:
                continue
            server.page_ready.wait(5)
            break
    if not server.page_ready.is_set():
        print(f"尚未連上頁面。請複製以下完整網址至瀏覽器（包含 # 後的內容）：\n{server.url}", flush=True)


def run_web(*, test_output=False):
    with create_server(test_output=test_output) as server:
        url = server.url
        print(f"問卷檢核服務已啟動，按 Ctrl+C 結束服務。\n{url}", flush=True)
        threading.Thread(target=open_page, args=(server,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
