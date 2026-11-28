"""Các hộp thoại: ván mới, chọn quân phong cấp."""
from __future__ import annotations

import random
import tkinter as tk
from tkinter import ttk

from ..board import BISHOP, BLACK, KNIGHT, QUEEN, ROOK, WHITE
from ..constants import (
    LEVELS, TIME_PRESETS, UI_ACCENT, UI_ACCENT_HOVER, UI_BG, UI_MUTED, UI_PANEL, UI_TEXT, Level,
)
from .board_view import GLYPHS


def _center(win: tk.Toplevel, parent: tk.Misc) -> None:
    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    px, py = parent.winfo_rootx(), parent.winfo_rooty()
    pw, ph = parent.winfo_width(), parent.winfo_height()
    x = px + max(0, (pw - w) // 2)
    y = py + max(0, (ph - h) // 2)
    win.geometry(f"+{x}+{y}")


class NewGameDialog(tk.Toplevel):
    """Hộp thoại cấu hình ván mới. Kết quả (dict) nằm trong `self.result`, None nếu bấm Hủy."""

    def __init__(self, parent: tk.Misc, defaults: dict | None = None):
        super().__init__(parent)
        self.title("Ván mới")
        self.configure(bg=UI_BG, padx=18, pady=14)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.result: dict | None = None
        d = defaults or {}

        self.var_color = tk.StringVar(value=d.get("color", "white"))
        self.var_level = tk.StringVar()
        self.var_mode = tk.StringVar(value=d.get("mode", "free"))
        self.var_minutes = tk.IntVar(value=d.get("minutes", 10))
        self.var_inc = tk.IntVar(value=d.get("inc", 0))
        self.var_preset = tk.StringVar()

        # --- Chọn màu quân
        f1 = ttk.LabelFrame(self, text=" Bạn cầm quân ", padding=10)
        f1.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        for i, (text, val) in enumerate((("Trắng (đi trước)", "white"), ("Đen", "black"), ("Ngẫu nhiên", "random"))):
            ttk.Radiobutton(f1, text=text, value=val, variable=self.var_color).grid(row=0, column=i, padx=8)

        # --- Chọn cấp độ bot
        f2 = ttk.LabelFrame(self, text=" Đối thủ (bot) ", padding=10)
        f2.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.levels = LEVELS
        labels = [lv.label for lv in LEVELS]
        default_key = d.get("level", "medium")
        idx = next((i for i, lv in enumerate(LEVELS) if lv.key == default_key), 2)
        self.var_level.set(labels[idx])
        self.cb_level = ttk.Combobox(f2, textvariable=self.var_level, values=labels, state="readonly", width=28)
        self.cb_level.grid(row=0, column=0, sticky="w")
        self.lbl_level_hint = ttk.Label(f2, text="", foreground=UI_MUTED, wraplength=360, justify="left")
        self.lbl_level_hint.grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.cb_level.bind("<<ComboboxSelected>>", lambda e: self._update_hint())
        self._update_hint()

        # --- Chế độ chơi
        f3 = ttk.LabelFrame(self, text=" Chế độ chơi ", padding=10)
        f3.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        ttk.Radiobutton(
            f3, text="Chơi tự do (không giới hạn thời gian, có thể đi lại nước)", value="free",
            variable=self.var_mode, command=self._toggle_time,
        ).grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Radiobutton(
            f3, text="Chơi theo giờ", value="timed", variable=self.var_mode, command=self._toggle_time,
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))

        self.cb_preset = ttk.Combobox(
            f3, textvariable=self.var_preset, values=[p[0] for p in TIME_PRESETS], state="readonly", width=20,
        )
        self.cb_preset.grid(row=2, column=0, columnspan=4, sticky="w", padx=(22, 0), pady=(6, 4))
        self.cb_preset.bind("<<ComboboxSelected>>", lambda e: self._apply_preset())

        self.lbl_min = ttk.Label(f3, text="Phút:")
        self.lbl_min.grid(row=3, column=0, sticky="e", padx=(22, 4))
        self.sp_min = ttk.Spinbox(f3, from_=1, to=180, width=5, textvariable=self.var_minutes)
        self.sp_min.grid(row=3, column=1, sticky="w")
        self.lbl_inc = ttk.Label(f3, text="Cộng thêm (giây/nước):")
        self.lbl_inc.grid(row=3, column=2, sticky="e", padx=(14, 4))
        self.sp_inc = ttk.Spinbox(f3, from_=0, to=60, width=5, textvariable=self.var_inc)
        self.sp_inc.grid(row=3, column=3, sticky="w")
        self._sync_preset_label()
        self._toggle_time()

        # --- Nút
        bf = tk.Frame(self, bg=UI_BG)
        bf.grid(row=3, column=0, sticky="e")
        tk.Button(
            bf, text="Hủy", command=self._cancel, bg=UI_PANEL, fg=UI_TEXT, relief="flat", padx=16, pady=6,
            activebackground="#3d3a37", activeforeground=UI_TEXT, cursor="hand2",
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            bf, text="Bắt đầu", command=self._ok, bg=UI_ACCENT, fg="white", relief="flat", padx=20, pady=6,
            activebackground=UI_ACCENT_HOVER, activeforeground="white", font=("TkDefaultFont", 10, "bold"),
            cursor="hand2",
        ).pack(side="left")

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self._cancel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        _center(self, parent.winfo_toplevel())
        self.wait_visibility()
        self.grab_set()
        self.focus_set()

    # ------------------------------------------------------------------ nội bộ
    def _selected_level(self) -> Level:
        label = self.var_level.get()
        for lv in LEVELS:
            if lv.label == label:
                return lv
        return LEVELS[2]

    def _update_hint(self) -> None:
        lv = self._selected_level()
        tips = {
            "beginner": "Mới học chơi: hay đi sai, dễ bỏ quân.",
            "easy": "Hiểu luật cơ bản, nhìn trước 1-2 nước, thỉnh thoảng mắc lỗi.",
            "medium": "Chơi khá chắc, nhìn trước vài nước, ít khi bỏ quân miễn phí.",
            "hard": "Tính toán sâu, tận dụng sai lầm của bạn rất tốt.",
            "expert": "Mạnh nhất: tìm kiếm sâu, suy nghĩ lâu hơn mỗi nước.",
        }
        self.lbl_level_hint.config(text=tips.get(lv.key, ""))

    def _sync_preset_label(self) -> None:
        m, i = self.var_minutes.get(), self.var_inc.get()
        for label, pm, pi in TIME_PRESETS:
            if pm == m and pi == i:
                self.var_preset.set(label)
                return
        self.var_preset.set("Tùy chỉnh")

    def _apply_preset(self) -> None:
        for label, pm, pi in TIME_PRESETS:
            if label == self.var_preset.get():
                self.var_minutes.set(pm)
                self.var_inc.set(pi)
                return

    def _toggle_time(self) -> None:
        state = "normal" if self.var_mode.get() == "timed" else "disabled"
        self.sp_min.config(state=state)
        self.sp_inc.config(state=state)
        self.cb_preset.config(state="readonly" if state == "normal" else "disabled")

    def _ok(self) -> None:
        color = self.var_color.get()
        if color == "random":
            color_val = random.choice((WHITE, BLACK))
        else:
            color_val = WHITE if color == "white" else BLACK
        time_control = None
        minutes, inc = 10, 0
        if self.var_mode.get() == "timed":
            try:
                minutes = max(1, min(180, int(self.var_minutes.get())))
                inc = max(0, min(60, int(self.var_inc.get())))
            except (tk.TclError, ValueError):
                minutes, inc = 10, 0
            time_control = (float(minutes), float(inc))
        self.result = {
            "color": color_val,
            "level": self._selected_level(),
            "time": time_control,
            # lưu lại để lần sau mở hộp thoại giữ nguyên lựa chọn
            "defaults": {
                "color": color,
                "level": self._selected_level().key,
                "mode": self.var_mode.get(),
                "minutes": minutes,
                "inc": inc,
            },
        }
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()

    def show(self) -> dict | None:
        self.wait_window(self)
        return self.result


class PromotionDialog(tk.Toplevel):
    """Chọn quân khi Tốt phong cấp. `show()` trả về mã quân (QUEEN/ROOK/BISHOP/KNIGHT) hoặc 0 nếu hủy."""

    def __init__(self, parent: tk.Misc, color: int, font_name: str):
        super().__init__(parent)
        self.title("Phong cấp")
        self.configure(bg=UI_BG, padx=14, pady=12)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.choice = 0

        tk.Label(self, text="Chọn quân để phong cấp", bg=UI_BG, fg=UI_TEXT).pack(pady=(0, 8))
        row = tk.Frame(self, bg=UI_BG)
        row.pack()
        fg = "#FFFFFF" if color == WHITE else "#111111"
        bg = "#769656" if color == BLACK else "#5a7a40"
        for piece in (QUEEN, ROOK, BISHOP, KNIGHT):
            tk.Button(
                row, text=GLYPHS[piece], font=(font_name, 34), fg=fg, bg=bg, activebackground=UI_ACCENT_HOVER,
                relief="flat", width=2, cursor="hand2", command=lambda p=piece: self._pick(p),
            ).pack(side="left", padx=4)

        self.protocol("WM_DELETE_WINDOW", lambda: self._pick(QUEEN))
        self.bind("<Escape>", lambda e: self._pick(QUEEN))
        _center(self, parent.winfo_toplevel())
        self.wait_visibility()
        self.grab_set()
        self.focus_set()

    def _pick(self, piece: int) -> None:
        self.choice = piece
        self.destroy()

    def show(self) -> int:
        self.wait_window(self)
        return self.choice
