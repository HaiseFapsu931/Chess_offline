"""Engine cờ vua thuần Python: negamax + alpha-beta, tìm kiếm yên tĩnh, bảng băm, null-move, LMR...

Độ mạnh được điều chỉnh theo `Level` (độ sâu, thời gian, nhiễu điểm, xác suất đi sai).
"""
from __future__ import annotations

import random
import threading
import time

from . import book
from .board import PAWN, Board, move_to_uci
from .constants import Level
from .evaluation import PIECE_VALUE, evaluate

INF = 10_000_000
MATE = 100_000
MAX_PLY = 64

EXACT, LOWER, UPPER = 0, 1, 2


class SearchTimeout(Exception):
    pass


class Engine:
    def __init__(self, level: Level, rng: random.Random | None = None):
        self.level = level
        self.rng = rng or random.Random()
        self.tt: dict[int, tuple] = {}
        self.killers = [[0, 0] for _ in range(MAX_PLY + 2)]
        self.history: dict[int, int] = {}
        self.nodes = 0
        self.deadline = 0.0
        self.stop_event: threading.Event | None = None
        self.last_depth = 0
        self.last_score = 0

    # ------------------------------------------------------------------ API
    def choose_move(
        self,
        board: Board,
        stop_event: threading.Event | None = None,
        time_limit: float | None = None,
        history: list[str] | None = None,
    ) -> int | None:
        """Chọn nước đi cho bên đang đến lượt. Trả về None nếu hết nước (chiếu hết/hòa cờ)."""
        board = board.copy()
        legal = board.legal_moves()
        if not legal:
            return None
        if len(legal) == 1:
            return legal[0]

        lv = self.level
        # Sách khai cuộc
        if history is not None and lv.book_plies:
            uci = book.pick(history, lv.book_plies, self.rng)
            if uci:
                for m in legal:
                    if move_to_uci(m) == uci:
                        return m

        limit = lv.move_time if time_limit is None else min(lv.move_time, time_limit)
        self.deadline = time.perf_counter() + max(0.05, limit)
        self.stop_event = stop_event
        self.nodes = 0
        self.killers = [[0, 0] for _ in range(MAX_PLY + 2)]
        self.history = {}
        if len(self.tt) > 400_000:
            self.tt.clear()

        try:
            if lv.root_scoring:
                return self._choose_with_noise(board, legal)
            return self._iterative_deepening(board, legal)
        except SearchTimeout:
            return self.rng.choice(legal)

    def hint(self, board: Board, stop_event=None, seconds: float = 2.0, history=None) -> int | None:
        """Gợi ý nước đi tốt (dùng tìm kiếm đầy đủ, không nhiễu)."""
        saved = self.level
        from .constants import get_level
        self.level = get_level("hard")
        try:
            return self.choose_move(board, stop_event, seconds, history)
        finally:
            self.level = saved

    # ------------------------------------------------------- bot yếu / vừa
    def _choose_with_noise(self, board: Board, legal: list[int]) -> int:
        lv = self.level
        # Đôi khi đi bừa (người mới chơi hay mắc lỗi)
        if lv.blunder and self.rng.random() < lv.blunder:
            return self.rng.choice(legal)

        scored: list[tuple[float, int]] = []
        try:
            for m in self._order(board, legal, 0, 0):
                board.make_move(m)
                try:
                    score = -self._negamax(board, lv.depth - 1, -INF, INF, 1, True)
                finally:
                    board.unmake_move()
                scored.append((score, m))
        except SearchTimeout:
            if not scored:
                return self.rng.choice(legal)
        best_move, best_val = legal[0], -INF * 2
        for score, m in scored:
            val = score + self.rng.gauss(0, lv.noise)
            if val > best_val:
                best_val, best_move = val, m
        return best_move

    # ----------------------------------------------------- bot mạnh (khó+)
    def _iterative_deepening(self, board: Board, legal: list[int]) -> int:
        lv = self.level
        start = time.perf_counter()
        budget = self.deadline - start
        best = legal[0]
        pv = 0
        for depth in range(1, lv.depth + 1):
            try:
                score, move = self._search_root(board, legal, depth, pv)
            except SearchTimeout:
                break
            best, pv = move, move
            self.last_depth, self.last_score = depth, score
            if abs(score) > MATE - 200:
                break
            # Nếu đã dùng quá nửa thời gian thì độ sâu kế tiếp khó kịp hoàn thành
            if time.perf_counter() - start > budget * 0.45:
                break
        return best

    def _search_root(self, board: Board, moves: list[int], depth: int, pv: int):
        alpha, beta = -INF, INF
        best = moves[0]
        for i, m in enumerate(self._order(board, moves, pv, 0)):
            board.make_move(m)
            try:
                if i == 0:
                    score = -self._negamax(board, depth - 1, -beta, -alpha, 1, True)
                else:
                    score = -self._negamax(board, depth - 1, -alpha - 1, -alpha, 1, True)
                    if score > alpha:
                        score = -self._negamax(board, depth - 1, -beta, -alpha, 1, True)
            finally:
                board.unmake_move()
            if score > alpha:
                alpha, best = score, m
        return alpha, best

    # ------------------------------------------------------------- tìm kiếm
    def _check_time(self) -> None:
        if self.stop_event is not None and self.stop_event.is_set():
            raise SearchTimeout()
        if time.perf_counter() > self.deadline:
            raise SearchTimeout()

    def _order(self, board: Board, moves: list[int], tt_move: int, ply: int) -> list[int]:
        sqs = board.squares
        killers = self.killers[ply]
        hist = self.history
        scored = []
        for m in moves:
            if m == tt_move:
                sc = 10_000_000
            else:
                victim = sqs[(m >> 6) & 63]
                mover = sqs[m & 63]
                if victim:
                    sc = 1_000_000 + 10 * abs(victim) - abs(mover)
                elif (m >> 12) & 7:
                    sc = 900_000 + ((m >> 12) & 7)
                elif abs(mover) == PAWN and (m & 7) != ((m >> 6) & 7):
                    sc = 1_000_000 + 9  # bắt tốt qua đường
                elif m == killers[0]:
                    sc = 800_000
                elif m == killers[1]:
                    sc = 790_000
                else:
                    sc = hist.get(m, 0)
            scored.append((sc, m))
        scored.sort(reverse=True)
        return [m for _, m in scored]

    def _negamax(self, board: Board, depth: int, alpha: int, beta: int, ply: int, null_ok: bool) -> int:
        self.nodes += 1
        if (self.nodes & 511) == 0:
            self._check_time()

        if board.halfmove >= 100 or board.repetition_count() >= 1:
            return 0

        in_check = board.in_check()
        if in_check:
            depth += 1
        if depth <= 0 or ply >= MAX_PLY:
            if self.level.quiescence:
                return self._quiesce(board, alpha, beta, ply, 0)
            return evaluate(board)

        # Bảng băm
        key = board.key
        tt_move = 0
        entry = self.tt.get(key)
        if entry is not None:
            e_depth, e_flag, e_score, e_move = entry
            tt_move = e_move
            if e_depth >= depth:
                if e_score > MATE - 1000:
                    e_score -= ply
                elif e_score < -MATE + 1000:
                    e_score += ply
                if e_flag == EXACT:
                    return e_score
                if e_flag == LOWER and e_score > alpha:
                    alpha = e_score
                elif e_flag == UPPER and e_score < beta:
                    beta = e_score
                if alpha >= beta:
                    return e_score

        # Null-move pruning
        if null_ok and depth >= 3 and not in_check and beta < MATE - 1000 and board.has_non_pawn_material(board.turn):
            board.make_null()
            try:
                score = -self._negamax(board, depth - 3, -beta, -beta + 1, ply + 1, False)
            finally:
                board.unmake_null()
            if score >= beta:
                return beta

        orig_alpha = alpha
        best_score = -INF
        best_move = 0
        legal = 0
        sqs = board.squares
        for m in self._order(board, board.pseudo_moves(), tt_move, ply):
            quiet = sqs[(m >> 6) & 63] == 0 and not ((m >> 12) & 7)
            if quiet and abs(sqs[m & 63]) == PAWN and (m & 7) != ((m >> 6) & 7):
                quiet = False  # bắt tốt qua đường
            board.make_move(m)
            if board.last_mover_in_check():
                board.unmake_move()
                continue
            legal += 1
            try:
                if legal == 1:
                    score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1, True)
                else:
                    r = 0
                    if depth >= 3 and legal > 4 and quiet and not in_check:
                        r = 2 if legal > 10 else 1
                    score = -self._negamax(board, depth - 1 - r, -alpha - 1, -alpha, ply + 1, True)
                    if score > alpha and r:
                        score = -self._negamax(board, depth - 1, -alpha - 1, -alpha, ply + 1, True)
                    if alpha < score < beta:
                        score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1, True)
            finally:
                board.unmake_move()

            if score > best_score:
                best_score, best_move = score, m
                if score > alpha:
                    alpha = score
                    if alpha >= beta:
                        if quiet:
                            k = self.killers[ply]
                            if k[0] != m:
                                k[1] = k[0]
                                k[0] = m
                            self.history[m] = self.history.get(m, 0) + depth * depth
                        break

        if legal == 0:
            return -MATE + ply if in_check else 0

        flag = EXACT
        if best_score <= orig_alpha:
            flag = UPPER
        elif best_score >= beta:
            flag = LOWER
        store = best_score
        if store > MATE - 1000:
            store += ply
        elif store < -MATE + 1000:
            store -= ply
        self.tt[key] = (depth, flag, store, best_move)
        return best_score

    def _quiesce(self, board: Board, alpha: int, beta: int, ply: int, qdepth: int) -> int:
        self.nodes += 1
        if (self.nodes & 511) == 0:
            self._check_time()
        stand = evaluate(board)
        if stand >= beta:
            return stand
        if stand > alpha:
            alpha = stand
        if qdepth >= 8 or ply >= MAX_PLY:
            return stand

        sqs = board.squares
        moves = board.pseudo_moves(captures_only=True)
        scored = []
        for m in moves:
            victim = abs(sqs[(m >> 6) & 63])
            if victim == 0:
                victim = PAWN  # bắt tốt qua đường hoặc phong cấp
            scored.append((10 * victim - abs(sqs[m & 63]) + (((m >> 12) & 7) * 10), m))
        scored.sort(reverse=True)

        for sc, m in scored:
            promo = (m >> 12) & 7
            if not promo:
                victim_val = PIECE_VALUE[abs(sqs[(m >> 6) & 63]) or PAWN]
                if stand + victim_val + 200 < alpha:  # delta pruning
                    continue
            board.make_move(m)
            if board.last_mover_in_check():
                board.unmake_move()
                continue
            try:
                score = -self._quiesce(board, -beta, -alpha, ply + 1, qdepth + 1)
            finally:
                board.unmake_move()
            if score >= beta:
                return score
            if score > alpha:
                alpha = score
        return alpha
