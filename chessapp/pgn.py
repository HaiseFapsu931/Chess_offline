"""Xuất ván cờ ra định dạng PGN."""
from __future__ import annotations

from .board import WHITE
from .game import Game


def export_pgn(game: Game, human_name: str = "Người chơi") -> str:
    bot_name = f"Bot {game.level.name} (~{game.level.elo})"
    white = human_name if game.human_color == WHITE else bot_name
    black = bot_name if game.human_color == WHITE else human_name
    result = game.result or "*"
    if game.time_control:
        minutes, inc = game.time_control
        tc = f"{int(minutes * 60)}+{int(inc)}"
    else:
        tc = "-"
    headers = [
        ("Event", "Chess Offline"),
        ("Site", "Local"),
        ("Date", game.date.strftime("%Y.%m.%d")),
        ("Round", "-"),
        ("White", white),
        ("Black", black),
        ("Result", result),
        ("TimeControl", tc),
    ]
    out = [f'[{k} "{v}"]' for k, v in headers]
    out.append("")

    tokens: list[str] = []
    for i, san in enumerate(game.san_moves):
        if i % 2 == 0:
            tokens.append(f"{i // 2 + 1}.")
        tokens.append(san)
    tokens.append(result)

    line = ""
    for tok in tokens:
        if len(line) + len(tok) + 1 > 80:
            out.append(line)
            line = tok
        else:
            line = f"{line} {tok}".strip()
    if line:
        out.append(line)
    return "\n".join(out) + "\n"
