"""Phiên chơi cờ phía server: giữ ván cờ, luồng bot, trả về trạng thái dạng JSON.

Toàn bộ logic nằm ở đây (độc lập với HTTP) để dễ test. Mọi thao tác đều được bảo vệ bằng một khoá.
"""
from __future__ import annotations

import random
import threading
import time
import traceback

from ..board import BLACK, WHITE
from ..constants import LEVELS, TIME_PRESETS, get_level
from ..engine import Engine
from ..game import Game
from ..pgn import export_pgn

MIN_BOT_DELAY = 0.6  # giây


class SessionError(Exception):
    """Lỗi do yêu cầu không hợp lệ (trả về cho người dùng)."""


class Session:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.game: Game | None = None
        self.engine: Engine | None = None
        self.thinking = False
        self.token = 0
        self.stop: threading.Event | None = None
        self.last_move: tuple[int, int] | None = None
        self.hint_move: tuple[int, int] | None = None
        self.version = 0
        self.game_id = 0
        self._hint_busy = False

    # ------------------------------------------------------------- thông tin tĩnh
    @staticmethod
    def info() -> dict:
        return {
            "levels": [{"key": lv.key, "name": lv.name, "elo": lv.elo, "label": lv.label} for lv in LEVELS],
            "presets": [{"label": l, "minutes": m, "inc": i} for l, m, i in TIME_PRESETS],
        }

    # ------------------------------------------------------------------ ván mới
    def new_game(self, color: str, level_key: str, time_control: dict | None) -> None:
        with self.lock:
            self._cancel_bot()
            if color == "white":
                human = WHITE
            elif color == "black":
                human = BLACK
            else:
                human = random.choice((WHITE, BLACK))
            level = get_level(level_key)
            tc = None
            if time_control:
                minutes = max(1, min(180, int(time_control.get("minutes", 10))))
                inc = max(0, min(60, int(time_control.get("inc", 0))))
                tc = (float(minutes), float(inc))
            self.game = Game(human, level, tc)
            self.engine = Engine(level)
            self.last_move = None
            self.hint_move = None
            self.game_id += 1
            self.game.start_clock()
            self._bump()
            self._maybe_bot()

    # --------------------------------------------------------------- nước đi
    def move(self, frm: int, to: int, promo: int = 0) -> None:
        with self.lock:
            g = self.game
            if g is None or not g.human_to_move or self.thinking:
                raise SessionError("Chưa đến lượt bạn.")
            mv = g.find_move(frm, to, promo)
            if mv is None:
                raise SessionError("Nước đi không hợp lệ.")
            self._apply(mv)

    def _apply(self, mv: int) -> None:
        g = self.game
        self.hint_move = None
        g.push(mv)
        self.last_move = (mv & 63, (mv >> 6) & 63)
        self._bump()
        if not g.over:
            self._maybe_bot()

    def _bump(self) -> None:
        self.version += 1

    # ------------------------------------------------------------------- bot
    def _maybe_bot(self) -> None:
        g = self.game
        if g is None or g.over or self.thinking or g.turn != g.bot_color:
            return
        self.thinking = True
        self.token += 1
        token = self.token
        self.stop = threading.Event()
        stop = self.stop
        board = g.board.copy()
        history = g.uci_moves[:]
        limit = None
        if g.clock:
            rem = g.clock.get(g.bot_color)
            limit = max(0.15, min(rem / 25.0 + g.clock.increment * 0.7, rem * 0.5))
        engine = self.engine

        def work() -> None:
            t0 = time.time()
            try:
                mv = engine.choose_move(board, stop, limit, history)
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
                if game is None or game.over or game.turn != game.bot_color:
                    return
                legal = game.legal_moves()
                if mv is None or mv not in legal:
                    if not legal:
                        return
                    mv = legal[0]
                self._apply(mv)

        threading.Thread(target=work, daemon=True).start()
        self._bump()

    def _cancel_bot(self) -> None:
        if self.stop is not None:
            self.stop.set()
        self.token += 1
        self.thinking = False
        if self.game is not None:
            self.engine = Engine(self.game.level)  # engine cũ có thể còn chạy vài ms

    # ----------------------------------------------------------- thao tác khác
    def hint(self) -> None:
        with self.lock:
            g = self.game
            if g is None or not g.human_to_move or self.thinking or self._hint_busy:
                return
            board = g.board.copy()
            history = g.uci_moves[:]
            gid, nmoves = self.game_id, len(g.move_ints)
            self._hint_busy = True
        mv = None
        try:
            mv = Engine(get_level("hard")).choose_move(board, None, 2.0, history)
        except Exception:
            traceback.print_exc()
        finally:
            with self.lock:
                self._hint_busy = False
        with self.lock:
            if mv and self.game and self.game_id == gid and len(self.game.move_ints) == nmoves:
                self.hint_move = (mv & 63, (mv >> 6) & 63)
                self._bump()

    def undo(self) -> None:
        with self.lock:
            g = self.game
            if g is None:
                return
            if g.is_timed:
                raise SessionError("Không thể đi lại khi chơi theo giờ.")
            if not g.move_ints:
                return
            self._cancel_bot()
            n = 1 if g.board.turn == g.bot_color else 2
            g.undo(min(n, len(g.move_ints)))
            self.hint_move = None
            if g.move_ints:
                m = g.move_ints[-1]
                self.last_move = (m & 63, (m >> 6) & 63)
            else:
                self.last_move = None
            self._bump()
            self._maybe_bot()

    def resign(self) -> None:
        with self.lock:
            g = self.game
            if g is None or g.over:
                return
            self._cancel_bot()
            g.resign(g.human_color)
            self._bump()

    def pgn(self) -> str:
        with self.lock:
            if self.game is None or not self.game.move_ints:
                raise SessionError("Chưa có nước đi nào để lưu.")
            return export_pgn(self.game)

    def tick(self) -> None:
        with self.lock:
            g = self.game
            if g is not None and g.tick():
                self._cancel_bot()
                self._bump()

    # --------------------------------------------------------------- trạng thái
    def state(self) -> dict:
        self.tick()
        with self.lock:
            g = self.game
            if g is None:
                return {"game": False, "version": self.version}
            b = g.board
            legal: list[list[int]] = []
            if g.human_to_move and not self.thinking:
                legal = [[m & 63, (m >> 6) & 63, (m >> 12) & 7] for m in g.legal_moves()]
            lost_w, lost_b = g.captured()
            clock = None
            if g.clock:
                clock = {
                    "white": g.clock.get(WHITE),
                    "black": g.clock.get(BLACK),
                    "running": g.clock.running or 0,
                }
            return {
                "game": True,
                "version": self.version,
                "game_id": self.game_id,
                "squares": list(b.squares),
                "turn": b.turn,
                "human_color": g.human_color,
                "level": {"name": g.level.name, "elo": g.level.elo},
                "legal": legal,
                "last_move": list(self.last_move) if self.last_move else None,
                "check_sq": b.king_pos[0 if b.turn == WHITE else 1] if b.in_check() else None,
                "hint": list(self.hint_move) if self.hint_move else None,
                "san": list(g.san_moves),
                "lost_white": lost_w,
                "lost_black": lost_b,
                "material": g.material_diff(),
                "thinking": self.thinking,
                "over": g.over,
                "result": g.result,
                "result_text": g.result_text(),
                "timed": g.is_timed,
                "clock": clock,
                "can_undo": not g.is_timed and bool(g.move_ints),
            }
