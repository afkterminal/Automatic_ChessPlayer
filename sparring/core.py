from __future__ import annotations

import os
import shutil
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import chess
import chess.engine
import chess.pgn


def resource_root() -> Path:
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))


def engine_path() -> Path:
    if os.environ.get('STOCKFISH_PATH'):
        return Path(os.environ['STOCKFISH_PATH'])
    if os.name != 'nt':
        return Path(shutil.which('stockfish') or '/usr/games/stockfish')
    return resource_root() / 'engine' / 'stockfish.exe'


def data_root() -> Path:
    return Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'ChessSparring'


@dataclass(frozen=True)
class Settings:
    elo: int = 2000
    key_delay_ms: int = 80
    move_time: float = 1.0
    full_strength: bool = False

    def __post_init__(self):
        if not isinstance(self.full_strength, bool):
            raise ValueError('Full-strength mode must be true or false.')
        if not 1320 <= self.elo <= 3190:
            raise ValueError('Elo must be between 1320 and 3190.')
        if not 10 <= self.key_delay_ms <= 2000:
            raise ValueError('Key delay must be between 10 and 2000 ms.')
        if not 0.05 <= self.move_time <= 10:
            raise ValueError('Think time must be between 0.05 and 10 seconds.')


def configure_engine(engine: chess.engine.SimpleEngine, elo: int, full_strength: bool = False) -> None:
    if not 1320 <= elo <= 3190:
        raise ValueError('Elo must be between 1320 and 3190.')
    option = engine.options.get('UCI_Elo')
    if option is None or 'UCI_LimitStrength' not in engine.options:
        raise ValueError('This engine does not support UCI strength limiting.')
    if not option.min <= elo <= option.max:
        raise ValueError(f'Engine only supports Elo {option.min} to {option.max}.')
    engine.configure({'Threads': 1, 'Hash': 32, 'Skill Level': 20,
                      'UCI_LimitStrength': not full_strength, 'UCI_Elo': elo})


def strength_label(settings: Settings) -> str:
    return 'Full strength' if settings.full_strength else f'Elo {settings.elo}'


def open_engine(path: Path | None = None) -> chess.engine.SimpleEngine:
    import subprocess
    path = path or engine_path()
    if not path.is_file():
        raise FileNotFoundError(f'Missing Stockfish: {path}. Run tools/fetch_stockfish.py.')
    return chess.engine.SimpleEngine.popen_uci(
        str(path), timeout=30,
        **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}))


def choose_move(board: chess.Board, settings: Settings) -> chess.engine.PlayResult:
    # Each request owns its process. Stale results can be discarded without sharing
    # an engine across a reset, and exceptions always close the child process.
    with open_engine() as engine:
        configure_engine(engine, settings.elo, settings.full_strength)
        return engine.play(board, chess.engine.Limit(time=settings.move_time),
                           info=chess.engine.INFO_SCORE | chess.engine.INFO_BASIC)


def evaluation_text(score: chess.engine.PovScore | None) -> str:
    if score is None:
        return 'unavailable'
    value = score.white()
    if value.is_mate():
        return f'Mate {value.mate():+d} (White POV)'
    return f'{value.score() / 100:+.2f} pawns (White POV)'


class GameSession:
    def __init__(self, folder: Path, bot_color: chess.Color, elo: int = 2000,
                 board: chess.Board | None = None):
        folder.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc)
        self.path = folder / f'{now:%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}.pgn'
        self.board = board.copy() if board is not None else chess.Board()
        self.game = chess.pgn.Game()
        if board is not None:
            self.game.setup(board)
        self.game.headers.update({
            'Event': 'Local chess sparring', 'Site': 'Local Windows game',
            'Date': now.strftime('%Y.%m.%d'), 'UTCTime': now.strftime('%H:%M:%S'),
            'White': 'Sparring Bot' if bot_color else 'Local Opponent',
            'Black': 'Local Opponent' if bot_color else 'Sparring Bot',
            'WhiteElo' if bot_color else 'BlackElo': str(elo),
            'Result': '*', 'Termination': 'unterminated',
        })
        self.node = self.game
        self.bot_color = bot_color
        self.save()

    def parse_opponent(self, text: str, allow_own_moves: bool = False) -> chess.Move:
        if self.board.is_game_over(claim_draw=True):
            raise ValueError('The game is over. Start a new game.')
        if self.board.turn == self.bot_color and not allow_own_moves:
            raise ValueError('It is the bot\'s turn.')
        text = text.strip()
        try:
            move = chess.Move.from_uci(text.lower())
        except ValueError:
            if not allow_own_moves:
                raise ValueError('Enter coordinates such as e7e5 or e7e8q (promotion).') from None
            try:
                move = self.board.parse_san(text)
            except ValueError:
                raise ValueError(f'Illegal or ambiguous move: {text}. Use SAN such as Nf3 or coordinates such as g1f3.') from None
        if move not in self.board.legal_moves:
            raise ValueError(f'Illegal move: {text}. Please re-enter the opponent move.')
        return move

    def push(self, move: chess.Move, comment: str = '') -> None:
        if move not in self.board.legal_moves:
            raise ValueError(f'Illegal move: {move.uci()}')
        self.board.push(move)
        self.node = self.node.add_variation(move)
        self.node.comment = comment
        outcome = self.board.outcome(claim_draw=True)
        if outcome:
            self.game.headers['Result'] = outcome.result()
            self.game.headers['Termination'] = outcome.termination.name.lower()
        self.save()

    def finish(self, reason: str) -> None:
        if self.game.headers['Result'] == '*':
            self.game.headers['Termination'] = reason
        self.save()

    def undo(self) -> chess.Move:
        if not self.board.move_stack or self.node is self.game:
            raise ValueError('No recorded move to undo.')
        move = self.board.pop()
        old_node = self.node
        self.node = old_node.parent
        self.node.remove_variation(old_node)
        outcome = self.board.outcome(claim_draw=True)
        self.game.headers['Result'] = outcome.result() if outcome else '*'
        self.game.headers['Termination'] = outcome.termination.name.lower() if outcome else 'unterminated'
        self.save()
        return move

    def save(self) -> None:
        # Never append duplicate games. A crash leaves either the old or new valid PGN.
        temporary = self.path.with_suffix('.pgn.tmp')
        temporary.write_text(str(self.game) + '\n\n', encoding='utf-8')
        os.replace(temporary, self.path)
