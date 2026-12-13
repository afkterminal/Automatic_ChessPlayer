import io
from pathlib import Path
import tempfile
import unittest
import threading
import time
import subprocess
import sys
from unittest.mock import Mock, patch

import chess
import chess.engine
import chess.pgn

from sparring.core import (GameSession, Settings, choose_move, engine_path, evaluation_text,
                           EngineManager, StaleEngineResult, strength_label, engine_manager)


class RulesAndLogging(unittest.TestCase):
    def test_beginner_validation_and_search_limits(self):
        for skill in (0, 19):
            settings = Settings(elo=800, beginner=True, skill_level=skill, beginner_depth=3)
            self.assertIn('no Elo estimate', strength_label(settings))
            engine = Mock()
            manager = EngineManager(lambda: engine)
            self.addCleanup(manager.close)
            with patch('sparring.core.engine_manager', manager):
                choose_move(chess.Board(), settings)
            options = engine.configure.call_args.args[0]
            self.assertEqual(options['Threads'], 1)
            self.assertEqual(options['Skill Level'], skill)
            self.assertFalse(options['UCI_LimitStrength'])
            self.assertEqual(engine.play.call_args.args[1].depth, 3)
        for kwargs in ({'skill_level': 20}, {'skill_level': -1}, {'beginner_depth': 0},
                       {'analysis_threads': 0}, {'analysis_hash_mb': 0}, {'full_strength': True}):
            with self.assertRaises(ValueError):
                Settings(beginner=True, **kwargs)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def test_illegal_input_does_not_change_board_or_pgn(self):
        game = GameSession(self.folder, chess.BLACK)
        before = game.path.read_text()
        for text in ('e2e5', 'garbage', '0000', 'e7e5'):
            with self.assertRaises(ValueError):
                game.parse_opponent(text)
        self.assertEqual(game.board, chess.Board())
        self.assertEqual(game.path.read_text(), before)

    def test_coaching_accepts_san_for_both_sides_and_rejects_bad_notation(self):
        game = GameSession(self.folder, chess.WHITE)
        for text in ('e4', 'e5', 'Nf3', 'Nc6'):
            game.push(game.parse_opponent(text, allow_own_moves=True))
        self.assertEqual([move.uci() for move in game.board.move_stack], ['e2e4', 'e7e5', 'g1f3', 'b8c6'])
        before = game.board.fen()
        with self.assertRaises(ValueError):
            game.parse_opponent('Nf9', allow_own_moves=True)
        self.assertEqual(game.board.fen(), before)

    def test_full_game_and_pgn_replay(self):
        game = GameSession(self.folder, chess.BLACK)
        for index, text in enumerate(('f2f3', 'e7e5', 'g2g4', 'd8h4')):
            move = game.parse_opponent(text) if index % 2 == 0 else chess.Move.from_uci(text)
            game.push(move)
            self.assertTrue(game.path.exists())
            loaded = chess.pgn.read_game(io.StringIO(game.path.read_text()))
            self.assertEqual(loaded.end().board().fen(), game.board.fen())
        self.assertEqual(loaded.headers['Result'], '0-1')
        self.assertEqual(loaded.headers['Termination'], 'checkmate')
        game.finish('abandoned: stopped')
        self.assertEqual(game.game.headers['Termination'], 'checkmate')

    def test_turns_and_promotions(self):
        game = GameSession(self.folder, chess.WHITE)
        with self.assertRaisesRegex(ValueError, 'bot'):
            game.parse_opponent('e2e4')
        promotion = GameSession(self.folder, chess.BLACK,
                                board=chess.Board('7k/4P3/8/8/8/8/8/K7 w - - 0 1'))
        with self.assertRaises(ValueError):
            promotion.parse_opponent('e7e8')
        promotion.push(promotion.parse_opponent('e7e8n'))
        self.assertEqual(promotion.board.piece_at(chess.E8).piece_type, chess.KNIGHT)

    def test_castling_en_passant_and_draw(self):
        game = GameSession(self.folder, chess.BLACK,
                           board=chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1'))
        game.push(game.parse_opponent('e1g1'))
        self.assertEqual(game.board.piece_at(chess.F1).piece_type, chess.ROOK)
        game = GameSession(self.folder, chess.BLACK,
                           board=chess.Board('7k/8/8/3pP3/8/8/8/K7 w - d6 0 1'))
        game.push(game.parse_opponent('e5d6'))
        self.assertIsNone(game.board.piece_at(chess.D5))
        game = GameSession(self.folder, chess.BLACK)
        for text in ('g1f3 g8f6 f3g1 f6g8 ' * 2).split():
            game.push(chess.Move.from_uci(text))
        self.assertEqual(game.game.headers['Result'], '1/2-1/2')

    def test_unique_files_and_aborted_result(self):
        one = GameSession(self.folder, chess.WHITE)
        two = GameSession(self.folder, chess.WHITE)
        one.finish('abandoned: stopped')
        self.assertNotEqual(one.path, two.path)
        loaded = chess.pgn.read_game(io.StringIO(one.path.read_text()))
        self.assertEqual(loaded.headers['Result'], '*')
        self.assertEqual(loaded.headers['Termination'], 'abandoned: stopped')

    def test_settings_and_evaluation(self):
        for elo in (1320, 2000, 3190):
            self.assertEqual(Settings(elo).elo, elo)
        for kwargs in ({'elo': 1319}, {'elo': 3191}, {'key_delay_ms': 0}, {'move_time': 0}):
            with self.assertRaises(ValueError):
                Settings(**kwargs)
        self.assertEqual(evaluation_text(chess.engine.PovScore(chess.engine.Cp(50), chess.BLACK)),
                         '-0.50 pawns (White POV)')
        self.assertIn('Mate +2', evaluation_text(chess.engine.PovScore(chess.engine.Mate(2), chess.WHITE)))

    @unittest.skipUnless(engine_path().is_file(), 'Stockfish not downloaded')
    def test_live_engine_app_search_at_elo_limits(self):
        board = chess.Board()
        for elo in (1320, 2000, 3190):
            result = choose_move(board, Settings(elo=elo, move_time=0.05))
            self.assertIn(result.move, board.legal_moves)
            self.assertIn('score', result.info)

    @unittest.skipUnless(engine_path().is_file(), 'Stockfish not downloaded')
    def test_command_line_caller_exits_with_managed_engine(self):
        result = subprocess.run([sys.executable, '-c',
            'import chess; from sparring.core import choose_move,Settings; '
            'print(choose_move(chess.Board(),Settings(move_time=0.05)).move)'],
            capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(chess.Move.from_uci(result.stdout.strip()), chess.Board().legal_moves)


class EngineManagerTests(unittest.TestCase):
    def test_reuses_engine_and_reset_closes_it(self):
        engines = [Mock(), Mock()]
        factory = Mock(side_effect=engines)
        manager = EngineManager(factory)
        self.addCleanup(manager.close)
        self.assertEqual(manager.run(lambda engine: 1), 1)
        manager.run(lambda engine: 2, channel='analysis')
        factory.assert_called_once()
        manager.reset()
        engines[0].quit.assert_called_once()
        engines[0].close.assert_called_once()
        manager.run(lambda engine: 3)
        self.assertEqual(factory.call_count, 2)

    def test_error_closes_engine_even_if_quit_fails(self):
        engine = Mock()
        engine.quit.side_effect = RuntimeError('quit failed')
        manager = EngineManager(lambda: engine)
        def broken(_):
            raise ValueError('search failed')
        with self.assertRaisesRegex(ValueError, 'search failed'):
            manager.run(broken)
        engine.close.assert_called_once()
        manager.close()
        engine.close.assert_called_once()

    def test_newer_request_discards_running_result(self):
        entered, release = threading.Event(), threading.Event()
        manager = EngineManager(Mock)
        self.addCleanup(manager.close)
        values, errors = [], []
        def old_search(_):
            entered.set()
            if not release.wait(5):
                raise TimeoutError('test release missing')
            return 'old'
        def run(operation):
            try:
                values.append(manager.run(operation))
            except Exception as exc:
                errors.append(exc)
        first = threading.Thread(target=run, args=(old_search,))
        second = threading.Thread(target=run, args=(lambda _: 'new',))
        first.start()
        self.assertTrue(entered.wait(3))
        second.start()
        deadline = time.monotonic() + 3
        while manager._counter < 2 and time.monotonic() < deadline:
            release.wait(0.001)
        self.assertEqual(manager._counter, 2)
        release.set()
        first.join(3)
        second.join(3)
        self.assertFalse(first.is_alive() or second.is_alive())
        self.assertEqual(values, ['new'])
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], StaleEngineResult)

    def test_reset_during_search_discards_result_and_closes(self):
        entered, release = threading.Event(), threading.Event()
        engine = Mock()
        engine.quit.side_effect = release.set
        manager = EngineManager(lambda: engine)
        errors = []
        def operation(_):
            entered.set()
            release.wait(3)
            return 'stale'
        def worker():
            try:
                manager.run(operation)
            except Exception as exc:
                errors.append(exc)
        thread = threading.Thread(target=worker)
        thread.start()
        self.assertTrue(entered.wait(3))
        manager.reset()
        thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertIsInstance(errors[0], StaleEngineResult)
        engine.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
