"""Bàn cờ, sinh nước đi và toàn bộ luật cờ vua (thuần Python, không phụ thuộc thư viện ngoài).

Quy ước:
  * Ô cờ đánh số 0..63: 0 = a1, 1 = b1, ..., 7 = h1, 8 = a2, ..., 63 = h8.
  * Quân cờ là số nguyên có dấu: trắng dương, đen âm.  1=Tốt 2=Mã 3=Tượng 4=Xe 5=Hậu 6=Vua.
  * Nước đi là một số nguyên:  from | to << 6 | promo << 12   (promo = loại quân phong, 0 nếu không).
"""
from __future__ import annotations

import random

WHITE, BLACK = 1, -1
EMPTY, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = range(7)

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

FILES = "abcdefgh"
CHAR_TO_PIECE = {"p": PAWN, "n": KNIGHT, "b": BISHOP, "r": ROOK, "q": QUEEN, "k": KING}
PIECE_TO_CHAR = {v: k for k, v in CHAR_TO_PIECE.items()}
SAN_LETTER = {KNIGHT: "N", BISHOP: "B", ROOK: "R", QUEEN: "Q", KING: "K"}

# Quyền nhập thành (bitmask)
CASTLE_WK, CASTLE_WQ, CASTLE_BK, CASTLE_BQ = 1, 2, 4, 8


def square_name(s: int) -> str:
    return FILES[s & 7] + str((s >> 3) + 1)


def parse_square(name: str) -> int:
    return (int(name[1]) - 1) * 8 + FILES.index(name[0])


def color_index(color: int) -> int:
    """WHITE -> 0, BLACK -> 1"""
    return 0 if color == WHITE else 1


def move_from(m: int) -> int:
    return m & 63


def move_to(m: int) -> int:
    return (m >> 6) & 63


def move_promo(m: int) -> int:
    return (m >> 12) & 7


def make_move_int(frm: int, to: int, promo: int = 0) -> int:
    return frm | (to << 6) | (promo << 12)


def move_to_uci(m: int) -> str:
    s = square_name(m & 63) + square_name((m >> 6) & 63)
    p = (m >> 12) & 7
    if p:
        s += PIECE_TO_CHAR[p]
    return s


# --------------------------------------------------------------------------- #
# Bảng tính sẵn
# --------------------------------------------------------------------------- #
_KNIGHT_D = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
_KING_D = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
_ROOK_D = [(1, 0), (-1, 0), (0, 1), (0, -1)]
_BISHOP_D = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


def _on(f: int, r: int) -> bool:
    return 0 <= f < 8 and 0 <= r < 8


KNIGHT_MOVES: list[list[int]] = []
KING_MOVES: list[list[int]] = []
ROOK_RAYS: list[list[list[int]]] = []
BISHOP_RAYS: list[list[list[int]]] = []
PAWN_ATTACKS: list[list[list[int]]] = [[], []]  # [0]=trắng, [1]=đen


def _build_rays(f: int, r: int, dirs) -> list[list[int]]:
    rays = []
    for df, dr in dirs:
        ray = []
        nf, nr = f + df, r + dr
        while _on(nf, nr):
            ray.append(nr * 8 + nf)
            nf += df
            nr += dr
        if ray:
            rays.append(ray)
    return rays


for _s in range(64):
    _f, _r = _s & 7, _s >> 3
    KNIGHT_MOVES.append([(_r + dr) * 8 + _f + df for df, dr in _KNIGHT_D if _on(_f + df, _r + dr)])
    KING_MOVES.append([(_r + dr) * 8 + _f + df for df, dr in _KING_D if _on(_f + df, _r + dr)])
    ROOK_RAYS.append(_build_rays(_f, _r, _ROOK_D))
    BISHOP_RAYS.append(_build_rays(_f, _r, _BISHOP_D))
    PAWN_ATTACKS[0].append([(_r + 1) * 8 + _f + df for df in (-1, 1) if _on(_f + df, _r + 1)])
    PAWN_ATTACKS[1].append([(_r - 1) * 8 + _f + df for df in (-1, 1) if _on(_f + df, _r - 1)])

# Khi một nước đi xuất phát/đến ô này thì quyền nhập thành bị mất tương ứng
CASTLE_MASK = [15] * 64
CASTLE_MASK[4] = 15 & ~(CASTLE_WK | CASTLE_WQ)
CASTLE_MASK[0] = 15 & ~CASTLE_WQ
CASTLE_MASK[7] = 15 & ~CASTLE_WK
CASTLE_MASK[60] = 15 & ~(CASTLE_BK | CASTLE_BQ)
CASTLE_MASK[56] = 15 & ~CASTLE_BQ
CASTLE_MASK[63] = 15 & ~CASTLE_BK

# Zobrist hashing
_rng = random.Random(20240601)
ZOB_PIECE = [[_rng.getrandbits(64) for _ in range(64)] for _ in range(13)]  # index = piece + 6
ZOB_SIDE = _rng.getrandbits(64)
ZOB_CASTLE = [_rng.getrandbits(64) for _ in range(16)]
ZOB_EP = [_rng.getrandbits(64) for _ in range(8)]


class Board:
    def __init__(self, fen: str = START_FEN):
        self.set_fen(fen)

    # ------------------------------------------------------------------ FEN
    def set_fen(self, fen: str) -> None:
        parts = fen.split()
        self.squares = [0] * 64
        for i, row in enumerate(parts[0].split("/")):
            r, f = 7 - i, 0
            for ch in row:
                if ch.isdigit():
                    f += int(ch)
                else:
                    color = WHITE if ch.isupper() else BLACK
                    self.squares[r * 8 + f] = CHAR_TO_PIECE[ch.lower()] * color
                    f += 1
        self.turn = WHITE if parts[1] == "w" else BLACK
        self.castling = 0
        if len(parts) > 2:
            for ch in parts[2]:
                self.castling |= {"K": 1, "Q": 2, "k": 4, "q": 8}.get(ch, 0)
        self.ep = -1
        if len(parts) > 3 and parts[3] != "-":
            self.ep = parse_square(parts[3])
        self.halfmove = int(parts[4]) if len(parts) > 4 else 0
        self.fullmove = int(parts[5]) if len(parts) > 5 else 1
        self.king_pos = [0, 0]
        for s, p in enumerate(self.squares):
            if p == KING:
                self.king_pos[0] = s
            elif p == -KING:
                self.king_pos[1] = s
        self.key = self._compute_key()
        self.stack: list = []
        self.null_stack: list = []
        self.key_history = [self.key]

    def get_fen(self) -> str:
        rows = []
        for r in range(7, -1, -1):
            row, empty = "", 0
            for f in range(8):
                p = self.squares[r * 8 + f]
                if p == 0:
                    empty += 1
                else:
                    if empty:
                        row += str(empty)
                        empty = 0
                    ch = PIECE_TO_CHAR[abs(p)]
                    row += ch.upper() if p > 0 else ch
            if empty:
                row += str(empty)
            rows.append(row)
        castle = "".join(c for b, c in ((1, "K"), (2, "Q"), (4, "k"), (8, "q")) if self.castling & b) or "-"
        ep = square_name(self.ep) if self.ep != -1 else "-"
        return f"{'/'.join(rows)} {'w' if self.turn == WHITE else 'b'} {castle} {ep} {self.halfmove} {self.fullmove}"

    def _compute_key(self) -> int:
        key = 0
        for s, p in enumerate(self.squares):
            if p:
                key ^= ZOB_PIECE[p + 6][s]
        if self.turn == BLACK:
            key ^= ZOB_SIDE
        key ^= ZOB_CASTLE[self.castling]
        if self.ep != -1:
            key ^= ZOB_EP[self.ep & 7]
        return key

    def copy(self) -> "Board":
        """Bản sao dùng cho engine (không mang theo ngăn xếp undo, nhưng giữ lịch sử lặp thế cờ)."""
        b = Board.__new__(Board)
        b.squares = self.squares[:]
        b.turn = self.turn
        b.castling = self.castling
        b.ep = self.ep
        b.halfmove = self.halfmove
        b.fullmove = self.fullmove
        b.king_pos = self.king_pos[:]
        b.key = self.key
        b.stack = []
        b.null_stack = []
        b.key_history = self.key_history[:]
        return b

    # -------------------------------------------------------------- tấn công
    def is_attacked(self, s: int, by: int) -> bool:
        """Ô `s` có bị phe `by` tấn công không?"""
        sqs = self.squares
        pawn = PAWN * by
        for t in PAWN_ATTACKS[1 if by == WHITE else 0][s]:
            if sqs[t] == pawn:
                return True
        knight = KNIGHT * by
        for t in KNIGHT_MOVES[s]:
            if sqs[t] == knight:
                return True
        king = KING * by
        for t in KING_MOVES[s]:
            if sqs[t] == king:
                return True
        rook, queen, bishop = ROOK * by, QUEEN * by, BISHOP * by
        for ray in ROOK_RAYS[s]:
            for t in ray:
                p = sqs[t]
                if p:
                    if p == rook or p == queen:
                        return True
                    break
        for ray in BISHOP_RAYS[s]:
            for t in ray:
                p = sqs[t]
                if p:
                    if p == bishop or p == queen:
                        return True
                    break
        return False

    def in_check(self) -> bool:
        return self.is_attacked(self.king_pos[0 if self.turn == WHITE else 1], -self.turn)

    def last_mover_in_check(self) -> bool:
        """Sau make_move: bên vừa đi có để Vua bị chiếu không (nước đi phạm luật)?"""
        mover = -self.turn
        return self.is_attacked(self.king_pos[0 if mover == WHITE else 1], self.turn)

    # ---------------------------------------------------------- sinh nước đi
    def pseudo_moves(self, captures_only: bool = False) -> list[int]:
        moves: list[int] = []
        append = moves.append
        sqs = self.squares
        color = self.turn
        ci = 0 if color == WHITE else 1
        ep = self.ep
        promo_rank = 7 if color == WHITE else 0
        start_rank = 1 if color == WHITE else 6
        step = 8 * color

        for s in range(64):
            p = sqs[s]
            if p * color <= 0:
                continue
            t = p if p > 0 else -p

            if t == PAWN:
                fwd = s + step
                if sqs[fwd] == 0:
                    if (fwd >> 3) == promo_rank:
                        base = s | (fwd << 6)
                        append(base | (QUEEN << 12))
                        append(base | (KNIGHT << 12))
                        append(base | (ROOK << 12))
                        append(base | (BISHOP << 12))
                    elif not captures_only:
                        append(s | (fwd << 6))
                        if (s >> 3) == start_rank and sqs[fwd + step] == 0:
                            append(s | ((fwd + step) << 6))
                for tgt in PAWN_ATTACKS[ci][s]:
                    tp = sqs[tgt]
                    if tp * color < 0:
                        if (tgt >> 3) == promo_rank:
                            base = s | (tgt << 6)
                            append(base | (QUEEN << 12))
                            append(base | (KNIGHT << 12))
                            append(base | (ROOK << 12))
                            append(base | (BISHOP << 12))
                        else:
                            append(s | (tgt << 6))
                    elif tgt == ep and tp == 0:
                        append(s | (tgt << 6))

            elif t == KNIGHT:
                for tgt in KNIGHT_MOVES[s]:
                    tp = sqs[tgt]
                    if tp * color < 0 or (tp == 0 and not captures_only):
                        append(s | (tgt << 6))

            elif t == KING:
                for tgt in KING_MOVES[s]:
                    tp = sqs[tgt]
                    if tp * color < 0 or (tp == 0 and not captures_only):
                        append(s | (tgt << 6))

            else:
                if t == BISHOP:
                    rays = BISHOP_RAYS[s]
                elif t == ROOK:
                    rays = ROOK_RAYS[s]
                else:
                    rays = ROOK_RAYS[s] + BISHOP_RAYS[s]
                for ray in rays:
                    for tgt in ray:
                        tp = sqs[tgt]
                        if tp == 0:
                            if not captures_only:
                                append(s | (tgt << 6))
                        else:
                            if tp * color < 0:
                                append(s | (tgt << 6))
                            break

        # Nhập thành
        if not captures_only and self.castling:
            if color == WHITE:
                if self.castling & CASTLE_WK and sqs[5] == 0 and sqs[6] == 0:
                    if not self.is_attacked(4, BLACK) and not self.is_attacked(5, BLACK):
                        append(4 | (6 << 6))
                if self.castling & CASTLE_WQ and sqs[3] == 0 and sqs[2] == 0 and sqs[1] == 0:
                    if not self.is_attacked(4, BLACK) and not self.is_attacked(3, BLACK):
                        append(4 | (2 << 6))
            else:
                if self.castling & CASTLE_BK and sqs[61] == 0 and sqs[62] == 0:
                    if not self.is_attacked(60, WHITE) and not self.is_attacked(61, WHITE):
                        append(60 | (62 << 6))
                if self.castling & CASTLE_BQ and sqs[59] == 0 and sqs[58] == 0 and sqs[57] == 0:
                    if not self.is_attacked(60, WHITE) and not self.is_attacked(59, WHITE):
                        append(60 | (58 << 6))
        return moves

    def legal_moves(self) -> list[int]:
        out = []
        for m in self.pseudo_moves():
            self.make_move(m)
            if not self.last_mover_in_check():
                out.append(m)
            self.unmake_move()
        return out

    # ------------------------------------------------------- thực hiện / hoàn tác
    def make_move(self, move: int) -> None:
        frm = move & 63
        to = (move >> 6) & 63
        promo = (move >> 12) & 7
        sqs = self.squares
        piece = sqs[frm]
        captured = sqs[to]
        color = self.turn
        ptype = piece if piece > 0 else -piece
        ci = 0 if color == WHITE else 1

        self.stack.append((move, captured, self.castling, self.ep, self.halfmove, self.key))

        key = self.key
        ep_old = self.ep
        if ep_old != -1:
            key ^= ZOB_EP[ep_old & 7]
        self.ep = -1

        key ^= ZOB_PIECE[piece + 6][frm]
        sqs[frm] = 0
        if captured:
            key ^= ZOB_PIECE[captured + 6][to]
            self.halfmove = 0
        else:
            self.halfmove += 1

        placed = piece
        if ptype == PAWN:
            self.halfmove = 0
            if to == ep_old and captured == 0 and (frm & 7) != (to & 7):
                cap_sq = to - 8 * color
                cp = sqs[cap_sq]
                key ^= ZOB_PIECE[cp + 6][cap_sq]
                sqs[cap_sq] = 0
            elif to - frm == 16 * color:
                self.ep = (frm + to) >> 1
                key ^= ZOB_EP[self.ep & 7]
            if promo:
                placed = promo * color
        elif ptype == KING:
            self.king_pos[ci] = to
            if to - frm == 2:  # nhập thành cánh vua
                rook = ROOK * color
                key ^= ZOB_PIECE[rook + 6][to + 1] ^ ZOB_PIECE[rook + 6][to - 1]
                sqs[to + 1] = 0
                sqs[to - 1] = rook
            elif frm - to == 2:  # nhập thành cánh hậu
                rook = ROOK * color
                key ^= ZOB_PIECE[rook + 6][to - 2] ^ ZOB_PIECE[rook + 6][to + 1]
                sqs[to - 2] = 0
                sqs[to + 1] = rook

        sqs[to] = placed
        key ^= ZOB_PIECE[placed + 6][to]

        old_c = self.castling
        new_c = old_c & CASTLE_MASK[frm] & CASTLE_MASK[to]
        if new_c != old_c:
            key ^= ZOB_CASTLE[old_c] ^ ZOB_CASTLE[new_c]
            self.castling = new_c

        key ^= ZOB_SIDE
        self.key = key
        self.turn = -color
        if color == BLACK:
            self.fullmove += 1
        self.key_history.append(key)

    def unmake_move(self) -> None:
        move, captured, castling, ep, halfmove, key = self.stack.pop()
        self.key_history.pop()
        self.turn = -self.turn
        color = self.turn
        frm = move & 63
        to = (move >> 6) & 63
        promo = (move >> 12) & 7
        sqs = self.squares

        piece = PAWN * color if promo else sqs[to]
        sqs[frm] = piece
        sqs[to] = captured
        ptype = piece if piece > 0 else -piece

        if ptype == PAWN:
            if to == ep and captured == 0 and (frm & 7) != (to & 7):
                sqs[to - 8 * color] = -PAWN * color
        elif ptype == KING:
            self.king_pos[0 if color == WHITE else 1] = frm
            if to - frm == 2:
                sqs[to + 1] = ROOK * color
                sqs[to - 1] = 0
            elif frm - to == 2:
                sqs[to - 2] = ROOK * color
                sqs[to + 1] = 0

        self.castling = castling
        self.ep = ep
        self.halfmove = halfmove
        self.key = key
        if color == BLACK:
            self.fullmove -= 1

    def make_null(self) -> None:
        self.null_stack.append((self.ep, self.key, self.halfmove))
        if self.ep != -1:
            self.key ^= ZOB_EP[self.ep & 7]
        self.ep = -1
        self.key ^= ZOB_SIDE
        self.turn = -self.turn
        self.halfmove += 1
        self.key_history.append(self.key)

    def unmake_null(self) -> None:
        self.ep, self.key, self.halfmove = self.null_stack.pop()
        self.turn = -self.turn
        self.key_history.pop()

    # --------------------------------------------------------- trạng thái ván
    def repetition_count(self) -> int:
        """Số lần thế cờ hiện tại đã xuất hiện TRƯỚC ĐÓ (cùng bên đi, từ nước không thể đảo ngược gần nhất)."""
        hist = self.key_history
        key = self.key
        lim = max(0, len(hist) - 1 - self.halfmove)
        n = 0
        for i in range(len(hist) - 3, lim - 1, -2):
            if hist[i] == key:
                n += 1
        return n

    def has_non_pawn_material(self, color: int) -> bool:
        for p in self.squares:
            if p * color > 0 and abs(p) not in (PAWN, KING):
                return True
        return False

    def insufficient_material(self) -> bool:
        minors = []
        for s, p in enumerate(self.squares):
            t = abs(p)
            if t in (PAWN, ROOK, QUEEN):
                return False
            if t in (KNIGHT, BISHOP):
                minors.append((t, s))
        if len(minors) <= 1:
            return True
        if all(t == BISHOP for t, _ in minors):
            shades = {((s >> 3) + (s & 7)) & 1 for _, s in minors}
            return len(shades) == 1
        return False

    # ---------------------------------------------------------- ký hiệu nước đi
    def san(self, move: int) -> str:
        """Ký hiệu đại số chuẩn (SAN) của một nước đi hợp lệ trong thế cờ hiện tại."""
        frm, to, promo = move & 63, (move >> 6) & 63, (move >> 12) & 7
        sqs = self.squares
        piece = sqs[frm]
        t = abs(piece)
        if t == KING and abs(to - frm) == 2:
            s = "O-O" if to > frm else "O-O-O"
        else:
            capture = sqs[to] != 0 or (t == PAWN and (frm & 7) != (to & 7))
            if t == PAWN:
                s = (FILES[frm & 7] + "x" if capture else "") + square_name(to)
                if promo:
                    s += "=" + SAN_LETTER[promo]
            else:
                s = SAN_LETTER[t]
                others = [
                    m for m in self.legal_moves()
                    if m != move and ((m >> 6) & 63) == to and (m & 63) != frm and abs(sqs[m & 63]) == t
                ]
                if others:
                    same_file = any((m & 7) == (frm & 7) for m in others)
                    same_rank = any(((m & 63) >> 3) == (frm >> 3) for m in others)
                    if not same_file:
                        s += FILES[frm & 7]
                    elif not same_rank:
                        s += str((frm >> 3) + 1)
                    else:
                        s += square_name(frm)
                if capture:
                    s += "x"
                s += square_name(to)
        self.make_move(move)
        if self.in_check():
            s += "#" if not self.legal_moves() else "+"
        self.unmake_move()
        return s

    def parse_uci(self, text: str) -> int | None:
        for m in self.legal_moves():
            if move_to_uci(m) == text:
                return m
        return None

    def __str__(self) -> str:
        rows = []
        for r in range(7, -1, -1):
            row = []
            for f in range(8):
                p = self.squares[r * 8 + f]
                ch = PIECE_TO_CHAR[abs(p)] if p else "."
                row.append(ch.upper() if p > 0 else ch)
            rows.append(f"{r + 1} " + " ".join(row))
        rows.append("  a b c d e f g h")
        return "\n".join(rows)
