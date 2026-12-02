import json
import threading
import time
import unittest
import urllib.request

from chessapp.web.server import make_server


class TestChessWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.srv = make_server(port=0)
        cls.port = cls.srv.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()
        cls.srv.server_close()

    def _req(self, path: str, method: str = "GET", data: dict = None):
        body = json.dumps(data).encode("utf-8") if data is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(self.base_url + path, data=body, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")

    def test_index_loads(self) -> None:
        status, html = self._req("/")
        self.assertEqual(status, 200)
        self.assertIn("Chess Offline", html)

    def test_new_game_move_bot_reply_and_undo(self) -> None:
        status, raw = self._req("/api/new", "POST", {"color": "w", "level": "easy", "mode": "free"})
        self.assertEqual(status, 200)
        st = json.loads(raw)
        self.assertEqual(st["human_color"], "w")
        self.assertIn("e2", st["legal_moves"])

        status, raw = self._req("/api/move", "POST", {"from": "e2", "to": "e4"})
        self.assertEqual(status, 200)
        st = json.loads(raw)
        self.assertEqual(st["san_history"][0], "e4")

        # Wait for bot reply
        for _ in range(25):
            time.sleep(0.1)
            _, s_raw = self._req("/api/state")
            st = json.loads(s_raw)
            if len(st["san_history"]) >= 2 and not st["thinking"]:
                break
        self.assertEqual(len(st["san_history"]), 2)
        self.assertEqual(st["turn"], "w")

        # Test hint
        status, h_raw = self._req("/api/hint", "POST", {})
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(h_raw)["hint"]), 2)

        # Test undo
        status, u_raw = self._req("/api/undo", "POST", {})
        self.assertEqual(status, 200)
        st_undo = json.loads(u_raw)
        self.assertEqual(len(st_undo["san_history"]), 0)

    def test_resign_and_pgn(self) -> None:
        self._req("/api/new", "POST", {"color": "w", "level": "easy", "mode": "free"})
        status, raw = self._req("/api/resign", "POST", {})
        self.assertEqual(status, 200)
        st = json.loads(raw)
        self.assertTrue(st["over"])
        self.assertIn("Đầu hàng", st["result_text"])

        status, pgn = self._req("/api/pgn", "GET")
        self.assertEqual(status, 200)
        self.assertIn('[Event "Chess Offline on Haiku OS"]', pgn)


if __name__ == "__main__":
    unittest.main()
