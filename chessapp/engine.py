import random
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

FILES = "abcdefgh"
RANKS = "87654321"

PIECE_VALUES = {
    "p": 100,
    "n": 320,
    "b": 330,
    "r": 500,
    "q": 900,
    "k": 20000,
}

PST_PAWN = [
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 25, 25, 10,  5,  5,
     0,  0,  0, 20, 20,  0,  0,  0,
     5, -5,-10,  0,  0,-10, -5,  5,
     5, 10, 10,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
]

PST_KNIGHT = [
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50,
]

PST_BISHOP = [
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -20,-10,-10,-10,-10,-10,-10,-20,
]

PST_ROOK = [
      0,  0,  0,  0,  0,  0,  0,  0,
      5, 10, 10, 10, 10, 10, 10,  5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
      0,  0,  0,  5,  5,  0,  0,  0,
]

PST_QUEEN = [
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5,  5,  5,  5,  0,-10,
     -5,  0,  5,  5,  5,  5,  0, -5,
      0,  0,  5,  5,  5,  5,  0, -5,
    -10,  5,  5,  5,  5,  5,  0,-10,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20,
]

PST_KING = [
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -10,-20,-20,-20,-20,-20,-20,-10,
     20, 20,  0,  0,  0,  0, 20, 20,
     20, 30, 10,  0,  0, 10, 30, 20,
]

PST_MAP = {
    "p": PST_PAWN,
    "n": PST_KNIGHT,
    "b": PST_BISHOP,
    "r": PST_ROOK,
    "q": PST_QUEEN,
    "k": PST_KING,
}


def sq_to_rc(sq: str) -> Tuple[int, int]:
    return 8 - int(sq[1]), FILES.index(sq[0])


def rc_to_sq(r: int, c: int) -> str:
    return f"{FILES[c]}{8 - r}"


def piece_color(p: str) -> Optional[str]:
    if not p:
        return None
    return "w" if p.isupper() else "b"


@dataclass
class Move:
    from_sq: str
    to_sq: str
    promo: Optional[str] = None
    is_en_passant: bool = False
    is_castle: Optional[str] = None  # "K", "Q", "k", "q"

    def uci(self) -> str:
        return f"{self.from_sq}{self.to_sq}{self.promo or ''}"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Move):
            return False
        return (
            self.from_sq == other.from_sq
            and self.to_sq == other.to_sq
            and (self.promo or "") == (other.promo or "")
        )


@dataclass
class Board:
    grid: List[List[str]] = field(default_factory=list)
    turn: str = "w"
    castling: str = "KQkq"
    ep_sq: Optional[str] = None
    halfmove: int = 0
    fullmove: int = 1

    @classmethod
    def initial(cls) -> "Board":
        rows = [
            list("rnbqkbnr"),
            list("pppppppp"),
            [""] * 8,
            [""] * 8,
            [""] * 8,
            [""] * 8,
            list("PPPPPPPP"),
            list("RNBQKBNR"),
        ]
        return cls(grid=rows, turn="w", castling="KQkq", ep_sq=None, halfmove=0, fullmove=1)

    def copy(self) -> "Board":
        return Board(
            grid=[row[:] for row in self.grid],
            turn=self.turn,
            castling=self.castling,
            ep_sq=self.ep_sq,
            halfmove=self.halfmove,
            fullmove=self.fullmove,
        )

    def piece_at(self, r: int, c: int) -> str:
        return self.grid[r][c]

    def find_king(self, color: str) -> Tuple[int, int]:
        target = "K" if color == "w" else "k"
        for r in range(8):
            for c in range(8):
                if self.grid[r][c] == target:
                    return r, c
        return -1, -1

    def is_square_attacked(self, r: int, c: int, by_color: str) -> bool:
        # Pawn attacks
        pawn_dir = 1 if by_color == "w" else -1
        pawn_char = "P" if by_color == "w" else "p"
        pr = r + pawn_dir
        if 0 <= pr < 8:
            for dc in (-1, 1):
                pc = c + dc
                if 0 <= pc < 8 and self.grid[pr][pc] == pawn_char:
                    return True

        # Knight attacks
        knight_char = "N" if by_color == "w" else "n"
        for dr, dc in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < 8 and 0 <= nc < 8 and self.grid[nr][nc] == knight_char:
                return True

        # King attacks
        king_char = "K" if by_color == "w" else "k"
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < 8 and 0 <= nc < 8 and self.grid[nr][nc] == king_char:
                    return True

        # Orthogonal (Rook / Queen)
        rook_chars = ("R", "Q") if by_color == "w" else ("r", "q")
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            while 0 <= nr < 8 and 0 <= nc < 8:
                p = self.grid[nr][nc]
                if p:
                    if p in rook_chars:
                        return True
                    break
                nr += dr
                nc += dc

        # Diagonal (Bishop / Queen)
        bishop_chars = ("B", "Q") if by_color == "w" else ("b", "q")
        for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            nr, nc = r + dr, c + dc
            while 0 <= nr < 8 and 0 <= nc < 8:
                p = self.grid[nr][nc]
                if p:
                    if p in bishop_chars:
                        return True
                    break
                nr += dr
                nc += dc

        return False

    def in_check(self, color: Optional[str] = None) -> bool:
        c = color or self.turn
        kr, kc = self.find_king(c)
        if kr < 0:
            return False
        opp = "b" if c == "w" else "w"
        return self.is_square_attacked(kr, kc, opp)

    def _pseudo_moves(self) -> List[Move]:
        moves: List[Move] = []
        color = self.turn
        opp = "b" if color == "w" else "w"

        for r in range(8):
            for c in range(8):
                p = self.grid[r][c]
                if not p or piece_color(p) != color:
                    continue
                pt = p.lower()
                from_sq = rc_to_sq(r, c)

                if pt == "p":
                    step = -1 if color == "w" else 1
                    start_r = 6 if color == "w" else 1
                    promo_r = 0 if color == "w" else 7

                    nr = r + step
                    if 0 <= nr < 8 and not self.grid[nr][c]:
                        to_sq = rc_to_sq(nr, c)
                        if nr == promo_r:
                            for pr in ("q", "r", "b", "n"):
                                moves.append(Move(from_sq, to_sq, promo=pr))
                        else:
                            moves.append(Move(from_sq, to_sq))
                            nnr = r + 2 * step
                            if r == start_r and not self.grid[nnr][c]:
                                moves.append(Move(from_sq, rc_to_sq(nnr, c)))

                    for dc in (-1, 1):
                        nc = c + dc
                        if 0 <= nr < 8 and 0 <= nc < 8:
                            target = self.grid[nr][nc]
                            to_sq = rc_to_sq(nr, nc)
                            if target and piece_color(target) == opp:
                                if nr == promo_r:
                                    for pr in ("q", "r", "b", "n"):
                                        moves.append(Move(from_sq, to_sq, promo=pr))
                                else:
                                    moves.append(Move(from_sq, to_sq))
                            elif self.ep_sq and to_sq == self.ep_sq:
                                moves.append(Move(from_sq, to_sq, is_en_passant=True))

                elif pt == "n":
                    for dr, dc in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < 8 and 0 <= nc < 8:
                            t = self.grid[nr][nc]
                            if not t or piece_color(t) == opp:
                                moves.append(Move(from_sq, rc_to_sq(nr, nc)))

                elif pt in ("b", "r", "q"):
                    dirs = []
                    if pt in ("b", "q"):
                        dirs.extend([(-1, -1), (-1, 1), (1, -1), (1, 1)])
                    if pt in ("r", "q"):
                        dirs.extend([(-1, 0), (1, 0), (0, -1), (0, 1)])
                    for dr, dc in dirs:
                        nr, nc = r + dr, c + dc
                        while 0 <= nr < 8 and 0 <= nc < 8:
                            t = self.grid[nr][nc]
                            if not t:
                                moves.append(Move(from_sq, rc_to_sq(nr, nc)))
                            else:
                                if piece_color(t) == opp:
                                    moves.append(Move(from_sq, rc_to_sq(nr, nc)))
                                break
                            nr += dr
                            nc += dc

                elif pt == "k":
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            if dr == 0 and dc == 0:
                                continue
                            nr, nc = r + dr, c + dc
                            if 0 <= nr < 8 and 0 <= nc < 8:
                                t = self.grid[nr][nc]
                                if not t or piece_color(t) == opp:
                                    moves.append(Move(from_sq, rc_to_sq(nr, nc)))

                    # Castling
                    if color == "w" and r == 7 and c == 4 and not self.in_check("w"):
                        if "K" in self.castling and not self.grid[7][5] and not self.grid[7][6] and self.grid[7][7] == "R":
                            if not self.is_square_attacked(7, 5, "b") and not self.is_square_attacked(7, 6, "b"):
                                moves.append(Move("e1", "g1", is_castle="K"))
                        if "Q" in self.castling and not self.grid[7][3] and not self.grid[7][2] and not self.grid[7][1] and self.grid[7][0] == "R":
                            if not self.is_square_attacked(7, 3, "b") and not self.is_square_attacked(7, 2, "b"):
                                moves.append(Move("e1", "c1", is_castle="Q"))
                    elif color == "b" and r == 0 and c == 4 and not self.in_check("b"):
                        if "k" in self.castling and not self.grid[0][5] and not self.grid[0][6] and self.grid[0][7] == "r":
                            if not self.is_square_attacked(0, 5, "w") and not self.is_square_attacked(0, 6, "w"):
                                moves.append(Move("e8", "g8", is_castle="k"))
                        if "q" in self.castling and not self.grid[0][3] and not self.grid[0][2] and not self.grid[0][1] and self.grid[0][0] == "r":
                            if not self.is_square_attacked(0, 3, "w") and not self.is_square_attacked(0, 2, "w"):
                                moves.append(Move("e8", "c8", is_castle="q"))

        return moves

    def apply_move(self, mv: Move) -> "Board":
        nb = self.copy()
        fr, fc = sq_to_rc(mv.from_sq)
        tr, tc = sq_to_rc(mv.to_sq)
        p = nb.grid[fr][fc]
        captured = nb.grid[tr][tc]
        pt = p.lower()
        color = nb.turn

        nb.grid[fr][fc] = ""

        # En passant capture
        if pt == "p" and (mv.is_en_passant or (self.ep_sq and mv.to_sq == self.ep_sq and fc != tc and not captured)):
            nb.grid[fr][tc] = ""
            captured = "p" if color == "w" else "P"

        # Castling rook move
        if pt == "k" and abs(tc - fc) == 2:
            if tc == 6:
                nb.grid[tr][5] = nb.grid[tr][7]
                nb.grid[tr][7] = ""
            elif tc == 2:
                nb.grid[tr][3] = nb.grid[tr][0]
                nb.grid[tr][0] = ""

        # Promotion
        if pt == "p" and (tr == 0 or tr == 7):
            promo_char = (mv.promo or "q").lower()
            p = promo_char.upper() if color == "w" else promo_char

        nb.grid[tr][tc] = p

        # Update castling rights
        new_castle = nb.castling
        if p == "K":
            new_castle = new_castle.replace("K", "").replace("Q", "")
        elif p == "k":
            new_castle = new_castle.replace("k", "").replace("q", "")
        if (fr, fc) == (7, 0) or (tr, tc) == (7, 0):
            new_castle = new_castle.replace("Q", "")
        if (fr, fc) == (7, 7) or (tr, tc) == (7, 7):
            new_castle = new_castle.replace("K", "")
        if (fr, fc) == (0, 0) or (tr, tc) == (0, 0):
            new_castle = new_castle.replace("q", "")
        if (fr, fc) == (0, 7) or (tr, tc) == (0, 7):
            new_castle = new_castle.replace("k", "")
        nb.castling = new_castle

        # Update en passant square
        if pt == "p" and abs(tr - fr) == 2:
            nb.ep_sq = rc_to_sq((fr + tr) // 2, fc)
        else:
            nb.ep_sq = None

        # Halfmove / fullmove
        if pt == "p" or captured:
            nb.halfmove = 0
        else:
            nb.halfmove += 1

        if color == "b":
            nb.fullmove += 1
        nb.turn = "b" if color == "w" else "w"
        return nb

    def legal_moves(self) -> List[Move]:
        legal: List[Move] = []
        color = self.turn
        for mv in self._pseudo_moves():
            nb = self.apply_move(mv)
            if not nb.in_check(color):
                legal.append(mv)
        return legal

    def to_san(self, mv: Move, all_legal: Optional[List[Move]] = None) -> str:
        all_legal = all_legal if all_legal is not None else self.legal_moves()
        fr, fc = sq_to_rc(mv.from_sq)
        tr, tc = sq_to_rc(mv.to_sq)
        p = self.grid[fr][fc]
        pt = p.lower()
        target = self.grid[tr][tc]
        is_ep = pt == "p" and self.ep_sq == mv.to_sq and fc != tc and not target
        is_cap = bool(target) or is_ep

        if pt == "k" and abs(tc - fc) == 2:
            san = "O-O" if tc == 6 else "O-O-O"
        elif pt == "p":
            prefix = f"{FILES[fc]}x" if is_cap else ""
            promo = f"={(mv.promo or 'q').upper()}" if (tr == 0 or tr == 7) else ""
            san = f"{prefix}{mv.to_sq}{promo}"
        else:
            same_piece_moves = [
                m for m in all_legal
                if m.to_sq == mv.to_sq and m.from_sq != mv.from_sq
                and self.grid[sq_to_rc(m.from_sq)[0]][sq_to_rc(m.from_sq)[1]] == p
            ]
            disamb = ""
            if same_piece_moves:
                same_file = any(sq_to_rc(m.from_sq)[1] == fc for m in same_piece_moves)
                same_rank = any(sq_to_rc(m.from_sq)[0] == fr for m in same_piece_moves)
                if not same_file:
                    disamb = FILES[fc]
                elif not same_rank:
                    disamb = RANKS[fr]
                else:
                    disamb = mv.from_sq
            cap_str = "x" if is_cap else ""
            san = f"{pt.upper()}{disamb}{cap_str}{mv.to_sq}"

        nb = self.apply_move(mv)
        if nb.in_check(nb.turn):
            if not nb.legal_moves():
                san += "#"
            else:
                san += "+"
        return san

    def outcome(self) -> Optional[Tuple[str, str]]:
        legal = self.legal_moves()
        if not legal:
            if self.in_check(self.turn):
                winner = "Đen" if self.turn == "w" else "Trắng"
                code = "0-1" if self.turn == "w" else "1-0"
                return code, f"{winner} thắng! (Chiếu hết)"
            return "1/2-1/2", "Hòa cờ! (Hết nước đi - Stalemate)"
        if self.halfmove >= 100:
            return "1/2-1/2", "Hòa cờ! (Luật 50 nước)"
        # Insufficient material
        pieces = [self.grid[r][c] for r in range(8) for c in range(8) if self.grid[r][c] and self.grid[r][c].lower() != "k"]
        if not pieces or (len(pieces) == 1 and pieces[0].lower() in ("b", "n")):
            return "1/2-1/2", "Hòa cờ! (Không đủ lực lượng chiếu hết)"
        return None


def evaluate_board(board: Board) -> int:
    score = 0
    for r in range(8):
        for c in range(8):
            p = board.grid[r][c]
            if not p:
                continue
            pt = p.lower()
            val = PIECE_VALUES[pt]
            idx = r * 8 + c if p.isupper() else (7 - r) * 8 + c
            val += PST_MAP[pt][idx]
            score += val if p.isupper() else -val
    return score


def _order_moves(board: Board, moves: List[Move]) -> List[Move]:
    def key(m: Move) -> int:
        fr, fc = sq_to_rc(m.from_sq)
        tr, tc = sq_to_rc(m.to_sq)
        victim = board.grid[tr][tc]
        attacker = board.grid[fr][fc]
        s = 0
        if victim:
            s += 10 * PIECE_VALUES[victim.lower()] - PIECE_VALUES[attacker.lower()]
        if m.promo:
            s += PIECE_VALUES.get(m.promo.lower(), 800)
        return s

    return sorted(moves, key=key, reverse=True)


def choose_move(
    board: Board,
    stop: Optional[threading.Event] = None,
    limit: float = 1.5,
    history: Optional[List[str]] = None,
    level: str = "easy",
) -> Optional[Move]:
    legal = board.legal_moves()
    if not legal:
        return None
    if len(legal) == 1:
        return legal[0]

    depth_map = {"easy": 1, "medium": 2, "hard": 3}
    max_depth = depth_map.get(level, 2)
    deadline = time.time() + max(0.2, limit)
    maximizing = board.turn == "w"

    ordered = _order_moves(board, legal)
    best_move = ordered[0]
    scored_moves: List[Tuple[int, Move]] = []

    def alphabeta(b: Board, depth: int, alpha: int, beta: int, is_max: bool) -> int:
        if stop is not None and stop.is_set():
            return evaluate_board(b)
        if time.time() > deadline:
            return evaluate_board(b)

        l_moves = b.legal_moves()
        if not l_moves:
            if b.in_check(b.turn):
                return (-19000 - depth) if is_max else (19000 + depth)
            return 0
        if depth <= 0:
            return evaluate_board(b)

        l_moves = _order_moves(b, l_moves)
        if is_max:
            val = -100000
            for m in l_moves:
                val = max(val, alphabeta(b.apply_move(m), depth - 1, alpha, beta, False))
                alpha = max(alpha, val)
                if beta <= alpha:
                    break
            return val
        else:
            val = 100000
            for m in l_moves:
                val = min(val, alphabeta(b.apply_move(m), depth - 1, alpha, beta, True))
                beta = min(beta, val)
                if beta <= alpha:
                    break
            return val

    for m in ordered:
        if stop is not None and stop.is_set():
            break
        nb = board.apply_move(m)
        val = alphabeta(nb, max_depth - 1, -100000, 100000, not maximizing)
        # Small jitter so games vary naturally
        jitter = random.randint(-35, 35) if level == "easy" else random.randint(-8, 8)
        scored_moves.append((val + jitter, m))

    if not scored_moves:
        return best_move

    scored_moves.sort(key=lambda x: x[0], reverse=maximizing)
    if level == "easy" and len(scored_moves) > 1 and random.random() < 0.25:
        return scored_moves[min(1, len(scored_moves) - 1)][1]
    return scored_moves[0][1]
