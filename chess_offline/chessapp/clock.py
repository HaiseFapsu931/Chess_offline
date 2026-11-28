"""Đồng hồ cờ vua (thời gian cơ bản + cộng thêm mỗi nước)."""
from __future__ import annotations

import time

from .board import BLACK, WHITE


class ChessClock:
    def __init__(self, minutes: float, increment: float = 0.0):
        base = minutes * 60.0
        self.remaining = {WHITE: base, BLACK: base}
        self.increment = float(increment)
        self.running: int | None = None
        self._last = 0.0

    def start(self, color: int) -> None:
        self.running = color
        self._last = time.monotonic()

    def update(self) -> int | None:
        """Cập nhật thời gian. Trả về màu của bên hết giờ (nếu có)."""
        if self.running is None:
            return None
        now = time.monotonic()
        self.remaining[self.running] -= now - self._last
        self._last = now
        if self.remaining[self.running] <= 0:
            self.remaining[self.running] = 0.0
            return self.running
        return None

    def press(self, mover: int) -> None:
        """`mover` vừa đi xong: cộng thêm giờ cho họ rồi chuyển đồng hồ sang đối thủ."""
        self.update()
        self.remaining[mover] += self.increment
        self.running = -mover
        self._last = time.monotonic()

    def stop(self) -> None:
        self.update()
        self.running = None

    def get(self, color: int) -> float:
        return max(0.0, self.remaining[color])

    @staticmethod
    def format(seconds: float) -> str:
        seconds = max(0.0, seconds)
        if seconds < 10:
            return f"0:{seconds:04.1f}"
        total = int(seconds)
        h, rem = divmod(total, 3600)
        m, s = divmod(rem, 60)
        if h:
            return f"{h}:{m:02d}:{s:02d}"
        return f"{m}:{s:02d}"
