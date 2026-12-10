"""Controller regressions. Requires an interactive Windows desktop and Tcl/Tk."""
from pathlib import Path
import queue
import tempfile
import tkinter as tk
from unittest.mock import patch
import unittest

import chess
import chess.engine

from sparring.app import App
from sparring.core import Settings
from sparring.windows import Window


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.patches = [patch('sparring.app.data_root', return_value=Path(self.temp.name)),
                        patch('sparring.app.windows.Hotkeys'),
                        patch('sparring.app.windows.list_windows', return_value=[])]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f'Tcl/Tk desktop unavailable: {exc}')
        self.root.withdraw()
        self.app = App(self.root)
        self.addCleanup(self.app.close)
        self.app.target = Window(123, 456, 'Test game')

    def pending_move(self):
        move = chess.Move.from_uci('e2e4')
        self.app.pending = (chess.engine.PlayResult(move, None), Settings())
        self.app.active = True
        return move

    def test_commit_only_after_enter_and_not_before(self):
        move = self.pending_move()
        self.app.sending = True
        with patch('sparring.app.windows.press') as press:
            for _ in range(4):
                self.app.send_next()
                self.root.after_cancel(self.app.job)
                self.app.job = None
                self.assertEqual(len(self.app.session.board.move_stack), 0)
            self.app.send_next()
            self.assertEqual([call.args[1] for call in press.call_args_list], list('e2e4\n'))
        self.assertEqual(self.app.session.board.peek(), move)

    def test_focus_failure_does_not_commit_and_requires_recovery(self):
        self.pending_move()
        self.app.sending = True
        self.app.index = 2
        with patch('sparring.app.windows.press', side_effect=RuntimeError('Game lost focus')):
            self.app.send_next()
        self.assertFalse(self.app.active)
        self.assertTrue(self.app.recovery)
        self.assertFalse(self.app.session.board.move_stack)

    def test_pause_cancels_key_timer(self):
        self.pending_move()
        self.app.sending = True
        with patch('sparring.app.windows.press') as press:
            self.app.send_next()
            self.app.pause('Paused')
            self.app.send_next()
            self.assertEqual(press.call_count, 1)
        self.assertTrue(self.app.recovery)
        self.assertIsNone(self.app.job)

    def test_refresh_during_input_pauses_before_clearing_target(self):
        self.pending_move()
        self.app.sending = True
        self.app.index = 2
        self.app.refresh_windows()
        self.assertFalse(self.app.active)
        self.assertTrue(self.app.recovery)
        self.assertIsNone(self.app.target)

    def test_stop_discards_stale_engine_reply(self):
        previous = self.app.epoch
        self.app.stop()
        self.app.results.put((previous, chess.engine.PlayResult(chess.Move.from_uci('e2e4'), None), Settings(), None))
        self.app.poll()
        self.assertTrue(self.app.stopped)
        self.assertIsNone(self.app.pending)
        self.assertFalse(self.app.session.board.move_stack)

    def test_reset_changes_side_and_does_not_reuse_search(self):
        previous = self.app.epoch
        old_file = self.app.session.path
        self.app.color.set('Black')
        self.app.new_game()
        self.assertEqual(self.app.session.bot_color, chess.BLACK)
        self.assertGreater(self.app.epoch, previous)
        self.assertNotEqual(self.app.session.path, old_file)
        self.assertTrue(old_file.exists())


if __name__ == '__main__':
    unittest.main()
