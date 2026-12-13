from pathlib import Path
from types import SimpleNamespace
import tempfile
import gc
import os
import tkinter as tk
import unittest
from unittest.mock import patch

import chess
import chess.pgn

from sparring.app import App
from sparring.analysis import Candidate, PositionAnalysis
from sparring.analysis_ui import BOARD_PROFILE
from sparring.core import GameSession


@unittest.skipUnless(os.name == 'nt', 'Windows desktop board gestures')
class ManualBoardTests(unittest.TestCase):
    def close_app(self):
        self.app.close()
        self.app = None
        self.root = None
        gc.collect()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for context in (patch('sparring.app.data_root', return_value=Path(self.temp.name)),
                        patch('sparring.app.messagebox.showinfo'),
                        patch('sparring.app.windows.Hotkeys'),
                        patch('sparring.app.windows.list_windows', return_value=[])):
            context.start()
            self.addCleanup(context.stop)
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.app = App(self.root)
        self.addCleanup(self.close_app)
        self.app.practice_profile.set(BOARD_PROFILE)
        self.app.advice_only.set(True)
        self.analysis = patch.object(self.app, 'request_analysis').start()
        self.addCleanup(patch.stopall)

    def event(self, square):
        x, y = self.app.board_square_center(square)
        return SimpleNamespace(x=x, y=y)

    def click(self, square):
        event = self.event(square)
        self.app.board_press(event)
        self.app.board_release(event)

    def drag(self, source, target):
        self.app.board_press(self.event(source))
        self.app.board_drag(self.event(target))
        self.app.board_release(self.event(target))

    def recommendation(self, uci='g1f3', fen=None):
        return PositionAnalysis(fen or self.app.session.board.fen(),
                                (Candidate(uci, 'Nf3', '+0.20', 'Nf3 Nf6'),), '')

    def test_best_move_arrow_follows_white_and_black_orientation(self):
        for color in ('White', 'Black'):
            with self.subTest(color=color):
                self.app.color.set(color)
                self.app.new_game()
                self.app.current_analysis = self.recommendation()
                self.app.render()
                arrow, = self.app.canvas.find_withtag('best_move_arrow')
                expected = (*self.app.board_square_center(chess.G1),
                            *self.app.board_square_center(chess.F3))
                self.assertEqual(self.app.canvas.coords(arrow), list(expected))
                self.assertEqual(self.app.canvas.itemcget(arrow, 'fill'), '#d32f2f')
                self.assertEqual(self.app.canvas.itemcget(arrow, 'arrow'), 'last')

    def test_new_analysis_draws_arrow_without_changing_position(self):
        fen = self.app.session.board.fen()
        key = (self.app.epoch, self.app.analysis_generation, fen, 1.0, chess.WHITE)
        self.app.analysis_requested = key
        self.app.analysis_results.put((key, self.recommendation(), None))
        self.app.poll_analysis()
        self.assertTrue(self.app.canvas.find_withtag('best_move_arrow'))
        self.assertEqual(self.app.session.board.fen(), fen)
        self.drag(chess.E2, chess.E4)
        self.assertFalse(self.app.canvas.find_withtag('best_move_arrow'))

    def test_arrow_rejects_stale_illegal_and_empty_recommendations(self):
        for result in (self.recommendation(fen=chess.Board().mirror().fen()),
                       self.recommendation('e2e5'), self.recommendation('invalid'),
                       PositionAnalysis(self.app.session.board.fen(), (), '')):
            self.app.current_analysis = result
            self.app.draw_best_move_arrow()
            self.assertFalse(self.app.canvas.find_withtag('best_move_arrow'))

    def test_invalidating_analysis_removes_arrow_immediately(self):
        self.app.current_analysis = self.recommendation()
        self.app.draw_best_move_arrow()
        self.assertTrue(self.app.canvas.find_withtag('best_move_arrow'))
        self.app.invalidate_analysis()
        self.assertFalse(self.app.canvas.find_withtag('best_move_arrow'))

    def test_click_move_records_your_and_opponents_moves_and_analyzes(self):
        self.click(chess.E2)
        self.assertEqual(self.app.board_selected, chess.E2)
        self.click(chess.E4)
        self.assertEqual(self.app.session.board.peek().uci(), 'e2e4')
        self.assertIn('Black to move', self.app.board_turn.get())
        self.click(chess.C7)
        self.click(chess.C5)
        self.assertEqual(self.app.session.board.peek().uci(), 'c7c5')
        self.assertEqual(self.analysis.call_count, 2)

    def test_drag_move_changes_only_internal_board(self):
        self.app.active = True
        self.app.advice_only.set(False)  # Manual-board mode must independently prevent external input.
        with patch('sparring.app.windows.press') as press, patch('sparring.vision_ui.capture_game') as capture:
            self.drag(chess.E2, chess.E4)
            self.drag(chess.E7, chess.E5)
            press.assert_not_called()
            capture.assert_not_called()
        self.assertEqual(len(self.app.session.board.move_stack), 2)

    def test_illegal_drop_and_off_board_drop_preserve_board_and_pgn(self):
        before = self.app.session.path.read_text()
        self.drag(chess.E2, chess.E5)
        self.assertFalse(self.app.session.board.move_stack)
        self.assertIn('Illegal move', self.app.status.get())
        self.app.board_press(self.event(chess.E2))
        outside = SimpleNamespace(x=2, y=2)
        self.app.board_drag(outside)
        self.app.board_release(outside)
        self.assertEqual(self.app.session.path.read_text(), before)
        self.assertEqual(self.app.session.board, chess.Board())

    def test_black_orientation_maps_clicks_to_correct_squares(self):
        self.app.color.set('Black')
        self.app.new_game()
        self.assertEqual(self.app.board_square_at(160, 80), chess.E2)
        self.drag(chess.E2, chess.E4)
        self.drag(chess.C7, chess.C5)
        self.assertEqual(self.app.session.board.peek().uci(), 'c7c5')

    def test_promotion_chooser_supports_underpromotion_and_cancel(self):
        self.app.session = GameSession(Path(self.temp.name), chess.WHITE,
                                       board=chess.Board('7k/4P3/8/8/8/8/8/K7 w - - 0 1'))
        self.app.render()
        with patch.object(self.app, 'choose_promotion', return_value=None):
            self.drag(chess.E7, chess.E8)
            self.assertFalse(self.app.session.board.move_stack)
        with patch.object(self.app, 'choose_promotion', return_value=chess.KNIGHT):
            self.drag(chess.E7, chess.E8)
        self.assertEqual(self.app.session.board.piece_at(chess.E8).piece_type, chess.KNIGHT)

    def test_castling_and_en_passant_are_recorded_by_gestures(self):
        self.app.session = GameSession(Path(self.temp.name), chess.WHITE,
                                       board=chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1'))
        self.app.render()
        self.drag(chess.E1, chess.G1)
        self.assertEqual(self.app.session.board.piece_at(chess.F1).piece_type, chess.ROOK)
        self.app.session = GameSession(Path(self.temp.name), chess.WHITE,
                                       board=chess.Board('7k/8/8/3pP3/8/8/8/K7 w - d6 0 1'))
        self.app.render()
        self.drag(chess.E5, chess.D6)
        self.assertIsNone(self.app.session.board.piece_at(chess.D5))

    def test_undo_updates_position_pgn_and_turn(self):
        self.drag(chess.E2, chess.E4)
        self.drag(chess.C7, chess.C5)
        self.app.undo_board_move()
        with self.app.session.path.open(encoding='utf-8') as stream:
            game = chess.pgn.read_game(stream)
        self.assertEqual([move.uci() for move in game.mainline_moves()], ['e2e4'])
        self.assertEqual(game.end().board().fen(), self.app.session.board.fen())
        self.assertIn('Black to move', self.app.board_turn.get())
        self.assertEqual(self.app.session.game.headers['Result'], '*')

    def test_changed_position_mid_gesture_cancels_stale_drop(self):
        self.app.board_press(self.event(chess.E2))
        self.app.session.push(chess.Move.from_uci('d2d4'))
        self.app.board_release(self.event(chess.E4))
        self.assertEqual([move.uci() for move in self.app.session.board.move_stack], ['d2d4'])
        self.assertIn('changed', self.app.status.get())

    def test_new_game_cancels_gesture_even_when_fen_is_identical(self):
        self.app.board_press(self.event(chess.E2))
        self.app.new_game()
        self.app.board_release(self.event(chess.E4))
        self.assertFalse(self.app.session.board.move_stack)
        self.assertIsNone(self.app.board_selected)

    def test_undo_reopens_a_checkmated_game(self):
        for source, target in ((chess.F2, chess.F3), (chess.E7, chess.E5),
                               (chess.G2, chess.G4), (chess.D8, chess.H4)):
            self.drag(source, target)
        self.assertEqual(self.app.session.game.headers['Result'], '0-1')
        self.app.undo_board_move()
        self.assertFalse(self.app.session.board.is_game_over(claim_draw=True))
        self.assertEqual(self.app.session.game.headers['Result'], '*')
        self.assertEqual(self.app.session.game.headers['Termination'], 'unterminated')
