import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chessapp.web.session import Session, SessionError  # noqa: E402


def wait_for(cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


class SessionTests(unittest.TestCase):
    def test_state_without_game(self):
        self.assertFalse(Session().state()["game"])

    def test_play_and_bot_reply(self):
        s = Session()
        s.new_game("white", "beginner", None)
        st = s.state()
        self.assertEqual(len(st["legal"]), 20)
        json.dumps(st)  # phải serialize được
        s.move(12, 28)  # e2-e4
        self.assertTrue(wait_for(lambda: len(s.state()["san"]) == 2))
        self.assertEqual(s.state()["san"][0], "e4")
        with self.assertRaises(SessionError):
            s.move(0, 63)

    def test_black_bot_moves_first(self):
        s = Session()
        s.new_game("black", "easy", None)
        self.assertTrue(wait_for(lambda: len(s.state()["san"]) == 1))
        self.assertEqual(s.state()["human_color"], -1)

    def test_undo_and_timed(self):
        s = Session()
        s.new_game("white", "beginner", None)
        s.move(12, 28)
        wait_for(lambda: len(s.state()["san"]) == 2)
        s.undo()
        self.assertEqual(s.state()["san"], [])
        s.new_game("white", "beginner", {"minutes": 1, "inc": 0})
        with self.assertRaises(SessionError):
            s.undo()
        self.assertTrue(s.state()["timed"])

    def test_hint_resign_pgn(self):
        s = Session()
        s.new_game("white", "beginner", None)
        s.hint()
        self.assertIsNotNone(s.state()["hint"])
        s.move(12, 28)
        wait_for(lambda: len(s.state()["san"]) == 2)
        self.assertIn("1. e4", s.pgn())
        s.resign()
        st = s.state()
        self.assertTrue(st["over"])
        self.assertEqual(st["result"], "0-1")


if __name__ == "__main__":
    unittest.main()
