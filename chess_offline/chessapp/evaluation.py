"""Hàm đánh giá thế cờ: vật chất + bảng vị trí quân (PST) + vài yếu tố bổ trợ.

Điểm trả về tính theo centipawn, theo góc nhìn của bên đang đến lượt.
"""
from __future__ import annotations

from .board import BISHOP, BLACK, KING, KNIGHT, PAWN, QUEEN, ROOK, WHITE, Board

PIECE_VALUE = [0, 100, 320, 330, 500, 900, 0]

# Các bảng dưới đây viết theo góc nhìn quân trắng, hàng đầu tiên là hàng 8.
_PST_RAW = {
    PAWN: [
        0, 0, 0, 0, 0, 0, 0, 0,
        50, 50, 50, 50, 50, 50, 50, 50,
        10, 10, 20, 30, 30, 20, 10, 10,
        5, 5, 10, 25, 25, 10, 5, 5,
        0, 0, 0, 20, 20, 0, 0, 0,
        5, -5, -10, 0, 0, -10, -5, 5,
        5, 10, 10, -20, -20, 10, 10, 5,
        0, 0, 0, 0, 0, 0, 0, 0,
    ],
    KNIGHT: [
        -50, -40, -30, -30, -30, -30, -40, -50,
        -40, -20, 0, 0, 0, 0, -20, -40,
        -30, 0, 10, 15, 15, 10, 0, -30,
        -30, 5, 15, 20, 20, 15, 5, -30,
        -30, 0, 15, 20, 20, 15, 0, -30,
        -30, 5, 10, 15, 15, 10, 5, -30,
        -40, -20, 0, 5, 5, 0, -20, -40,
        -50, -40, -30, -30, -30, -30, -40, -50,
    ],
    BISHOP: [
        -20, -10, -10, -10, -10, -10, -10, -20,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 5, 10, 10, 5, 0, -10,
        -10, 5, 5, 10, 10, 5, 5, -10,
        -10, 0, 10, 10, 10, 10, 0, -10,
        -10, 10, 10, 10, 10, 10, 10, -10,
        -10, 5, 0, 0, 0, 0, 5, -10,
        -20, -10, -10, -10, -10, -10, -10, -20,
    ],
    ROOK: [
        0, 0, 0, 0, 0, 0, 0, 0,
        5, 10, 10, 10, 10, 10, 10, 5,
        -5, 0, 0, 0, 0, 0, 0, -5,
        -5, 0, 0, 0, 0, 0, 0, -5,
        -5, 0, 0, 0, 0, 0, 0, -5,
        -5, 0, 0, 0, 0, 0, 0, -5,
        -5, 0, 0, 0, 0, 0, 0, -5,
        0, 0, 0, 5, 5, 0, 0, 0,
    ],
    QUEEN: [
        -20, -10, -10, -5, -5, -10, -10, -20,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 5, 5, 5, 5, 0, -10,
        -5, 0, 5, 5, 5, 5, 0, -5,
        0, 0, 5, 5, 5, 5, 0, -5,
        -10, 5, 5, 5, 5, 5, 0, -10,
        -10, 0, 5, 0, 0, 0, 0, -10,
        -20, -10, -10, -5, -5, -10, -10, -20,
    ],
}
_KING_MID = [
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    20, 20, 0, 0, 0, 0, 20, 20,
    20, 30, 10, 0, 0, 10, 30, 20,
]
_KING_END = [
    -50, -40, -30, -20, -20, -30, -40, -50,
    -30, -20, -10, 0, 0, -10, -20, -30,
    -30, -10, 20, 30, 30, 20, -10, -30,
    -30, -10, 30, 40, 40, 30, -10, -30,
    -30, -10, 30, 40, 40, 30, -10, -30,
    -30, -10, 20, 30, 30, 20, -10, -30,
    -30, -30, 0, 0, 0, 0, -30, -30,
    -50, -30, -30, -30, -30, -30, -30, -50,
]


def _white_idx(s: int) -> int:
    return (7 - (s >> 3)) * 8 + (s & 7)


def _black_idx(s: int) -> int:
    return s  # (rank * 8 + file) của bảng đã được lật gương


# TABLE[piece + 6][sq] = điểm (đã mang dấu: trắng +, đen -)
TABLE: list[list[int]] = [[0] * 64 for _ in range(13)]
for _t, _tbl in _PST_RAW.items():
    for _s in range(64):
        TABLE[_t + 6][_s] = PIECE_VALUE[_t] + _tbl[_white_idx(_s)]
        TABLE[-_t + 6][_s] = -(PIECE_VALUE[_t] + _tbl[_black_idx(_s)])

KING_MID_W = [_KING_MID[_white_idx(s)] for s in range(64)]
KING_END_W = [_KING_END[_white_idx(s)] for s in range(64)]
KING_MID_B = [_KING_MID[_black_idx(s)] for s in range(64)]
KING_END_B = [_KING_END[_black_idx(s)] for s in range(64)]

# Giá trị dùng để ước lượng giai đoạn ván cờ (không tính Tốt, Vua)
_PHASE = [0, 0, 320, 330, 500, 900, 0]

BISHOP_PAIR = 30
TEMPO = 10


def evaluate(board: Board) -> int:
    sqs = board.squares
    score = 0
    npm = 0
    wb = bb = 0
    for s in range(64):
        p = sqs[s]
        if p:
            score += TABLE[p + 6][s]
            if p > 0:
                npm += _PHASE[p]
                if p == BISHOP:
                    wb += 1
            else:
                npm += _PHASE[-p]
                if p == -BISHOP:
                    bb += 1
    if wb >= 2:
        score += BISHOP_PAIR
    if bb >= 2:
        score -= BISHOP_PAIR

    # Vua: nội suy giữa trung cuộc và tàn cuộc
    if npm >= 3200:
        e = 0.0
    elif npm <= 1200:
        e = 1.0
    else:
        e = (3200 - npm) / 2000.0
    wk, bk = board.king_pos
    score += int((1 - e) * KING_MID_W[wk] + e * KING_END_W[wk])
    score -= int((1 - e) * KING_MID_B[bk] + e * KING_END_B[bk])

    if board.turn == WHITE:
        return score + TEMPO
    return -score + TEMPO
