import random
import threading
import time
import traceback
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from chessapp import engine

MIN_BOT_DELAY = 0.45

LEVEL_LABELS = {
    "easy": "Bot Dễ (~800)",
    "medium": "Bot Trung bình (~1200)",
    "hard": "Bot Khó (~1600)",
}


@dataclass
class GameState:
    board: engine.Board = field(default_factory=engine.Board.initial)
    human_color: str = "w"
    bot_color: str = "b"
    level: str = "easy"
    mode: str = "free"  # "free" or "timed"
    white_time: float = 600.0
    black_time: float = 600.0
    increment: float = 0.0
    last_tick: float = field(default_factory=time.time)
    san_history: List[str] = field(default_factory=list)
    board_stack: List[engine.Board] = field(default_factory=list)
    last_move: Optional[List[str]] = None
    over: bool = False
    result_code: str = "*"
    result_text: str = ""


class Session:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.game: Optional[GameState] = None
        self.thinking: bool = False
        self.token: int = 0
        self.stop_event: threading.Event = threading.Event()
        self.new_game(color="w", level="easy", mode="free", minutes=10, increment=0)

    def new_game(
        self,
        color: str = "w",
        level: str = "easy",
        mode: str = "free",
        minutes: int = 10,
        increment: int = 0,
    ) -> Dict[str, Any]:
        with self.lock:
            self.stop_event.set()
            self.token += 1
            self.thinking = False
            self.stop_event = threading.Event()

            if color == "random":
                human_color = random.choice(["w", "b"])
            elif color in ("w", "b"):
                human_color = color
            else:
                human_color = "w"

            bot_color = "b" if human_color == "w" else "w"
            lvl = level if level in LEVEL_LABELS else "easy"
            md = mode if mode in ("free", "timed") else "free"
            init_sec = max(60.0, float(minutes) * 60.0)
            inc_sec = max(0.0, float(increment))

            self.game = GameState(
                board=engine.Board.initial(),
                human_color=human_color,
                bot_color=bot_color,
                level=lvl,
                mode=md,
                white_time=init_sec,
                black_time=init_sec,
                increment=inc_sec,
                last_tick=time.time(),
            )
            self._maybe_bot()
            return self.state()

    def _update_clock_locked(self) -> None:
        g = self.game
        if g is None or g.over or g.mode != "timed":
            if g is not None:
                g.last_tick = time.time()
            return
        now = time.time()
        dt = max(0.0, now - g.last_tick)
        g.last_tick = now
        if g.board.turn == "w":
            g.white_time = max(0.0, g.white_time - dt)
            if g.white_time <= 0.0:
                g.over = True
                g.result_code = "0-1"
                g.result_text = "Đen thắng! (Trắng hết giờ)"
        else:
            g.black_time = max(0.0, g.black_time - dt)
            if g.black_time <= 0.0:
                g.over = True
                g.result_code = "1-0"
                g.result_text = "Trắng thắng! (Đen hết giờ)"

    def _apply(self, mv: engine.Move) -> None:
        g = self.game
        if g is None or g.over:
            return
        self._update_clock_locked()
        if g.over:
            return

        moving_color = g.board.turn
        all_legal = g.board.legal_moves()
        san = g.board.to_san(mv, all_legal)
        g.board_stack.append(g.board.copy())
        g.board = g.board.apply_move(mv)
        g.san_history.append(san)
        g.last_move = [mv.from_sq, mv.to_sq]

        if g.mode == "timed" and g.increment > 0:
            if moving_color == "w":
                g.white_time += g.increment
            else:
                g.black_time += g.increment

        out = g.board.outcome()
        if out is not None:
            g.over = True
            g.result_code, g.result_text = out

    def _maybe_bot(self) -> None:
        g = self.game
        if g is None or g.over or g.board.turn != g.bot_color or self.thinking:
            return

        self.thinking = True
        token = self.token
        stop = self.stop_event
        board = g.board.copy()
        history = list(g.san_history)
        level = g.level
        rem = g.white_time if g.bot_color == "w" else g.black_time
        limit = 1.2 if g.mode == "free" else max(0.3, min(2.0, rem / 30.0))

        def work() -> None:
            t0 = time.time()
            try:
                mv = engine.choose_move(board, stop, limit, history, level=level)
            except Exception:
                traceback.print_exc()
                mv = None
            wait = MIN_BOT_DELAY - (time.time() - t0)
            if wait > 0:
                stop.wait(wait)
            with self.lock:
                if token != self.token or not self.thinking:
                    return
                self.thinking = False
                game = self.game
                if game is None or game.over or game.board.turn != game.bot_color:
                    return
                legal = game.board.legal_moves()
                if mv is None or mv not in legal:
                    if not legal:
                        return
                    mv = legal[0]
                self._apply(mv)

        threading.Thread(target=work, daemon=True).start()

    def human_move(self, from_sq: str, to_sq: str, promo: Optional[str] = None) -> Dict[str, Any]:
        with self.lock:
            g = self.game
            if g is None:
                raise ValueError("Chưa khởi tạo ván cờ.")
            self._update_clock_locked()
            if g.over:
                return self.state()
            if g.board.turn != g.human_color or self.thinking:
                raise ValueError("Chưa đến lượt của bạn.")

            legal = g.board.legal_moves()
            chosen: Optional[engine.Move] = None
            for m in legal:
                if m.from_sq == from_sq and m.to_sq == to_sq:
                    if m.promo is None:
                        chosen = m
                        break
                    if (promo or "q").lower() == m.promo:
                        chosen = m
                        break

            if chosen is None:
                raise ValueError("Nước đi không hợp lệ.")

            self._apply(chosen)
            if not g.over:
                self._maybe_bot()
            return self.state()

    def undo(self) -> Dict[str, Any]:
        with self.lock:
            g = self.game
            if g is None:
                return self.state()
            if g.mode == "timed":
                raise ValueError("Chế độ chơi theo giờ không hỗ trợ đi lại.")

            self.stop_event.set()
            self.token += 1
            self.thinking = False
            self.stop_event = threading.Event()

            if not g.board_stack:
                return self.state()

            while g.board_stack:
                prev_board = g.board_stack.pop()
                g.san_history.pop()
                g.board = prev_board
                if g.board.turn == g.human_color:
                    break

            g.over = False
            g.result_code = "*"
            g.result_text = ""
            g.last_move = None
            return self.state()

    def hint(self) -> Dict[str, Any]:
        with self.lock:
            g = self.game
            if g is None or g.over or g.board.turn != g.human_color:
                return {"hint": None}
            board_copy = g.board.copy()
            hist_copy = list(g.san_history)

        mv = engine.choose_move(board_copy, None, 0.8, hist_copy, level="hard")
        if mv is None:
            return {"hint": None}
        return {"hint": [mv.from_sq, mv.to_sq]}

    def resign(self) -> Dict[str, Any]:
        with self.lock:
            g = self.game
            if g is None:
                return self.state()
            self.stop_event.set()
            self.token += 1
            self.thinking = False
            self.stop_event = threading.Event()

            if not g.over:
                g.over = True
                g.result_code = "0-1" if g.human_color == "w" else "1-0"
                g.result_text = "Bot thắng! (Đầu hàng)"
            return self.state()

    def get_pgn(self) -> str:
        with self.lock:
            g = self.game
            if g is None:
                return ""
            w_name = "Bạn" if g.human_color == "w" else LEVEL_LABELS[g.level]
            b_name = LEVEL_LABELS[g.level] if g.bot_color == "b" else "Bạn"
            headers = [
                '[Event "Chess Offline on Haiku OS"]',
                '[Site "Haiku OS Local"]',
                f'[White "{w_name}"]',
                f'[Black "{b_name}"]',
                f'[Result "{g.result_code}"]',
                "",
            ]
            moves_parts: List[str] = []
            for idx in range(0, len(g.san_history), 2):
                num = idx // 2 + 1
                w_mv = g.san_history[idx]
                b_mv = g.san_history[idx + 1] if idx + 1 < len(g.san_history) else ""
                if b_mv:
                    moves_parts.append(f"{num}. {w_mv} {b_mv}")
                else:
                    moves_parts.append(f"{num}. {w_mv}")
            if g.result_code != "*":
                moves_parts.append(g.result_code)
            return "\n".join(headers) + " ".join(moves_parts) + "\n"

    def _captured_info(self, board: engine.Board) -> Dict[str, Any]:
        start_counts = {"P": 8, "N": 2, "B": 2, "R": 2, "Q": 1, "p": 8, "n": 2, "b": 2, "r": 2, "q": 1}
        curr_counts: Dict[str, int] = {k: 0 for k in start_counts}
        for r in range(8):
            for c in range(8):
                p = board.grid[r][c]
                if p in curr_counts:
                    curr_counts[p] += 1

        w_captured: List[str] = []
        b_captured: List[str] = []
        order = ["q", "r", "b", "n", "p"]
        for pt in order:
            missing_b = max(0, start_counts[pt] - curr_counts[pt])
            w_captured.extend([pt] * missing_b)
            up = pt.upper()
            missing_w = max(0, start_counts[up] - curr_counts[up])
            b_captured.extend([up] * missing_w)

        w_score = sum(engine.PIECE_VALUES[p.lower()] // 100 for p in w_captured)
        b_score = sum(engine.PIECE_VALUES[p.lower()] // 100 for p in b_captured)
        return {
            "w_captured": w_captured,
            "b_captured": b_captured,
            "w_diff": max(0, w_score - b_score),
            "b_diff": max(0, b_score - w_score),
        }

    def state(self) -> Dict[str, Any]:
        with self.lock:
            g = self.game
            if g is None:
                return {}
            self._update_clock_locked()
            legal_map: Dict[str, List[str]] = {}
            if not g.over and g.board.turn == g.human_color and not self.thinking:
                for m in g.board.legal_moves():
                    legal_map.setdefault(m.from_sq, []).append(m.to_sq)

            cap = self._captured_info(g.board)
            return {
                "grid": g.board.grid,
                "turn": g.board.turn,
                "human_color": g.human_color,
                "bot_color": g.bot_color,
                "bot_label": LEVEL_LABELS[g.level],
                "level": g.level,
                "mode": g.mode,
                "white_time": round(g.white_time, 1),
                "black_time": round(g.black_time, 1),
                "thinking": self.thinking,
                "in_check": g.board.in_check(g.board.turn),
                "san_history": list(g.san_history),
                "last_move": g.last_move,
                "legal_moves": legal_map,
                "captured": cap,
                "over": g.over,
                "result_code": g.result_code,
                "result_text": g.result_text,
                "can_undo": (g.mode == "free" and len(g.board_stack) > 0),
            }
