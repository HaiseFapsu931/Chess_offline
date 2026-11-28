"""Cửa sổ chính của ứng dụng cờ vua."""
from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import traceback
from tkinter import filedialog, messagebox, ttk

from ..board import BLACK, QUEEN, WHITE, move_to_uci
from ..constants import (
    APP_NAME, APP_VERSION, LEVELS, THEMES, UI_ACCENT, UI_ACCENT_HOVER, UI_BG, UI_DANGER, UI_MUTED,
    UI_PANEL, UI_TEXT, get_level,
)
from ..engine import Engine
from ..game import Game
from ..pgn import export_pgn
from .board_view import GLYPHS, BoardView
from .dialogs import NewGameDialog, PromotionDialog

MIN_BOT_DELAY = 0.6  # giây: để bot không đi "quá nhanh" khiến người chơi khó theo dõi


class ChessApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(f"{APP_NAME} {APP_VERSION}")
        root.geometry("1060x720")
        root.minsize(880, 620)
        root.configure(bg=UI_BG)

        self.theme = THEMES["Xanh lá"]
        self.theme_var = tk.StringVar(value=self.theme.name)
        self.game: Game | None = None
        self.engine: Engine | None = None
        self.settings_defaults: dict = {"color": "white", "level": "medium", "mode": "free", "minutes": 10, "inc": 0}

        # Trạng thái luồng bot
        self.thinking = False
        self.hinting = False
        self._token = 0
        self._hint_token = 0
        self._think_start = 0.0
        self._stop_event: threading.Event | None = None
        self._hint_stop: threading.Event | None = None
        self._queue: queue.Queue = queue.Queue()
        self._over_announced = False

        self._setup_style()
        self._build_menu()
        self._build_layout()
        self._bind_keys()

        root.protocol("WM_DELETE_WINDOW", self._on_close)
        root.after(50, self._poll_queue)
        root.after(100, self._tick)
        root.after(250, self._first_game)

    # ================================================================= giao diện
    def _setup_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=UI_BG, foreground=UI_TEXT, fieldbackground=UI_PANEL)
        style.configure("TLabelframe", background=UI_BG, foreground=UI_TEXT, bordercolor="#4a4743")
        style.configure("TLabelframe.Label", background=UI_BG, foreground=UI_ACCENT)
        style.configure("TRadiobutton", background=UI_BG, foreground=UI_TEXT)
        style.map("TRadiobutton", background=[("active", UI_BG)], foreground=[("active", UI_ACCENT_HOVER)])
        style.configure("TLabel", background=UI_BG, foreground=UI_TEXT)
        style.configure("TCombobox", fieldbackground=UI_PANEL, background=UI_PANEL, foreground=UI_TEXT,
                        arrowcolor=UI_TEXT)
        style.map("TCombobox", fieldbackground=[("readonly", UI_PANEL)], foreground=[("readonly", UI_TEXT)])
        style.configure("TSpinbox", fieldbackground=UI_PANEL, foreground=UI_TEXT, arrowcolor=UI_TEXT)
        self.root.option_add("*TCombobox*Listbox.background", UI_PANEL)
        self.root.option_add("*TCombobox*Listbox.foreground", UI_TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", UI_ACCENT)

        base = tkfont.nametofont("TkDefaultFont")
        self.font_ui = base.copy()
        self.font_ui.configure(size=max(base.cget("size"), 10))
        self.font_bold = self.font_ui.copy()
        self.font_bold.configure(weight="bold")
        self.font_clock = tkfont.nametofont("TkFixedFont").copy()
        self.font_clock.configure(size=24, weight="bold")
        self.font_moves = tkfont.nametofont("TkFixedFont").copy()
        self.font_moves.configure(size=11)

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        m_game = tk.Menu(menubar, tearoff=0)
        m_game.add_command(label="Ván mới...", accelerator="Ctrl+N", command=self.new_game)
        m_game.add_command(label="Lưu ván (PGN)...", accelerator="Ctrl+S", command=self.save_pgn)
        m_game.add_separator()
        m_game.add_command(label="Thoát", command=self._on_close)
        menubar.add_cascade(label="Ván cờ", menu=m_game)

        m_act = tk.Menu(menubar, tearoff=0)
        m_act.add_command(label="Đi lại (Undo)", accelerator="Ctrl+Z", command=self.undo)
        m_act.add_command(label="Gợi ý nước đi", accelerator="H", command=self.hint)
        m_act.add_command(label="Lật bàn cờ", accelerator="F", command=self.flip)
        m_act.add_command(label="Đầu hàng", command=self.resign)
        menubar.add_cascade(label="Thao tác", menu=m_act)

        m_view = tk.Menu(menubar, tearoff=0)
        for name in THEMES:
            m_view.add_radiobutton(label=name, variable=self.theme_var, value=name, command=self._change_theme)
        menubar.add_cascade(label="Giao diện bàn cờ", menu=m_view)

        m_help = tk.Menu(menubar, tearoff=0)
        m_help.add_command(label="Giới thiệu", command=self._about)
        menubar.add_cascade(label="Trợ giúp", menu=m_help)
        self.root.config(menu=menubar)

    def _button(self, parent, text, command, accent=False, danger=False) -> tk.Button:
        bg = UI_ACCENT if accent else (UI_DANGER if danger else UI_PANEL)
        hover = UI_ACCENT_HOVER if accent else ("#d9605d" if danger else "#413e3b")
        fg = "white" if (accent or danger) else UI_TEXT
        b = tk.Button(
            parent, text=text, command=command, bg=bg, fg=fg, activebackground=hover, activeforeground=fg,
            relief="flat", bd=0, padx=10, pady=7, cursor="hand2", font=self.font_bold if accent else self.font_ui,
            disabledforeground="#777",
        )
        b.bind("<Enter>", lambda e: b.config(bg=hover) if str(b["state"]) != "disabled" else None)
        b.bind("<Leave>", lambda e: b.config(bg=bg))
        return b

    def _player_card(self, parent):
        """Tạo một khung thông tin người chơi (tên + quân đã ăn + đồng hồ)."""
        card = tk.Frame(parent, bg=UI_PANEL, padx=12, pady=8)
        top = tk.Frame(card, bg=UI_PANEL)
        top.pack(fill="x")
        name = tk.Label(top, text="", bg=UI_PANEL, fg=UI_TEXT, font=self.font_bold, anchor="w")
        name.pack(side="left", fill="x", expand=True)
        clock = tk.Label(top, text="--:--", bg="#3a3835", fg=UI_TEXT, font=self.font_clock, padx=10, pady=2)
        clock.pack(side="right")
        cap = tk.Label(card, text="", bg=UI_PANEL, fg=UI_MUTED, anchor="w", justify="left")
        cap.pack(fill="x", pady=(4, 0))
        return {"frame": card, "name": name, "clock": clock, "cap": cap}

    def _build_layout(self) -> None:
        outer = tk.Frame(self.root, bg=UI_BG)
        outer.pack(fill="both", expand=True, padx=10, pady=10)

        # Bàn cờ (bên trái)
        left = tk.Frame(outer, bg=UI_BG)
        left.pack(side="left", fill="both", expand=True)
        self.board_view = BoardView(
            left, self.theme, on_move=self._on_human_move, can_select=self._can_select,
            targets_for=self._targets_for, width=640, height=640,
        )
        self.board_view.pack(fill="both", expand=True)
        cap_font = (self.board_view.font_name, 15)
        self.cap_font = cap_font

        # Bảng điều khiển (bên phải)
        right = tk.Frame(outer, bg=UI_BG, width=310)
        right.pack(side="right", fill="y", padx=(12, 0))
        right.pack_propagate(False)

        self.card_top = self._player_card(right)
        self.card_top["frame"].pack(fill="x")
        self.card_top["cap"].config(font=cap_font)

        moves_frame = tk.Frame(right, bg=UI_PANEL)
        moves_frame.pack(fill="both", expand=True, pady=8)
        tk.Label(moves_frame, text="Các nước đi", bg=UI_PANEL, fg=UI_MUTED, anchor="w", padx=10, pady=4).pack(fill="x")
        txt_wrap = tk.Frame(moves_frame, bg=UI_PANEL)
        txt_wrap.pack(fill="both", expand=True)
        sb = tk.Scrollbar(txt_wrap)
        sb.pack(side="right", fill="y")
        self.moves_text = tk.Text(
            txt_wrap, bg=UI_PANEL, fg=UI_TEXT, font=self.font_moves, bd=0, highlightthickness=0, wrap="word",
            state="disabled", yscrollcommand=sb.set, padx=10, pady=4, cursor="arrow", width=10,
        )
        self.moves_text.pack(side="left", fill="both", expand=True)
        sb.config(command=self.moves_text.yview)
        self.moves_text.tag_configure("num", foreground=UI_MUTED)
        self.moves_text.tag_configure("last", background=UI_ACCENT, foreground="white")

        self.status = tk.Label(
            right, text="", bg=UI_BG, fg=UI_TEXT, font=self.font_bold, wraplength=290, justify="left", anchor="w",
        )
        self.status.pack(fill="x", pady=(0, 6))

        btns = tk.Frame(right, bg=UI_BG)
        btns.pack(fill="x", pady=(0, 8))
        btns.columnconfigure((0, 1), weight=1, uniform="b")
        self.btn_new = self._button(btns, "Ván mới", self.new_game, accent=True)
        self.btn_new.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.btn_undo = self._button(btns, "Đi lại", self.undo)
        self.btn_undo.grid(row=1, column=0, sticky="ew", padx=(0, 3), pady=3)
        self.btn_hint = self._button(btns, "Gợi ý", self.hint)
        self.btn_hint.grid(row=1, column=1, sticky="ew", padx=(3, 0), pady=3)
        self.btn_flip = self._button(btns, "Lật bàn cờ", self.flip)
        self.btn_flip.grid(row=2, column=0, sticky="ew", padx=(0, 3), pady=3)
        self.btn_pgn = self._button(btns, "Lưu PGN", self.save_pgn)
        self.btn_pgn.grid(row=2, column=1, sticky="ew", padx=(3, 0), pady=3)
        self.btn_resign = self._button(btns, "Đầu hàng", self.resign, danger=True)
        self.btn_resign.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(3, 0))

        self.card_bottom = self._player_card(right)
        self.card_bottom["frame"].pack(fill="x")
        self.card_bottom["cap"].config(font=cap_font)

    def _bind_keys(self) -> None:
        r = self.root
        r.bind("<Control-n>", lambda e: self.new_game())
        r.bind("<Control-s>", lambda e: self.save_pgn())
        r.bind("<Control-z>", lambda e: self.undo())
        r.bind("<h>", lambda e: self.hint())
        r.bind("<f>", lambda e: self.flip())

    # ================================================================ ván cờ
    def _first_game(self) -> None:
        settings = NewGameDialog(self.root, self.settings_defaults).show()
        if settings is None:
            # Người dùng đóng hộp thoại: dùng cấu hình mặc định
            settings = {"color": WHITE, "level": get_level("medium"), "time": None, "defaults": self.settings_defaults}
        self._start_game(settings)

    def new_game(self) -> None:
        if self.game and not self.game.over and self.game.move_ints:
            if not messagebox.askyesno("Ván mới", "Ván hiện tại chưa kết thúc. Bạn có chắc muốn bỏ ván này?"):
                return
        settings = NewGameDialog(self.root, self.settings_defaults).show()
        if settings is not None:
            self._start_game(settings)

    def _start_game(self, settings: dict) -> None:
        self._cancel_bot()
        self._cancel_hint()
        self.settings_defaults = settings["defaults"]
        self.game = Game(settings["color"], settings["level"], settings["time"])
        self.engine = Engine(settings["level"])
        self._over_announced = False
        self.board_view.interactive = True
        self.board_view.hint_move = None
        self.board_view.last_move = None
        self.board_view.flipped = self.game.human_color == BLACK
        self.game.start_clock()
        self._refresh_all()
        self._maybe_bot_move()

    # ---- callbacks của bàn cờ
    def _can_select(self, sq: int) -> bool:
        g = self.game
        if not g or not g.human_to_move or self.thinking:
            return False
        return g.board.squares[sq] * g.human_color > 0

    def _targets_for(self, sq: int) -> list[int]:
        return self.game.legal_targets(sq) if self.game else []

    def _on_human_move(self, frm: int, to: int) -> bool:
        g = self.game
        if not g or not g.human_to_move or self.thinking:
            return False
        promo = 0
        if g.needs_promotion(frm, to):
            promo = PromotionDialog(self.root, g.human_color, self.board_view.font_name).show() or QUEEN
        mv = g.find_move(frm, to, promo)
        if mv is None:
            return False
        self._apply_move(mv)
        return True

    def _apply_move(self, mv: int) -> None:
        g = self.game
        self.board_view.hint_move = None
        self._cancel_hint()
        g.push(mv)
        self.board_view.last_move = (mv & 63, (mv >> 6) & 63)
        self._refresh_all()
        if g.over:
            self._on_game_over()
        else:
            self._maybe_bot_move()

    # ---- bot
    def _maybe_bot_move(self) -> None:
        g = self.game
        if not g or g.over or self.thinking or g.turn != g.bot_color:
            return
        self.thinking = True
        self._token += 1
        token = self._token
        self._think_start = time.time()
        self._stop_event = threading.Event()
        stop = self._stop_event
        board = g.board.copy()
        history = g.uci_moves[:]
        limit = None
        if g.clock:
            rem = g.clock.get(g.bot_color)
            limit = max(0.15, min(rem / 25.0 + g.clock.increment * 0.7, rem * 0.5))
        engine = self.engine

        def work():
            try:
                mv = engine.choose_move(board, stop, limit, history)
            except Exception:  # không để luồng chết im lặng
                traceback.print_exc()
                mv = None
            self._queue.put(("bot", token, mv))

        threading.Thread(target=work, daemon=True).start()
        self._refresh_status()

    def _cancel_bot(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        self._token += 1
        self.thinking = False
        if self.game is not None:
            # Engine cũ có thể còn chạy vài mili-giây -> dùng engine mới để tránh tranh chấp dữ liệu
            self.engine = Engine(self.game.level)

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, token, mv = self._queue.get_nowait()
                if kind == "bot" and token == self._token and self.thinking:
                    delay = max(0.0, MIN_BOT_DELAY - (time.time() - self._think_start))
                    self.root.after(int(delay * 1000), lambda t=token, m=mv: self._finish_bot(t, m))
                elif kind == "hint" and token == self._hint_token and self.hinting:
                    self.hinting = False
                    if mv is not None and self.game and self.game.human_to_move:
                        self.board_view.set_hint((mv & 63, (mv >> 6) & 63))
                    self._refresh_status()
        except queue.Empty:
            pass
        finally:
            self.root.after(50, self._poll_queue)

    def _finish_bot(self, token: int, mv: int | None) -> None:
        g = self.game
        if token != self._token or not self.thinking or not g:
            return
        self.thinking = False
        if g.over or g.turn != g.bot_color:
            return
        legal = g.legal_moves()
        if mv is None or mv not in legal:
            if not legal:
                return
            mv = legal[0]
        self._apply_move(mv)

    # ---- gợi ý
    def hint(self) -> None:
        g = self.game
        if not g or not g.human_to_move or self.thinking or self.hinting:
            return
        self.hinting = True
        self._hint_token += 1
        token = self._hint_token
        self._hint_stop = threading.Event()
        stop = self._hint_stop
        board = g.board.copy()
        history = g.uci_moves[:]
        engine = Engine(get_level("hard"))
        self.status.config(text="Đang tìm nước đi gợi ý...")

        def work():
            try:
                mv = engine.choose_move(board, stop, 2.0, history)
            except Exception:
                traceback.print_exc()
                mv = None
            self._queue.put(("hint", token, mv))

        threading.Thread(target=work, daemon=True).start()

    def _cancel_hint(self) -> None:
        if self._hint_stop is not None:
            self._hint_stop.set()
        self._hint_token += 1
        self.hinting = False

    # ---- thao tác
    def undo(self) -> None:
        g = self.game
        if not g:
            return
        if g.is_timed:
            messagebox.showinfo("Đi lại", "Không thể đi lại khi chơi theo giờ.")
            return
        if not g.move_ints:
            return
        self._cancel_bot()
        self._cancel_hint()
        n = 1 if g.board.turn == g.bot_color else 2
        g.undo(min(n, len(g.move_ints)))
        self._over_announced = False
        self.board_view.interactive = True
        self.board_view.hint_move = None
        if g.move_ints:
            m = g.move_ints[-1]
            self.board_view.last_move = (m & 63, (m >> 6) & 63)
        else:
            self.board_view.last_move = None
        self._refresh_all()
        self._maybe_bot_move()

    def flip(self) -> None:
        self.board_view.set_flipped(not self.board_view.flipped)
        self._refresh_cards()

    def resign(self) -> None:
        g = self.game
        if not g or g.over:
            return
        if messagebox.askyesno("Đầu hàng", "Bạn có chắc muốn đầu hàng?"):
            self._cancel_bot()
            self._cancel_hint()
            g.resign(g.human_color)
            self._refresh_all()
            self._on_game_over()

    def save_pgn(self) -> None:
        g = self.game
        if not g or not g.move_ints:
            messagebox.showinfo("Lưu PGN", "Chưa có nước đi nào để lưu.")
            return
        path = filedialog.asksaveasfilename(
            title="Lưu ván cờ", defaultextension=".pgn", filetypes=[("PGN", "*.pgn"), ("Tất cả", "*.*")],
            initialfile=f"chess_{time.strftime('%Y%m%d_%H%M%S')}.pgn",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(export_pgn(g))
        except OSError as exc:
            messagebox.showerror("Lưu PGN", f"Không thể lưu file:\n{exc}")

    def _change_theme(self) -> None:
        self.theme = THEMES[self.theme_var.get()]
        self.board_view.set_theme(self.theme)

    def _about(self) -> None:
        messagebox.showinfo(
            "Giới thiệu",
            f"{APP_NAME} {APP_VERSION}\n\nCờ vua thuần Python, chạy hoàn toàn offline.\n"
            "Engine tự viết: negamax + alpha-beta, bảng băm, tìm kiếm yên tĩnh.\n\n"
            "Phím tắt: Ctrl+N ván mới · Ctrl+Z đi lại · H gợi ý · F lật bàn cờ · Ctrl+S lưu PGN",
        )

    def _on_close(self) -> None:
        self._cancel_bot()
        self._cancel_hint()
        self.root.destroy()

    # ================================================================ cập nhật UI
    def _tick(self) -> None:
        try:
            g = self.game
            if g:
                if g.tick():
                    self._refresh_all()
                    self._on_game_over()
                else:
                    self._update_clocks()
        finally:
            self.root.after(100, self._tick)

    def _on_game_over(self) -> None:
        g = self.game
        if not g or self._over_announced:
            return
        self._over_announced = True
        self._cancel_bot()
        self._cancel_hint()
        self.board_view.interactive = False
        self._refresh_status()
        text = g.result_text()
        self.root.after(250, lambda: messagebox.showinfo("Kết thúc ván", text))

    def _refresh_all(self) -> None:
        g = self.game
        if not g:
            return
        b = g.board
        check_sq = b.king_pos[0 if b.turn == WHITE else 1] if b.in_check() else None
        self.board_view.set_position(b.squares, self.board_view.last_move, check_sq)
        self.board_view.interactive = not g.over
        self._refresh_cards()
        self._refresh_moves()
        self._refresh_status()
        self._refresh_buttons()

    def _name_of(self, color: int) -> str:
        g = self.game
        if color == g.human_color:
            return "Bạn"
        return f"Bot {g.level.name} (~{g.level.elo})"

    def _refresh_cards(self) -> None:
        g = self.game
        if not g:
            return
        top_color = WHITE if self.board_view.flipped else BLACK
        bottom_color = -top_color
        lost_w, lost_b = g.captured()
        diff = g.material_diff()
        for card, color in ((self.card_top, top_color), (self.card_bottom, bottom_color)):
            side = "Trắng" if color == WHITE else "Đen"
            card["name"].config(text=f"{self._name_of(color)}  ·  {side}")
            captured = lost_b if color == WHITE else lost_w  # quân đối phương mà bên này đã ăn
            text = "".join(GLYPHS[t] for t in captured)
            adv = diff if color == WHITE else -diff
            if adv > 0:
                text += f"  +{adv}"
            card["cap"].config(text=text or " ")
        self._update_clocks()

    def _update_clocks(self) -> None:
        g = self.game
        if not g:
            return
        top_color = WHITE if self.board_view.flipped else BLACK
        for card, color in ((self.card_top, top_color), (self.card_bottom, -top_color)):
            lbl = card["clock"]
            active = (not g.over) and g.turn == color
            if g.clock:
                secs = g.clock.get(color)
                lbl.config(text=g.clock.format(secs))
                if secs < 20 and active:
                    bg = UI_DANGER
                else:
                    bg = UI_ACCENT if active else "#3a3835"
            else:
                lbl.config(text="∞")
                bg = UI_ACCENT if active else "#3a3835"
            lbl.config(bg=bg, fg="white" if active else UI_TEXT)

    def _refresh_moves(self) -> None:
        g = self.game
        t = self.moves_text
        t.config(state="normal")
        t.delete("1.0", "end")
        sans = g.san_moves
        for i in range(0, len(sans), 2):
            t.insert("end", f"{i // 2 + 1}. ", "num")
            for j in (i, i + 1):
                if j < len(sans):
                    last = j == len(sans) - 1
                    t.insert("end", sans[j], "last" if last else "")
                    t.insert("end", "   ")
            t.insert("end", "\n")
        t.config(state="disabled")
        t.see("end")

    def _refresh_status(self) -> None:
        g = self.game
        if not g:
            return
        if g.over:
            self.status.config(text=g.result_text(), fg=UI_ACCENT_HOVER)
        elif self.thinking:
            self.status.config(text="Bot đang suy nghĩ...", fg=UI_MUTED)
        else:
            msg = "Lượt của bạn" if g.human_to_move else "Lượt của bot"
            if g.board.in_check():
                msg += " — đang bị chiếu!"
            self.status.config(text=msg, fg=UI_TEXT)

    def _refresh_buttons(self) -> None:
        g = self.game
        if not g:
            return
        self.btn_undo.config(state="disabled" if g.is_timed else "normal")
        self.btn_resign.config(state="disabled" if g.over else "normal")


def run() -> None:
    root = tk.Tk()
    ChessApp(root)
    root.mainloop()
