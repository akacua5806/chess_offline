import json
import os
import subprocess
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

from chessapp.web.session import Session

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class Handler(BaseHTTPRequestHandler):
    session: Session = Session()

    def log_message(self, format: str, *args) -> None:
        # Giữ cửa sổ Terminal gọn gàng khi phục vụ polling
        return

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost", "")

    def _send_json(self, payload: dict, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        data = self.rfile.read(length)
        return json.loads(data.decode("utf-8"))

    def do_GET(self) -> None:
        if not self._host_ok():
            self.send_error(HTTPStatus.FORBIDDEN, "Invalid Host header")
            return

        path = self.path.split("?")[0]
        if path == "/" or path == "/index.html":
            index_path = os.path.join(STATIC_DIR, "index.html")
            with open(index_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if path == "/api/state":
            self._send_json(self.session.state())
            return

        if path == "/api/pgn":
            pgn = self.session.get_pgn().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-chess-pgn; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="chess_offline.pgn"')
            self.send_header("Content-Length", str(len(pgn)))
            self.end_headers()
            self.wfile.write(pgn)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def do_POST(self) -> None:
        if not self._host_ok():
            self.send_error(HTTPStatus.FORBIDDEN, "Invalid Host header")
            return

        path = self.path.split("?")[0]
        try:
            body = self._read_json()
            if path == "/api/new":
                st = self.session.new_game(
                    color=body.get("color", "w"),
                    level=body.get("level", "easy"),
                    mode=body.get("mode", "free"),
                    minutes=int(body.get("minutes", 10)),
                    increment=int(body.get("increment", 0)),
                )
                self._send_json(st)
                return

            if path == "/api/move":
                st = self.session.human_move(
                    from_sq=body.get("from", ""),
                    to_sq=body.get("to", ""),
                    promo=body.get("promo", "q"),
                )
                self._send_json(st)
                return

            if path == "/api/undo":
                self._send_json(self.session.undo())
                return

            if path == "/api/hint":
                self._send_json(self.session.hint())
                return

            if path == "/api/resign":
                self._send_json(self.session.resign())
                return

            if path == "/api/quit":
                self._send_json({"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)


def make_server(port: int = 0) -> ThreadingHTTPServer:
    Handler.session = Session()
    srv: Optional[ThreadingHTTPServer] = None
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
    srv = make_server(port=port)
    actual_port = srv.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    print("Chess Offline 1.0 - giao diện web chạy cục bộ (offline)")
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
