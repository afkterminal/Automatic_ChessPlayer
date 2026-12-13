"""Controller regressions. Requires an interactive Windows desktop and Tcl/Tk."""
from pathlib import Path
import queue
import os
import json
import gc
import tempfile
import tkinter as tk
from unittest.mock import patch
import unittest

import chess
import chess.engine

from sparring.app import App
from sparring.core import Settings
from sparring.windows import Window
from sparring.analysis_ui import BOT_PROFILE, LIVE_PROFILE, BOARD_PROFILE
from sparring.analysis import Candidate, PositionAnalysis
from sparring.vision import VisionError


@unittest.skipUnless(os.name == 'nt', 'Windows desktop controller')
class ControllerTests(unittest.TestCase):
    def test_automatic_typing_decline_prevents_search_and_input(self):
        self.app.active = True
        with (patch('sparring.app.messagebox.askyesno', return_value=False) as confirm,
              patch('sparring.app.choose_move') as choose,
              patch('sparring.app.windows.press') as press):
            self.app.maybe_play()
            self.assertTrue(self.app.advice_only.get())
            self.assertFalse(self.app.active)
            confirm.assert_called_once()
            choose.assert_not_called()
            press.assert_not_called()

    def test_automatic_typing_confirmation_once_per_session_and_not_saved(self):
        with patch('sparring.app.messagebox.askyesno', return_value=True) as confirm:
            self.app.change_play_mode()
            self.assertTrue(self.app.typing_confirmed)
            self.app.advice_only.set(True)
            self.app.change_play_mode()
            self.app.advice_only.set(False)
            self.app.change_play_mode()
            confirm.assert_called_once()
        self.assertNotIn('typing_confirmed', json.loads((self.app.home / 'settings.json').read_text()))

    def close_app(self):
        self.app.close()
        self.app = None
        self.root = None
        # Release Tk cycles on their owning thread, before later engine workers
        # can trigger cyclic collection on another thread.
        gc.collect()

    def test_first_run_notice_is_once_and_persisted_with_capture_off(self):
        self.assertTrue(self.app.first_run_notice_seen)
        saved = json.loads((self.app.home / 'settings.json').read_text())
        self.assertTrue(saved['first_run_notice_seen'])
        self.assertFalse(self.app.vision_enabled.get())
        with patch('sparring.app.messagebox.showinfo') as notice:
            self.app.show_first_run_notice()
            notice.assert_not_called()
            self.app.first_run_notice_seen = False
            self.app.show_first_run_notice()
            notice.assert_called_once()
            self.assertIn('Nothing is uploaded', notice.call_args.args[1])
        self.app.first_run_notice_seen = False
        self.app.load_settings()
        self.assertTrue(self.app.first_run_notice_seen)

    def test_start_live_view_leaves_manual_profile_and_opens_calibration(self):
        for profile in (BOARD_PROFILE, BOT_PROFILE):
            self.app.practice_profile.set(profile)
            with patch.object(self.app, 'calibrate_live_board') as calibrate:
                self.app.start_live_view()
                self.assertEqual(self.app.practice_profile.get(), LIVE_PROFILE)
                self.assertTrue(self.app.advice_only.get())
                calibrate.assert_called_once()

    def test_start_live_view_resumes_calibrated_reader(self):
        self.app.live_reader = object()
        self.app.live_target = (self.app.target.hwnd, self.app.target.pid)
        self.app.start_live_view()
        self.assertTrue(self.app.active)
        self.assertTrue(self.app.vision_enabled.get())

    def test_live_recovers_after_extended_occlusion_then_shows_reply_arrow(self):
        self.app.practice_profile.set(LIVE_PROFILE)
        self.app.active = True
        self.app.vision_enabled.set(True)
        with patch.object(self.app, 'request_analysis'):
            for _ in range(15):
                self.app.live_reading_error(VisionError('Board covered'))
            self.assertTrue(self.app.active)
            self.assertFalse(self.app.screen_verified)
            self.assertFalse(self.app.session.board.move_stack)
            after = self.app.session.board.copy()
            after.push_uci('e2e4')
            after.push_uci('c7c5')
            self.app.accept_vision(after.board_fen())
            with patch('sparring.vision.time.monotonic', return_value=self.app.vision_consensus.first_seen + 1):
                self.app.accept_vision(after.board_fen())
            self.assertEqual(self.app.session.board.fen(), after.fen())
            self.assertEqual(self.app.vision_failures, 0)
            key = (self.app.epoch, self.app.analysis_generation, after.fen(), 1, chess.WHITE)
            self.app.analysis_requested = key
            result = PositionAnalysis(after.fen(), (Candidate('g1f3', 'Nf3', '+0.2', ''),), '')
            self.app.analysis_results.put((key, result, None))
            self.app.poll_analysis()
            self.assertTrue(self.app.canvas.find_withtag('best_move_arrow'))
            self.app.pause('Paused')
            self.assertFalse(self.app.canvas.find_withtag('best_move_arrow'))

    def test_live_arrow_is_hidden_during_opponents_turn(self):
        self.app.practice_profile.set(LIVE_PROFILE)
        self.app.session.push(chess.Move.from_uci('e2e4'))
        self.app.screen_verified = True
        self.app.current_analysis = PositionAnalysis(self.app.session.board.fen(),
            (Candidate('c7c5', 'c5', '+0.2', ''),), '')
        self.app.render()
        self.assertFalse(self.app.canvas.find_withtag('best_move_arrow'))

    def test_live_change_hides_old_suggestion_until_confirmed(self):
        from unittest.mock import Mock
        self.app.practice_profile.set(LIVE_PROFILE)
        self.app.screen_verified = True
        self.app.current_analysis = Mock()
        self.app.advice_text.set('Old recommendation')
        after = self.app.session.board.copy()
        after.push_uci('e2e4')
        self.app.accept_vision(after.board_fen())
        self.assertFalse(self.app.screen_verified)
        self.assertIsNone(self.app.current_analysis)
        self.app.copy_best_input()
        self.assertIn('confirmed', self.app.status.get())

    def test_live_profile_never_sends_keyboard_input(self):
        self.pending_move()
        self.app.practice_profile.set(LIVE_PROFILE)
        self.app.advice_only.set(False)
        self.app.sending = True
        with patch('sparring.app.windows.press') as press, patch('sparring.app.windows.focus') as focus:
            self.app.begin_send()
            self.app.send_next()
            press.assert_not_called()
            focus.assert_not_called()

    def test_live_start_requires_calibration(self):
        self.app.practice_profile.set(LIVE_PROFILE)
        self.app.toggle()
        self.assertFalse(self.app.active)
        self.assertIn('calibrate', self.app.status.get().lower())

    def test_live_frames_automatically_record_both_sides_and_request_analysis(self):
        from sparring.board_reader import BoardReader
        from test_board_reader import board_image
        self.app.practice_profile.set(LIVE_PROFILE)
        self.app.advice_only.set(False)  # The read-only profile is independently enforced.
        self.app.vision_enabled.set(True)
        self.app.active = True
        reader = BoardReader().fit(board_image(self.app.session.board))
        after = self.app.session.board.copy()
        after.push_uci('e2e4')
        after.push_uci('c7c5')
        placement = reader.read(board_image(after, highlights=(chess.C7, chess.C5)))
        with patch.object(self.app, 'request_analysis') as analysis, patch('sparring.app.windows.press') as press:
            self.app.accept_vision(placement)
            self.assertFalse(self.app.session.board.move_stack)
            with patch('sparring.vision.time.monotonic', return_value=self.app.vision_consensus.first_seen + 1):
                self.app.accept_vision(placement)
            self.assertEqual(self.app.session.board.fen(), after.fen())
            self.assertIn('calibrated 2D board', self.app.session.node.comment)
            analysis.assert_called_once()
            press.assert_not_called()

    def test_live_worker_uses_local_reader_not_ollama(self):
        from unittest.mock import Mock
        from PIL import Image
        self.app.practice_profile.set(LIVE_PROFILE)
        self.app.active = True
        self.app.vision_enabled.set(True)
        self.app.live_reader = Mock()
        self.app.live_reader.read.return_value = self.app.session.board.board_fen()
        self.app.live_crop = (0, 0, 1, 1)
        self.app.live_target = (self.app.target.hwnd, self.app.target.pid)
        with (patch('sparring.vision_ui.capture_game', return_value=Image.new('RGB', (512, 512))) as capture,
              patch('sparring.vision_ui.read_position') as ollama):
            self.app.poll_vision()
            token, placement, error = self.app.vision_results.get(timeout=3)
            self.assertIsNone(error)
            self.assertEqual(placement, self.app.session.board.board_fen())
            self.assertFalse(capture.call_args.kwargs['require_foreground'])
            self.assertTrue(capture.call_args.kwargs['require_visible'])
            ollama.assert_not_called()

    def test_bot_practice_blocks_capture_and_keyboard_even_if_toggles_are_changed(self):
        self.pending_move()
        self.app.practice_profile.set(BOT_PROFILE)
        self.app.advice_only.set(False)
        self.app.vision_enabled.set(True)
        self.app.sending = True
        with (patch('sparring.app.windows.press') as press, patch('sparring.app.windows.focus') as focus,
              patch('sparring.vision_ui.capture_game') as capture):
            self.app.begin_send()
            self.app.send_next()
            self.app.poll_vision()
            press.assert_not_called()
            focus.assert_not_called()
            capture.assert_not_called()
        self.assertFalse(self.app.session.board.move_stack)

    def test_bot_practice_records_san_and_requests_live_analysis_without_window(self):
        self.app.practice_profile.set(BOT_PROFILE)
        self.app.target = None
        with patch.object(self.app, 'request_analysis') as analysis:
            for move in ('e4', 'c5'):
                self.app.observed_move.set(move)
                self.app.opponent_move()
            self.assertEqual(analysis.call_count, 2)
        self.assertEqual(self.app.session.board.peek().uci(), 'c7c5')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.patches = [patch('sparring.app.data_root', return_value=Path(self.temp.name)),
                        patch('sparring.app.messagebox.showinfo'),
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
        self.app.advice_only.set(False)
        self.addCleanup(self.close_app)
        self.app.target = Window(123, 456, 'Test game')

    def pending_move(self):
        move = chess.Move.from_uci('e2e4')
        self.app.pending = (chess.engine.PlayResult(move, None), Settings())
        self.app.active = True
        self.app.typing_confirmed = True  # Existing injection fixtures explicitly authorize typing.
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

    def test_vision_waits_for_confirmation_then_accepts_legal_opponent(self):
        self.app.session.push(chess.Move.from_uci('e2e4'))
        self.app.vision_enabled.set(True)
        self.app.active = True
        after = self.app.session.board.copy()
        after.push_uci('e7e5')
        with patch.object(self.app, 'maybe_play') as play:
            self.app.accept_vision(after.board_fen())
            self.assertEqual(len(self.app.session.board.move_stack), 1)
            with patch('sparring.vision.time.monotonic', return_value=self.app.vision_consensus.first_seen + 1):
                self.app.accept_vision(after.board_fen())
            self.assertEqual(self.app.session.board.peek().uci(), 'e7e5')
            self.assertTrue(self.app.screen_verified)
            play.assert_called_once()

    def test_vision_blocks_bot_until_position_verified(self):
        self.app.vision_enabled.set(True)
        self.app.active = True
        with patch('sparring.app.choose_move') as choose:
            self.app.maybe_play()
            choose.assert_not_called()
            self.assertFalse(self.app.thinking)

    def test_vision_three_invalid_positions_pause_without_move(self):
        self.app.vision_enabled.set(True)
        self.app.active = True
        board = chess.Board()
        board.push_uci('e2e4')  # It is the bot's turn: an unsolicited move must not be accepted.
        for _ in range(3):
            self.app.accept_vision(board.board_fen())
        self.assertFalse(self.app.active)
        self.assertFalse(self.app.session.board.move_stack)

    def test_full_strength_new_game_does_not_claim_2000_elo(self):
        self.app.full_strength.set(True)
        self.app.new_game()
        self.assertNotIn('WhiteElo', self.app.session.game.headers)
        self.assertEqual(self.app.session.game.headers['EngineStrength'], 'Full strength')

    def test_advice_mode_cannot_send_keys_or_commit_a_suggestion(self):
        self.pending_move()
        self.app.advice_only.set(True)
        self.app.sending = True
        with patch('sparring.app.windows.press') as press, patch('sparring.app.windows.focus') as focus:
            self.app.begin_send()
            self.app.send_next()
            press.assert_not_called()
            focus.assert_not_called()
        self.assertFalse(self.app.session.board.move_stack)

    def test_advice_mode_observes_users_own_screen_move(self):
        self.app.advice_only.set(True)
        self.app.active = True
        after = self.app.session.board.copy()
        after.push_uci('e2e4')
        with patch.object(self.app, 'maybe_play'):
            self.app.accept_vision(after.board_fen())
            with patch('sparring.vision.time.monotonic', return_value=self.app.vision_consensus.first_seen + 1):
                self.app.accept_vision(after.board_fen())
        self.assertEqual(self.app.session.board.peek().uci(), 'e2e4')
        self.assertEqual(self.app.session.board.turn, chess.BLACK)

    def test_current_game_sync_preserves_fen_and_starts_new_pgn(self):
        original = self.app.session.path
        board = chess.Board()
        board.push_uci('e2e4')
        board.push_uci('c7c5')
        with patch.object(self.app, 'request_analysis'):
            self.app.use_position(board)
        self.assertNotEqual(self.app.session.path, original)
        self.assertTrue(original.exists())
        self.assertEqual(self.app.session.board.fen(), board.fen())
        self.assertEqual(self.app.session.game.headers['SetUp'], '1')
        self.assertFalse(self.app.session.board.move_stack)

    def test_stale_analysis_does_not_replace_current_recommendation(self):
        old = (self.app.epoch, self.app.analysis_generation, self.app.session.board.fen(), 1, chess.WHITE)
        self.app.analysis_requested = old
        self.app.session.push(chess.Move.from_uci('e2e4'))
        self.app.analysis_results.put((old, None, RuntimeError('stale failure')))
        self.app.advice_text.set('Current position')
        self.app.poll_analysis()
        self.assertEqual(self.app.advice_text.get(), 'Current position')


if __name__ == '__main__':
    unittest.main()
