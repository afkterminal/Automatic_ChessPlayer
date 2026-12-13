import unittest
from unittest.mock import patch, Mock

import chess
import chess.engine

from sparring.analysis import analyze_position, review_text, validated_fen, move_action, winning_ideas, underdefended
from sparring.core import engine_path


class CoachingRules(unittest.TestCase):
    def test_defended_piece_is_not_reported_as_a_threat(self):
        board = chess.Board('7k/8/8/3p4/4P3/3P4/8/K7 w - - 0 1')
        self.assertFalse(underdefended(board, chess.E4, chess.WHITE))
        ideas = winning_ideas(board, [{'pv': [chess.Move.from_uci('e4d5')]}], chess.WHITE)
        self.assertFalse(any('Watch your' in idea for idea in ideas))
        board.remove_piece_at(chess.D3)
        self.assertTrue(underdefended(board, chess.E4, chess.WHITE))

    def test_cheap_capture_of_defended_queen_and_pinned_attacker(self):
        board = chess.Board('7k/8/8/3p4/4Q3/3P4/8/K7 w - - 0 1')
        self.assertTrue(underdefended(board, chess.E4, chess.WHITE))
        pinned = chess.Board('3k4/8/3p4/4Q3/8/8/8/K2R4 w - - 0 1')
        self.assertTrue(pinned.is_attacked_by(chess.BLACK, chess.E5))
        self.assertFalse(underdefended(pinned, chess.E5, chess.WHITE))

    def test_review_labels_use_probability_change_and_handle_missed_mate(self):
        before = chess.Board()
        move = chess.Move.from_uci('a2a3')
        best_move = chess.Move.from_uci('e2e4')
        def info(score):
            return {'pv': [best_move], 'score': chess.engine.PovScore(score, chess.WHITE)}
        saturated = review_text(before, move, info(chess.engine.Cp(2000)), info(chess.engine.Cp(1000)))
        self.assertIn('close to best', saturated)
        self.assertIn('modeled winning-chance loss', saturated)
        text = review_text(before, move, info(chess.engine.Mate(2)), info(chess.engine.Cp(100)))
        self.assertIn('Missed a mate in 2', text)
        black = before.copy()
        black.push_uci('e2e4')
        text = review_text(black, chess.Move.from_uci('a7a6'),
                          {'pv': [chess.Move.from_uci('e7e5')], 'score': chess.engine.PovScore(chess.engine.Mate(3), chess.BLACK)},
                          {'score': chess.engine.PovScore(chess.engine.Mate(-2), chess.BLACK)})
        self.assertIn('Missed a mate in 3', text)
        self.assertIn('Allowed a mate in 2', text)

    def test_analysis_threads_and_hash_are_configurable(self):
        from sparring.core import EngineManager
        engine = Mock()
        engine.options = {'UCI_Elo': Mock(min=1320, max=3190), 'UCI_LimitStrength': Mock()}
        engine.analyse.return_value = []
        manager = EngineManager(lambda: engine)
        self.addCleanup(manager.close)
        with patch('sparring.analysis.engine_manager', manager):
            analyze_position(chess.Board(), 0.05, chess.WHITE, threads=2, hash_mb=256)
        self.assertEqual(engine.configure.call_args.args[0], {'Threads': 2, 'Hash': 256})

    def test_winning_ideas_identify_mate_and_expected_reply(self):
        board = chess.Board('7k/5K2/6Q1/8/8/8/8/8 w - - 0 1')
        mate = chess.Move.from_uci('g6g7')
        ideas = winning_ideas(board, [{'pv': [mate], 'score': chess.engine.PovScore(chess.engine.Mate(1), chess.WHITE)}], chess.WHITE)
        self.assertIn('checkmate', ideas[0])
        self.assertIn('mating line', ideas[-1])
        board = chess.Board()
        ideas = winning_ideas(board, [{'pv': [chess.Move.from_uci('e2e4'), chess.Move.from_uci('c7c5')]}], chess.WHITE)
        self.assertIn('Expected bot reply: c5', ideas[1])

    def test_bot_threats_are_distinguished_from_user_plans(self):
        board = chess.Board()
        board.push_uci('e2e4')
        ideas = winning_ideas(board, [{'pv': [chess.Move.from_uci('e7e5'), chess.Move.from_uci('g1f3')]}], chess.WHITE)
        self.assertIn('Bot’s likely threat: e5', ideas[0])
        self.assertIn('Suggested response: Nf3', ideas[1])
    def test_full_fen_requires_history_and_rejects_illegal_positions(self):
        board = chess.Board()
        board.push_uci('e2e4')
        restored = validated_fen(board.fen(en_passant='fen'))
        self.assertEqual(restored.fen(), board.fen())
        self.assertEqual(restored.turn, chess.BLACK)
        for fen in (board.board_fen(), '8/8/8/8/8/8/8/8 w - - 0 1',
                    '7k/8/8/8/8/8/8/K7 w KQ - 0 1'):
            with self.assertRaises(ValueError):
                validated_fen(fen)

    def test_opponent_loss_is_from_opponents_perspective(self):
        before = chess.Board()
        before.push_uci('e2e4')
        move = chess.Move.from_uci('a7a6')
        best = {'pv': [chess.Move.from_uci('e7e5')],
                'score': chess.engine.PovScore(chess.engine.Cp(-20), chess.WHITE)}
        actual = {'score': chess.engine.PovScore(chess.engine.Cp(100), chess.WHITE)}
        text = review_text(before, move, best, actual)
        self.assertIn('1.20 pawns for the opponent', text)
        self.assertIn('a6 (a7a6)', text)
        self.assertIn('preferred e5', text)

    def test_mate_scores_are_not_reported_as_fabricated_centipawn_losses(self):
        before = chess.Board()
        move = chess.Move.from_uci('f2f3')
        best = {'pv': [chess.Move.from_uci('e2e4')],
                'score': chess.engine.PovScore(chess.engine.Cp(30), chess.WHITE)}
        actual = {'score': chess.engine.PovScore(chess.engine.Mate(-3), chess.WHITE)}
        text = review_text(before, move, best, actual)
        self.assertIn('Allowed a mate in 3', text)
        self.assertNotIn('Estimated loss', text)

    @unittest.skipUnless(engine_path().is_file(), 'Stockfish not downloaded')
    def test_live_analysis_returns_legal_candidates_and_review(self):
        board = chess.Board()
        board.push_uci('e2e4')
        board.push_uci('e7e5')
        result = analyze_position(board, 0.05, chess.WHITE)
        self.assertEqual(result.fen, board.fen())
        self.assertGreaterEqual(len(result.candidates), 1)
        self.assertLessEqual(len(result.candidates), 3)
        for line in result.candidates:
            self.assertIn(chess.Move.from_uci(line.uci), board.legal_moves)
            self.assertTrue(line.continuation)
        self.assertIn('Opponent played e5 (e7e5)', result.opponent_review)

    @unittest.skipUnless(engine_path().is_file(), 'Stockfish not downloaded')
    def test_midgame_sync_does_not_invent_previous_opponent_history(self):
        board = validated_fen('7k/8/6K1/8/8/8/8/8 w - - 0 1')
        result = analyze_position(board, 0.05, chess.WHITE)
        self.assertFalse(result.candidates)
        self.assertIn('history is unavailable', result.opponent_review)

    @unittest.skipUnless(engine_path().is_file(), 'Stockfish not downloaded')
    def test_opponent_review_survives_users_following_move(self):
        board = chess.Board()
        for move in ('e2e4', 'e7e5', 'g1f3'):
            board.push_uci(move)
        result = analyze_position(board, 0.05, chess.WHITE)
        self.assertIn('Opponent played e5', result.opponent_review)
        self.assertEqual(result.review_distance, 1)
