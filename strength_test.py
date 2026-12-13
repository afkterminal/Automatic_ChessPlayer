"""Paired comparison against Stockfish limited to Elo 2000 (40 games by default)."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import time

import chess
import chess.engine
import chess.pgn

from sparring.core import configure_engine, engine_path, open_engine, Settings

# Ten legal opening lines, each played twice with reversed bot colors.
OPENINGS = [
    'e2e4 e7e5 g1f3 b8c6 f1b5 a7a6',
    'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4',
    'e2e4 e7e6 d2d4 d7d5 b1c3 g8f6',
    'e2e4 c7c6 d2d4 d7d5 b1c3 d5e4',
    'd2d4 d7d5 c2c4 e7e6 b1c3 g8f6',
    'd2d4 g8f6 c2c4 g7g6 b1c3 f8g7',
    'd2d4 g8f6 c2c4 e7e6 g1f3 b7b6',
    'c2c4 e7e5 b1c3 g8f6 g2g3 d7d5',
    'g1f3 d7d5 g2g3 g8f6 f1g2 g7g6',
    'e2e4 e7e5 g1f3 b8c6 f1c4 f8c5',
]


def elo_delta(score):
    if score <= 0:
        return '-infinity'
    if score >= 1:
        return '+infinity'
    return round(400 * math.log10(score / (1 - score)), 1)


def run(args):
    args.output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    pgn_path = args.output / f'match_{stamp}.pgn'
    results = []
    start = time.monotonic()
    with open_engine(args.engine) as bot, open_engine(args.engine) as opponent:
        configure_engine(bot, args.elo)
        configure_engine(opponent, 2000)
        engine_id = dict(bot.id)
        for number in range(args.games):
            bot_color = chess.WHITE if number % 2 == 0 else chess.BLACK
            board = chess.Board()
            game = chess.pgn.Game()
            game.headers.update({
                'Event': f'{args.games}-game local strength check', 'Site': 'Local Stockfish',
                'Date': datetime.now().strftime('%Y.%m.%d'), 'Round': str(number + 1),
                'White': 'Sparring Bot' if bot_color else 'Reference Stockfish',
                'Black': 'Reference Stockfish' if bot_color else 'Sparring Bot',
                'WhiteElo': str(args.elo if bot_color else 2000),
                'BlackElo': str(2000 if bot_color else args.elo),
                'TimeControl': f'{args.clock}+{args.increment}' if args.move_time is None else '-',
            })
            if args.move_time is not None:
                game.headers['MoveTimeSeconds'] = str(args.move_time)
            node = game
            for text in OPENINGS[(number // 2) % len(OPENINGS)].split():
                move = board.parse_uci(text)
                board.push(move)
                node = node.add_variation(move)
                node.comment = 'Paired opening'
            remaining = {chess.WHITE: args.clock, chess.BLACK: args.clock}
            termination = None
            result = '*'
            token = object()
            for ply in range(args.max_plies):
                outcome = board.outcome(claim_draw=True)
                if outcome:
                    result, termination = outcome.result(), outcome.termination.name.lower()
                    break
                side = board.turn
                engine = bot if side == bot_color else opponent
                limit = (chess.engine.Limit(time=args.move_time) if args.move_time is not None else
                         chess.engine.Limit(white_clock=remaining[chess.WHITE],
                                            black_clock=remaining[chess.BLACK],
                                            white_inc=args.increment, black_inc=args.increment))
                before = time.monotonic()
                chosen = engine.play(board, limit, game=token, info=chess.engine.INFO_SCORE)
                elapsed = time.monotonic() - before
                if args.move_time is None:
                    remaining[side] -= elapsed
                    if remaining[side] <= 0:
                        result = '0-1' if side else '1-0'
                        termination = 'time forfeit'
                        break
                    remaining[side] += args.increment
                if chosen.move not in board.legal_moves:
                    raise RuntimeError(f'Illegal engine move in game {number + 1}: {chosen.move}')
                board.push(chosen.move)
                node = node.add_variation(chosen.move)
                if 'score' in chosen.info:
                    node.set_eval(chosen.info['score'])
            if termination is None:
                outcome = board.outcome(claim_draw=True)
                if outcome:
                    result, termination = outcome.result(), outcome.termination.name.lower()
                else:
                    termination = 'unterminated: ply cap reached'
            game.headers['Result'] = result
            game.headers['Termination'] = termination
            with pgn_path.open('a', encoding='utf-8') as out:
                out.write(str(game) + '\n\n')
            points = None if result == '*' else (0.5 if result == '1/2-1/2' else
                     float((result == '1-0') == bot_color))
            results.append({'game': number + 1, 'bot_color': 'white' if bot_color else 'black',
                            'result': result, 'bot_points': points, 'plies': board.ply(),
                            'termination': termination})
            print(f'Game {number + 1:02}/{args.games}: bot {"White" if bot_color else "Black"} '
                  f'{result}, {board.ply()} plies, {termination}', flush=True)
    completed = [r for r in results if r['bot_points'] is not None]
    score = sum(r['bot_points'] for r in completed) / len(completed) if completed else 0
    # Hoeffding is a conservative bounded-score interval. Paired games and the
    # opening selection still limit inference to this particular test setup.
    radius = math.sqrt(math.log(40) / (2 * len(completed))) if completed else 1
    low, high = max(0, score - radius), min(1, score + radius)
    smoke = (args.games < 40 or len(completed) != args.games
             or (args.move_time is not None and args.move_time < Settings().move_time)
             or (args.move_time is None and (args.clock < 120 or args.increment < 1)))
    report = {
        'report_kind': 'smoke test, not a strength estimate' if smoke else 'comparative strength test, not absolute Elo certification',
        'engine': engine_id, 'engine_sha256': hashlib.sha256(args.engine.read_bytes()).hexdigest(),
        'bot_options': {'UCI_LimitStrength': True, 'UCI_Elo': args.elo, 'Threads': 1, 'Hash': 32},
        'opponent_options': {'UCI_LimitStrength': True, 'UCI_Elo': 2000, 'Threads': 1, 'Hash': 32},
        'time_control': f'{args.clock}+{args.increment}' if args.move_time is None else None,
        'fixed_move_seconds': args.move_time, 'games_requested': args.games, 'games_completed': len(completed),
        'wins': sum(r['bot_points'] == 1 for r in completed),
        'draws': sum(r['bot_points'] == 0.5 for r in completed),
        'losses': sum(r['bot_points'] == 0 for r in completed),
        'bot_score_fraction': score if completed else None,
        'relative_elo_estimate': None if smoke else elo_delta(score),
        'conservative_95pct_score_interval': [round(low, 4), round(high, 4)],
        'relative_elo_interval': None if smoke else [elo_delta(low), elo_delta(high)],
        'consistent_with_equal_strength': low <= 0.5 <= high,
        'functional_pass': len(completed) == args.games,
        'elapsed_seconds': round(time.monotonic() - start, 2),
        'caveat': 'This match cannot certify an absolute Elo. Fixed move time differs from '
                  'Stockfish calibration at 120s+1s. Results apply to this version, hardware, '
                  'opening set and time control. Interrupted/ply-cap games are never counted as draws.',
        'games': results,
    }
    report_path = args.output / f'match_{stamp}.json'
    report_path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'games'}, indent=2), flush=True)
    print(f'PGN: {pgn_path}\nReport: {report_path}', flush=True)
    return 0 if report['functional_pass'] else 1


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', type=Path, default=engine_path())
    parser.add_argument('--elo', type=int, default=2000, choices=range(1320, 3191), metavar='1320..3190')
    parser.add_argument('--clock', type=float, default=120)
    parser.add_argument('--increment', type=float, default=1)
    parser.add_argument('--games', type=int, default=40, help='Even number of paired games (default: 40).')
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument('--move-time', type=float, default=Settings().move_time,
                          help='Seconds per move (default: 1, matching the app). Faster runs are smoke tests.')
    controls.add_argument('--clock-control', action='store_true', help='Use --clock/--increment instead of fixed move time.')
    parser.add_argument('--max-plies', type=int, default=600)
    parser.add_argument('--output', type=Path, default=Path('test-output/strength'))
    args = parser.parse_args(argv)
    if args.clock_control:
        args.move_time = None
    if args.games < 2 or args.games % 2:
        parser.error('Use an even number of games, at least 2, for paired colors.')
    if args.clock <= 0 or args.increment < 0 or args.max_plies <= 0 or (args.move_time is not None and args.move_time <= 0):
        parser.error('Time and ply limits must be positive; increment must be nonnegative.')
    return args


def main():
    return run(parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
