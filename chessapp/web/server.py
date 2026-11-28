"""Máy chủ HTTP cục bộ (chỉ lắng nghe 127.0.0.1) + mở trình duyệt. Chỉ dùng thư viện chuẩn của Python."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from ..constants import APP_NAME, APP_VERSION
from .session import Session, SessionError

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class Handler(BaseHTTPRequestHandler):
    session: Session = None  # được gán trong make_server
    server_version = "ChessOffline/" + APP_VERSION

    def log_message(self, fmt, *args):  # im lặng
        pass

    # ----------------------------------------------------------------- tiện ích
    def _send(self, code: int, body: bytes, ctype: str, headers: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except ValueError:
            raise SessionError("Dữ liệu gửi lên không hợp lệ.")

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost", "")

    # --------------------------------------------------------------------- GET
    def do_GET(self) -> None:
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        path = urlparse(self.path).path
        try:
            if path in ("/", "/index.html"):
                with open(os.path.join(STATIC_DIR, "index.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if path == "/api/state":
                return self._json(self.session.state())
            if path == "/api/info":
                return self._json(self.session.info())
            if path == "/api/pgn":
                text = self.session.pgn()
                return self._send(
                    200, text.encode("utf-8"), "application/x-chess-pgn; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="chess_game.pgn"'},
                )
            self._send(404, b"not found", "text/plain")
        except SessionError as e:
            self._json({"error": str(e)}, 400)

    # -------------------------------------------------------------------- POST
    def do_POST(self) -> None:
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        path = urlparse(self.path).path
        s = self.session
        try:
            data = self._read_json()
            if path == "/api/new":
                s.new_game(str(data.get("color", "white")), str(data.get("level", "medium")), data.get("time"))
            elif path == "/api/move":
                s.move(int(data["from"]), int(data["to"]), int(data.get("promo", 0)))
            elif path == "/api/undo":
                s.undo()
            elif path == "/api/resign":
                s.resign()
            elif path == "/api/hint":
                s.hint()
            elif path == "/api/quit":
                self._json({"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            else:
                return self._send(404, b"not found", "text/plain")
            self._json(s.state())
        except SessionError as e:
            self._json({"error": str(e)}, 400)
        except (KeyError, ValueError, TypeError):
            self._json({"error": "Yêu cầu không hợp lệ."}, 400)


def make_server(port: int = 0) -> ThreadingHTTPServer:
    Handler.session = Session()
    srv = None
    ports = [port] if port else [8765, 8766, 8767, 0]
    for p in ports:
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            break
        except OSError:
            continue
    if srv is None:
        raise RuntimeError("Không mở được cổng mạng cục bộ.")
    srv.daemon_threads = True
    return srv


def open_browser(url: str) -> bool:
    try:
        if webbrowser.open(url):
            return True
    except Exception:
        pass
    # Haiku: lệnh `open` sẽ mở URL bằng trình duyệt mặc định (WebPositive)
    for cmd in (["open", url], ["xdg-open", url]):
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            continue
    return False


def run_web(port: int = 0, launch_browser: bool = True) -> None:
    srv = make_server(port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"{APP_NAME} {APP_VERSION} - giao diện web chạy cục bộ (offline)")
    print(f"Mở trình duyệt (WebPositive trên Haiku) và vào địa chỉ:  {url}")
    print("Nhấn Ctrl+C ở cửa sổ này (hoặc nút 'Thoát' trong trang) để tắt ứng dụng.")
    if launch_browser:
        open_browser(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
