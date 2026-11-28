import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chessapp.board import BLACK, WHITE, Board, parse_square, move_to_uci, make_move_int, QUEEN  # noqa: E402
from chessapp.game import Game  # noqa: E402
from chessapp.constants import get_level  # noqa: E402
from chessapp import book  # noqa: E402


def perft(b: Board, depth: int) -> int:
    if depth == 0:
        return 1
    n = 0
    for m in b.pseudo_moves():
        b.make_move(m)
        if not b.last_mover_in_check():
            n += perft(b, depth - 1)
        b.unmake_move()
    return n


class PerftTests(unittest.TestCase):
    CASES = [
        ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", 3, 8902),
        ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862),
        ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 3, 2812),
        ("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 3, 9467),
        ("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 3, 62379),
    ]

    def test_perft(self):
        for fen, depth, expected in self.CASES:
            b = Board(fen)
            self.assertEqual(perft(b, depth), expected, fen)
            self.assertEqual(b.get_fen(), Board(fen).get_fen())
            self.assertEqual(b.key, b._compute_key())


class RuleTests(unittest.TestCase):
    def test_fen_roundtrip(self):
        fen = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
        self.assertEqual(Board(fen).get_fen(), fen)

    def test_san_basic(self):
        b = Board()
        self.assertEqual(b.san(b.parse_uci("e2e4")), "e4")
        self.assertEqual(b.san(b.parse_uci("g1f3")), "Nf3")

    def test_san_castle_check_mate(self):
        b = Board("3k4/8/8/8/8/8/8/R3K2R w KQ - 0 1")
        self.assertEqual(b.san(b.parse_uci("e1g1")), "O-O")
        self.assertEqual(b.san(b.parse_uci("e1c1")), "O-O-O+")
        b = Board("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1")
        self.assertEqual(b.san(b.parse_uci("a1a8")), "Ra8#")

    def test_san_disambiguation(self):
        b = Board("4k3/8/8/8/8/8/K7/R6R w - - 0 1")
        self.assertEqual(b.san(b.parse_uci("a1d1")), "Rad1")  # cả hai xe đều tới được d1
        self.assertEqual(b.san(b.parse_uci("h1d1")), "Rhd1")

    def test_en_passant_and_undo(self):
        b = Board("rnbqkbnr/ppp1pppp/8/8/3pP3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 3")
        fen = b.get_fen()
        m = b.parse_uci("d4e3")
        self.assertIsNotNone(m)
        b.make_move(m)
        self.assertEqual(b.squares[parse_square("e4")], 0)
        b.unmake_move()
        self.assertEqual(b.get_fen(), fen)

    def test_promotion(self):
        b = Board("8/P6k/8/8/8/8/8/K7 w - - 0 1")
        self.assertIsNotNone(b.parse_uci("a7a8q"))
        self.assertIsNotNone(b.parse_uci("a7a8n"))
        self.assertIsNone(b.parse_uci("a7a8"))

    def test_cannot_castle_through_check(self):
        b = Board("4k3/8/8/8/8/8/5r2/4K2R w K - 0 1")
        self.assertIsNone(b.parse_uci("e1g1"))

    def test_insufficient_material(self):
        self.assertTrue(Board("8/8/8/4k3/8/8/8/4KB2 w - - 0 1").insufficient_material())
        self.assertFalse(Board("8/8/8/4k3/8/8/4P3/4K3 w - - 0 1").insufficient_material())


class GameTests(unittest.TestCase):
    def test_fools_mate(self):
        g = Game(WHITE, get_level("easy"))
        for u in ("f2f3", "e7e5", "g2g4", "d8h4"):
            g.push(g.board.parse_uci(u))
        self.assertTrue(g.over)
        self.assertEqual(g.result, "0-1")
        self.assertEqual(g.san_moves[-1], "Qh4#")

    def test_threefold(self):
        g = Game(WHITE, get_level("easy"))
        for _ in range(2):
            for u in ("g1f3", "g8f6", "f3g1", "f6g8"):
                g.push(g.board.parse_uci(u))
        self.assertTrue(g.over)
        self.assertEqual(g.result, "1/2-1/2")

    def test_undo(self):
        g = Game(WHITE, get_level("easy"))
        start = g.board.get_fen()
        g.push(g.board.parse_uci("e2e4"))
        g.push(g.board.parse_uci("e7e5"))
        g.undo(2)
        self.assertEqual(g.board.get_fen(), start)
        self.assertEqual(g.san_moves, [])

    def test_book_lines_are_legal(self):
        for line in book.LINES:
            b = Board()
            for u in line:
                m = b.parse_uci(u)
                self.assertIsNotNone(m, f"{u} bất hợp lệ trong {line}")
                b.make_move(m)


if __name__ == "__main__":
    unittest.main()
