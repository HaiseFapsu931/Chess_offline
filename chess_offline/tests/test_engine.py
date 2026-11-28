import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chessapp.board import Board, move_to_uci  # noqa: E402
from chessapp.constants import LEVELS, get_level  # noqa: E402
from chessapp.engine import Engine  # noqa: E402


class EngineTests(unittest.TestCase):
    def test_mate_in_one_all_levels(self):
        for lv in LEVELS:
            if lv.blunder:
                continue  # bot yếu có xác suất đi bừa
            e = Engine(lv, random.Random(1))
            b = Board("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1")
            self.assertEqual(move_to_uci(e.choose_move(b, time_limit=1)), "a1a8", lv.name)

    def test_returns_legal_move(self):
        b = Board()
        for lv in LEVELS:
            e = Engine(lv, random.Random(2))
            m = e.choose_move(b, time_limit=0.3, history=[])
            self.assertIn(m, b.legal_moves())

    def test_no_move_when_mated(self):
        b = Board("R5k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1")
        self.assertIsNone(Engine(get_level("hard")).choose_move(b))

    def test_wins_free_queen(self):
        b = Board("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1")
        e = Engine(get_level("hard"))
        self.assertEqual(move_to_uci(e.choose_move(b, time_limit=1)), "d1d5")


if __name__ == "__main__":
    unittest.main()
