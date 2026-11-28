"""Widget bàn cờ vẽ bằng tkinter Canvas: kéo-thả hoặc click-click, đánh dấu nước đi hợp lệ."""
from __future__ import annotations

import sys
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

from ..board import BISHOP, KING, KNIGHT, PAWN, QUEEN, ROOK
from ..constants import UI_BG, Theme

# Ký tự quân cờ (dùng kiểu "đặc" cho cả hai màu, rồi tô màu + viền)
GLYPHS = {
    # Chỉ macOS cần \uFE0E (ép hiển thị dạng chữ thay vì emoji); thêm vào Windows/Linux sẽ làm quân tốt bị lệch
    PAWN: "\u265F\uFE0E" if sys.platform == "darwin" else "\u265F",
    KNIGHT: "\u265E",
    BISHOP: "\u265D",
    ROOK: "\u265C",
    QUEEN: "\u265B",
    KING: "\u265A",
}

# Tinh chỉnh vị trí từng loại quân nếu font của bạn vẽ lệch: (dx, dy) tính theo tỉ lệ kích thước ô.
# Ví dụ tốt bị thấp quá thì đặt PAWN: (0, -0.03). Số dương = dịch sang phải / xuống dưới.
PIECE_OFFSET = {
    PAWN: (0.0, 0.0),
    KNIGHT: (0.0, 0.0),
    BISHOP: (0.0, 0.0),
    ROOK: (0.0, 0.0),
    QUEEN: (0.0, 0.0),
    KING: (0.0, 0.0),
}

_FONT_CANDIDATES = [
    "Segoe UI Symbol", "Apple Symbols", "DejaVu Sans", "Noto Sans Symbols2",
    "Noto Sans Symbols", "Arial Unicode MS", "FreeSerif", "Symbola", "Menlo",
]


def pick_piece_font(root: tk.Misc) -> str:
    available = set(tkfont.families(root))
    for name in _FONT_CANDIDATES:
        if name in available:
            return name
    return "TkDefaultFont"


class BoardView(tk.Canvas):
    def __init__(
        self,
        master,
        theme: Theme,
        on_move: Callable[[int, int], bool],
        can_select: Callable[[int], bool],
        targets_for: Callable[[int], list[int]],
        **kw,
    ):
        super().__init__(master, highlightthickness=0, bg=UI_BG, **kw)
        self.theme = theme
        self.on_move = on_move
        self.can_select = can_select
        self.targets_for = targets_for

        self.font_name = pick_piece_font(self)
        self.squares: list[int] = [0] * 64
        self.flipped = False
        self.last_move: tuple[int, int] | None = None
        self.check_sq: int | None = None
        self.hint_move: tuple[int, int] | None = None
        self.selected: int | None = None
        self.targets: list[int] = []
        self.interactive = True

        self.sq_size = 60
        self.ox = 0
        self.oy = 0
        self._drag_sq: int | None = None
        self._drag_xy = (0, 0)
        self._drag_moved = False

        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_motion)
        self.bind("<ButtonRelease-1>", self._on_release)

    # ---------------------------------------------------------- cập nhật dữ liệu
    def set_position(
        self,
        squares: list[int],
        last_move: tuple[int, int] | None,
        check_sq: int | None,
    ) -> None:
        self.squares = list(squares)
        self.last_move = last_move
        self.check_sq = check_sq
        self.clear_selection()
        self.redraw()

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.redraw()

    def set_flipped(self, flipped: bool) -> None:
        self.flipped = flipped
        self.redraw()

    def set_hint(self, move: tuple[int, int] | None) -> None:
        self.hint_move = move
        self.redraw()

    def clear_selection(self) -> None:
        self.selected = None
        self.targets = []
        self._drag_sq = None
        self.delete("drag")

    # --------------------------------------------------------------- toạ độ
    def _sq_origin(self, sq: int) -> tuple[int, int]:
        f, r = sq & 7, sq >> 3
        col = 7 - f if self.flipped else f
        row = r if self.flipped else 7 - r
        return self.ox + col * self.sq_size, self.oy + row * self.sq_size

    def _sq_center(self, sq: int) -> tuple[float, float]:
        x, y = self._sq_origin(sq)
        return x + self.sq_size / 2, y + self.sq_size / 2

    def _square_at(self, x: int, y: int) -> int | None:
        s = self.sq_size
        col = (x - self.ox) // s
        row = (y - self.oy) // s
        if not (0 <= col < 8 and 0 <= row < 8):
            return None
        f = 7 - col if self.flipped else col
        r = row if self.flipped else 7 - row
        return r * 8 + f

    # ----------------------------------------------------------------- vẽ
    def redraw(self) -> None:
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 50 or h < 50:
            return
        s = max(24, min(w, h) // 8)
        self.sq_size = s
        self.ox = (w - 8 * s) // 2
        self.oy = (h - 8 * s) // 2
        th = self.theme
        label_font = (self.font_name if self.font_name != "TkDefaultFont" else "Helvetica", -max(9, s // 6), "bold")

        for sq in range(64):
            f, r = sq & 7, sq >> 3
            light = (f + r) % 2 == 1
            color = th.light if light else th.dark
            if self.last_move and sq in self.last_move:
                color = th.last_move
            if sq == self.selected:
                color = th.selected
            if sq == self.check_sq:
                color = th.check
            x, y = self._sq_origin(sq)
            self.create_rectangle(x, y, x + s, y + s, fill=color, outline=color)

        # Toạ độ a-h, 1-8
        for sq in range(64):
            f, r = sq & 7, sq >> 3
            col = 7 - f if self.flipped else f
            row = r if self.flipped else 7 - r
            light = (f + r) % 2 == 1
            tcolor = th.dark if light else th.light
            x, y = self._sq_origin(sq)
            if row == 7:
                self.create_text(x + s - 4, y + s - 3, text="abcdefgh"[f], anchor="se", fill=tcolor, font=label_font)
            if col == 0:
                self.create_text(x + 3, y + 2, text=str(r + 1), anchor="nw", fill=tcolor, font=label_font)

        # Gợi ý nước đi
        if self.hint_move:
            self._draw_hint(*self.hint_move)

        # Quân cờ
        for sq in range(64):
            p = self.squares[sq]
            if p and sq != self._drag_sq:
                cx, cy = self._sq_center(sq)
                self._draw_piece(cx, cy, p, "piece")

        # Nước đi hợp lệ
        for t in self.targets:
            cx, cy = self._sq_center(t)
            if self.squares[t]:
                r = s * 0.46
                self.create_oval(cx - r, cy - r, cx + r, cy + r, outline=th.dot, width=max(3, s // 12))
            else:
                r = s * 0.16
                self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=th.dot, outline=th.dot)

        if self._drag_sq is not None:
            x, y = self._drag_xy
            self._draw_piece(x, y, self.squares[self._drag_sq], "drag")

    def _draw_hint(self, frm: int, to: int) -> None:
        th = self.theme
        s = self.sq_size
        for sq in (frm, to):
            x, y = self._sq_origin(sq)
            self.create_rectangle(x + 2, y + 2, x + s - 2, y + s - 2, outline=th.hint, width=max(3, s // 14))
        x1, y1 = self._sq_center(frm)
        x2, y2 = self._sq_center(to)
        self.create_line(
            x1, y1, x2, y2, fill=th.hint, width=max(4, s // 9), arrow=tk.LAST,
            arrowshape=(s * 0.28, s * 0.32, s * 0.16), capstyle=tk.ROUND,
        )

    def _draw_piece(self, cx: float, cy: float, piece: int, tag: str) -> None:
        white = piece > 0
        glyph = GLYPHS[abs(piece)]
        odx, ody = PIECE_OFFSET[abs(piece)]
        cx += odx * self.sq_size
        cy += ody * self.sq_size
        size = int(self.sq_size * 0.70)
        font = (self.font_name, -size)
        fill = "#FFFFFF" if white else "#1B1B1B"
        outline = "#1B1B1B" if white else "#F2F2F2"
        o = max(1, self.sq_size // 36)
        for dx, dy in ((-o, -o), (o, -o), (-o, o), (o, o), (0, o), (0, -o)):
            self.create_text(cx + dx, cy + dy, text=glyph, font=font, fill=outline, tags=tag)
        self.create_text(cx, cy, text=glyph, font=font, fill=fill, tags=tag)

    # --------------------------------------------------------- xử lý chuột
    def _on_press(self, e) -> None:
        if not self.interactive:
            return
        sq = self._square_at(e.x, e.y)
        if sq is None:
            return
        if self.selected is not None and sq in self.targets:
            self._attempt(self.selected, sq)
            return
        if self.can_select(sq):
            self.selected = sq
            self.targets = self.targets_for(sq)
            self._drag_sq = sq
            self._drag_xy = (e.x, e.y)
            self._drag_moved = False
            self.redraw()
        else:
            self.clear_selection()
            self.redraw()

    def _on_motion(self, e) -> None:
        if self._drag_sq is None:
            return
        dx, dy = e.x - self._drag_xy[0], e.y - self._drag_xy[1]
        if abs(dx) + abs(dy) > 3:
            self._drag_moved = True
        self._drag_xy = (e.x, e.y)
        self.move("drag", dx, dy)

    def _on_release(self, e) -> None:
        if self._drag_sq is None:
            return
        src = self._drag_sq
        moved = self._drag_moved
        self._drag_sq = None
        self.delete("drag")
        dst = self._square_at(e.x, e.y)
        if dst is not None and dst != src and dst in self.targets:
            self._attempt(src, dst)
        else:
            if moved and dst != src:
                self.clear_selection()
            self.redraw()

    def _attempt(self, frm: int, to: int) -> None:
        self.clear_selection()
        self.redraw()
        if not self.on_move(frm, to):
            self.redraw()
