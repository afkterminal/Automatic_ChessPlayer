import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import chess.engine

from sparring.core import Settings
from strength_test import parse_args, run


class StrengthReportTests(unittest.TestCase):
    def test_defaults_match_app_and_use_forty_paired_games(self):
        args = parse_args([])
        self.assertEqual(args.games, 40)
        self.assertEqual(args.move_time, Settings().move_time)
        self.assertIsNone(parse_args(['--clock-control']).move_time)

    def test_quick_incomplete_run_cannot_be_reported_as_strength_estimate(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            engine_path = folder / 'fixture-engine'
            engine_path.write_bytes(b'fixture, never executed')
            engine = MagicMock()
            engine.id = {'name': 'fixture'}
            engine.options = {'UCI_Elo': MagicMock(min=1320, max=3190), 'UCI_LimitStrength': MagicMock()}
            engine.play.side_effect = lambda board, *a, **kw: chess.engine.PlayResult(next(iter(board.legal_moves)), None)
            engine.__enter__.return_value = engine
            args = parse_args(['--games', '2', '--move-time', '0.05', '--max-plies', '1',
                               '--engine', str(engine_path), '--output', str(folder)])
            with patch('strength_test.open_engine', return_value=engine), patch('builtins.print'):
                self.assertEqual(run(args), 1)
            report = json.loads(next(folder.glob('match_*.json')).read_text())
            self.assertEqual(report['report_kind'], 'smoke test, not a strength estimate')
            self.assertIsNone(report['relative_elo_estimate'])
            self.assertEqual(report['games_requested'], 2)
            self.assertEqual(report['games_completed'], 0)
            self.assertTrue(all(game['result'] == '*' for game in report['games']))
