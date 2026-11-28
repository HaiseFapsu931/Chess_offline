"""Hằng số dùng chung: cấp độ bot, giao diện màu, mốc thời gian."""
from __future__ import annotations

from dataclasses import dataclass

APP_NAME = "Chess Offline"
APP_VERSION = "1.0"


@dataclass(frozen=True)
class Level:
    key: str
    name: str          # tên hiển thị
    elo: int           # Elo ước lượng
    depth: int         # độ sâu tìm kiếm tối đa
    move_time: float   # thời gian suy nghĩ tối đa mỗi nước (giây)
    noise: float       # độ nhiễu điểm (centipawn) -> bot đôi khi chọn nước kém hơn
    blunder: float     # xác suất đi một nước hoàn toàn ngẫu nhiên
    book_plies: int    # số nước (nửa nước) tối đa dùng sách khai cuộc
    quiescence: bool   # có tìm kiếm yên tĩnh (nhìn các nước ăn quân) hay không
    root_scoring: bool  # True: chấm điểm từng nước ở gốc (cho bot yếu); False: tìm kiếm alpha-beta đầy đủ

    @property
    def label(self) -> str:
        return f"{self.name} (~{self.elo} Elo)"


LEVELS: list[Level] = [
    Level("beginner", "Tân thủ", 500, 1, 0.5, 260, 0.30, 0, False, True),
    Level("easy", "Dễ", 800, 2, 1.0, 130, 0.12, 0, False, True),
    Level("medium", "Vừa", 1200, 3, 3.0, 70, 0.04, 6, True, True),
    Level("hard", "Khó", 1600, 4, 4.0, 0, 0.0, 8, True, False),
    Level("expert", "Rất khó", 2000, 12, 9.0, 0, 0.0, 12, True, False),
]


def get_level(key: str) -> Level:
    for lv in LEVELS:
        if lv.key == key:
            return lv
    return LEVELS[2]


# Mốc thời gian: (nhãn, phút, giây cộng thêm mỗi nước)
TIME_PRESETS = [
    ("1 phút", 1, 0),
    ("3 phút", 3, 0),
    ("3 phút + 2 giây", 3, 2),
    ("5 phút", 5, 0),
    ("10 phút", 10, 0),
    ("10 phút + 5 giây", 10, 5),
    ("15 phút + 10 giây", 15, 10),
    ("30 phút", 30, 0),
]


@dataclass(frozen=True)
class Theme:
    name: str
    light: str
    dark: str
    selected: str
    last_move: str
    check: str
    hint: str
    dot: str


THEMES: dict[str, Theme] = {
    "Xanh lá": Theme("Xanh lá", "#EEEED2", "#769656", "#F6F669", "#CDD26A", "#E8575A", "#5B9BD5", "#4B7399"),
    "Gỗ nâu": Theme("Gỗ nâu", "#F0D9B5", "#B58863", "#F7EC74", "#DAC34B", "#E8575A", "#5B9BD5", "#6B4A2F"),
    "Xanh dương": Theme("Xanh dương", "#DEE3E6", "#8CA2AD", "#F4F27A", "#BACA44", "#E8575A", "#E7A33E", "#3F5A6B"),
    "Tím": Theme("Tím", "#EDE7F6", "#9575CD", "#FFF59D", "#D4C4EE", "#E8575A", "#4DB6AC", "#5E3F99"),
}

# Màu giao diện chung (tông tối)
UI_BG = "#262421"
UI_PANEL = "#302E2C"
UI_TEXT = "#E8E6E3"
UI_MUTED = "#A09D98"
UI_ACCENT = "#81B64C"
UI_ACCENT_HOVER = "#96C95E"
UI_DANGER = "#C0504D"
