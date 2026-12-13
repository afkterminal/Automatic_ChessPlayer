from __future__ import annotations

import os
import shutil
import sys
import uuid
import atexit
import threading
from concurrent.futures import Future
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import chess
import chess.engine
import chess.pgn

DEFAULT_ANALYSIS_THREADS = min(4, max(1, (os.cpu_count() or 1) - 1))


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
    analysis_threads: int = DEFAULT_ANALYSIS_THREADS
    analysis_hash_mb: int = 128
    beginner: bool = False
    skill_level: int = 0
    beginner_depth: int = 4

    def __post_init__(self):
        if not isinstance(self.full_strength, bool):
            raise ValueError('Full-strength mode must be true or false.')
        if not isinstance(self.beginner, bool) or (self.beginner and self.full_strength):
            raise ValueError('Beginner and full-strength modes are mutually exclusive.')
        if type(self.elo) is not int or not (0 if self.beginner else 1320) <= self.elo <= 3190:
            raise ValueError('Elo must be between 1320 and 3190.')
        for value, low, high, label in (
                (self.analysis_threads, 1, 64, 'Analysis threads'),
                (self.analysis_hash_mb, 16, 4096, 'Analysis Hash MB'),
                (self.skill_level, 0, 19, 'Beginner skill'),
                (self.beginner_depth, 1, 20, 'Beginner depth')):
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f'{label} must be between {low} and {high}.')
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
    if settings.beginner:
        return f'Beginner (Skill {settings.skill_level}, depth {settings.beginner_depth}; no Elo estimate)'
    return 'Full strength' if settings.full_strength else f'Elo {settings.elo}'


def open_engine(path: Path | None = None) -> chess.engine.SimpleEngine:
    import subprocess
    path = path or engine_path()
    if not path.is_file():
        raise FileNotFoundError(f'Missing Stockfish: {path}. Run tools/fetch_stockfish.py.')
    return chess.engine.SimpleEngine.popen_uci(
        str(path), timeout=30,
        **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}))


class StaleEngineResult(RuntimeError):
    """A newer request or a reset superseded this search."""


class EngineManager:
    """Serialize work on one UCI engine; invalidate results by request counter.

    Channels keep an analysis request from invalidating a sparring request. A
    reset invalidates all channels and closes the process, even during a search.
    """
    def __init__(self, factory=None):
        self._factory = factory or open_engine
        self._state = threading.Lock()
        self._search = threading.Lock()
        self._engine = None
        self._generation = 0
        self._counter = 0
        self._latest = {}

    @staticmethod
    def _shutdown(engine):
        if engine is not None:
            try:
                engine.quit()
            except Exception:
                pass
            finally:
                engine.close()

    def reset(self):
        with self._state:
            self._generation += 1
            self._latest.clear()
            engine, self._engine = self._engine, None
        self._shutdown(engine)

    close = reset

    def _open(self):
        # python-chess inherits its UCI event thread's daemon flag from the
        # creating thread. A daemon creator lets atexit close the engine before
        # Python waits on non-daemon threads in command-line callers.
        ready = Future()
        def create():
            try:
                ready.set_result(self._factory())
            except BaseException as exc:
                ready.set_exception(exc)
        threading.Thread(target=create, daemon=True, name='Stockfish startup').start()
        return ready.result()

    def run(self, operation, channel='sparring'):
        with self._state:
            self._counter += 1
            request = (self._generation, self._counter)
            self._latest[channel] = request
        with self._search:
            with self._state:
                if self._latest.get(channel) != request:
                    raise StaleEngineResult('Search superseded before starting.')
                if self._engine is None:
                    self._engine = self._open()
                engine = self._engine
            try:
                result = operation(engine)
            except Exception as exc:
                with self._state:
                    stale = self._latest.get(channel) != request
                    owned = self._engine is engine
                    if owned:
                        self._engine = None
                if owned:
                    self._shutdown(engine)
                if stale:
                    raise StaleEngineResult('Search canceled by reset or a newer request.') from exc
                raise
            with self._state:
                if self._latest.get(channel) != request:
                    raise StaleEngineResult('Discarded superseded search result.')
            return result


engine_manager = EngineManager()
atexit.register(engine_manager.close)


def choose_move(board: chess.Board, settings: Settings) -> chess.engine.PlayResult:
    def search(engine):
        if settings.beginner:
            engine.configure({'Threads': 1, 'Hash': 32, 'UCI_LimitStrength': False,
                              'Skill Level': settings.skill_level})
        else:
            configure_engine(engine, settings.elo, settings.full_strength)
        limit = chess.engine.Limit(time=settings.move_time,
                                   depth=settings.beginner_depth if settings.beginner else None)
        return engine.play(board, limit, info=chess.engine.INFO_SCORE | chess.engine.INFO_BASIC)
    return engine_manager.run(search)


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
