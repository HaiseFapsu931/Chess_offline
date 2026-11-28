"""Điều khiển một ván cờ: bàn cờ, lịch sử nước đi, đồng hồ, kết quả. Không phụ thuộc giao diện."""
from __future__ import annotations

import datetime

from .board import (
    BISHOP, BLACK, KNIGHT, PAWN, QUEEN, ROOK, START_FEN, WHITE, Board, make_move_int, move_to_uci,
)
from .clock import ChessClock
from .constants import Level


class Game:
    def __init__(
        self,
        human_color: int,
        level: Level,
        time_control: tuple[float, float] | None = None,
    ):
        """
        human_color: WHITE / BLACK
        time_control: None = freeplay (không giới hạn), hoặc (số phút, giây cộng thêm mỗi nước)
        """
        self.human_color = human_color
        self.level = level
        self.time_control = time_control
        self.board = Board(START_FEN)
        self.san_moves: list[str] = []
        self.uci_moves: list[str] = []
        self.move_ints: list[int] = []
        self.result: str | None = None   # "1-0", "0-1", "1/2-1/2"
        self.reason: str = ""
        self.date = datetime.date.today()
        self.clock: ChessClock | None = ChessClock(*time_control) if time_control else None
        self.started = False

    # ------------------------------------------------------------ thuộc tính
    @property
    def bot_color(self) -> int:
        return -self.human_color

    @property
    def turn(self) -> int:
        return self.board.turn

    @property
    def over(self) -> bool:
        return self.result is not None

    @property
    def is_timed(self) -> bool:
        return self.clock is not None

    @property
    def human_to_move(self) -> bool:
        return not self.over and self.board.turn == self.human_color

    def start_clock(self) -> None:
        if self.clock and not self.started and not self.over:
            self.started = True
            self.clock.start(self.board.turn)

    # -------------------------------------------------------------- nước đi
    def legal_moves(self) -> list[int]:
        return self.board.legal_moves()

    def legal_targets(self, frm: int) -> list[int]:
        return [(m >> 6) & 63 for m in self.legal_moves() if (m & 63) == frm]

    def find_move(self, frm: int, to: int, promo: int = 0) -> int | None:
        for m in self.legal_moves():
            if (m & 63) == frm and ((m >> 6) & 63) == to and ((m >> 12) & 7) == promo:
                return m
        return None

    def needs_promotion(self, frm: int, to: int) -> bool:
        piece = self.board.squares[frm]
        if abs(piece) != PAWN:
            return False
        rank = to >> 3
        return (piece > 0 and rank == 7) or (piece < 0 and rank == 0)

    def push(self, move: int) -> None:
        """Thực hiện một nước đi (đã được xác nhận hợp lệ) và cập nhật trạng thái ván."""
        if self.over:
            return
        mover = self.board.turn
        self.san_moves.append(self.board.san(move))
        self.uci_moves.append(move_to_uci(move))
        self.move_ints.append(move)
        self.board.make_move(move)
        if self.clock and self.started:
            self.clock.press(mover)
        self._check_end()

    def undo(self, plies: int = 1) -> int:
        """Hoàn tác tối đa `plies` nửa nước. Trả về số nửa nước đã hoàn tác. (Chỉ dùng ở chế độ freeplay.)"""
        n = 0
        while n < plies and self.move_ints:
            self.board.unmake_move()
            self.san_moves.pop()
            self.uci_moves.pop()
            self.move_ints.pop()
            n += 1
        if n:
            self.result = None
            self.reason = ""
        return n

    # ------------------------------------------------------------ kết thúc ván
    def _check_end(self) -> None:
        b = self.board
        if not b.legal_moves():
            if b.in_check():
                self._finish("0-1" if b.turn == WHITE else "1-0", "Chiếu hết")
            else:
                self._finish("1/2-1/2", "Hết nước đi (hòa cờ - stalemate)")
        elif b.insufficient_material():
            self._finish("1/2-1/2", "Không đủ quân để chiếu hết")
        elif b.repetition_count() >= 2:
            self._finish("1/2-1/2", "Lặp lại thế cờ 3 lần")
        elif b.halfmove >= 100:
            self._finish("1/2-1/2", "Luật 50 nước")

    def _finish(self, result: str, reason: str) -> None:
        self.result = result
        self.reason = reason
        if self.clock:
            self.clock.stop()

    def resign(self, color: int) -> None:
        if self.over:
            return
        self._finish("0-1" if color == WHITE else "1-0", "Đầu hàng")

    def tick(self) -> bool:
        """Gọi định kỳ để kiểm tra hết giờ. Trả về True nếu ván vừa kết thúc vì hết giờ."""
        if not self.clock or self.over or not self.started:
            return False
        flagged = self.clock.update()
        if flagged is not None:
            self._finish("0-1" if flagged == WHITE else "1-0", "Hết giờ")
            return True
        return False

    # ------------------------------------------------------------ hiển thị
    def result_text(self, human_name: str = "Bạn") -> str:
        if not self.result:
            return ""
        if self.result == "1/2-1/2":
            head = "Hòa"
        else:
            white_won = self.result == "1-0"
            head = f"{human_name} thắng!" if white_won == (self.human_color == WHITE) else "Bot thắng!"
        return f"{head}  ({self.reason})"

    def captured(self) -> tuple[list[int], list[int]]:
        """(quân trắng đã bị ăn, quân đen đã bị ăn) dưới dạng danh sách loại quân, sắp theo giá trị giảm dần."""
        start = {PAWN: 8, KNIGHT: 2, BISHOP: 2, ROOK: 2, QUEEN: 1}
        have = {WHITE: dict.fromkeys(start, 0), BLACK: dict.fromkeys(start, 0)}
        for p in self.board.squares:
            t = abs(p)
            if t in start:
                have[WHITE if p > 0 else BLACK][t] += 1
        out = {}
        for color in (WHITE, BLACK):
            lost: list[int] = []
            for t in (QUEEN, ROOK, BISHOP, KNIGHT, PAWN):
                missing = start[t] - have[color][t]
                lost += [t] * max(0, missing)
            out[color] = lost
        return out[WHITE], out[BLACK]

    def material_diff(self) -> int:
        """Chênh lệch vật chất (trắng - đen) theo điểm quân cổ điển."""
        val = {PAWN: 1, KNIGHT: 3, BISHOP: 3, ROOK: 5, QUEEN: 9}
        total = 0
        for p in self.board.squares:
            t = abs(p)
            if t in val:
                total += val[t] if p > 0 else -val[t]
        return total

    def promotion_move(self, frm: int, to: int, promo: int) -> int:
        return make_move_int(frm, to, promo)
