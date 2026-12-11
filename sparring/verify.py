"""Opt-in local integration fixture, also embedded for testing the one-file EXE.

Runs the real GUI controller against a separate local game process. Only the
fixture's own known window receives keys. No external game or user data is used.
"""
from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk

import chess
import chess.pgn

from .core import Settings, choose_move


def write_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temp.replace(path)


def receiver(folder: Path, bot_color: chess.Color):
    folder.mkdir(parents=True, exist_ok=True)
    root = tk.Tk()
    root.title(f'Chess Sparring Test Receiver {folder.name}')
    board = chess.Board()
    text = tk.StringVar(value='Local test game — accepts coordinates + Enter')
    tk.Label(root, textvariable=text, width=70, height=5).pack()
    entry = tk.Entry(root, font=('Consolas', 18))
    entry.pack(fill='x', padx=12, pady=12)
    entry.focus_force()
    messages = queue.Queue()
    moves = []
    errors = []
    thinking = False

    def publish():
        write_json(folder / 'receiver.json', {'fen': board.fen(), 'moves': moves,
                                             'errors': errors, 'pid': __import__('os').getpid()})
        text.set(f'{board.fullmove_number}. {board.fen()}')

    def maybe_opponent():
        nonlocal thinking
        if board.turn == bot_color or board.is_game_over(claim_draw=True) or thinking:
            return
        thinking = True
        snapshot = board.copy()

        def work():
            try:
                messages.put(choose_move(snapshot, Settings(move_time=0.05)).move)
            except Exception as exc:
                messages.put(exc)
        threading.Thread(target=work, daemon=True).start()

    def submit(_):
        value = entry.get()
        entry.delete(0, 'end')
        try:
            if board.turn != bot_color:
                raise ValueError('Keys arrived on opponent turn')
            move = board.parse_uci(value)
            board.push(move)
            moves.append(value)
        except ValueError as exc:
            errors.append(str(exc))
        publish()
        maybe_opponent()

    def poll():
        nonlocal thinking
        try:
            response = messages.get_nowait()
            thinking = False
            if isinstance(response, Exception):
                errors.append(str(response))
            else:
                board.push(response)
                moves.append(response.uci())
            publish()
        except queue.Empty:
            pass
        root.after(20, poll)

    entry.bind('<Return>', submit)
    publish()
    root.after(200, maybe_opponent)
    root.after(20, poll)
    root.mainloop()


def verify(folder: Path, bot_color: chess.Color):
    from .app import App
    from . import windows

    folder.mkdir(parents=True, exist_ok=True)
    fixture = folder / 'fixture'
    fixture.mkdir(exist_ok=True)
    # Remove only this test's old handshake, never a game or user file.
    handshake = fixture / 'receiver.json'
    handshake.unlink(missing_ok=True)
    command = ([sys.executable] if getattr(sys, 'frozen', False) else
               [sys.executable, str(Path(__file__).resolve().parent.parent / 'main.py')])
    process = subprocess.Popen(command + ['--test-receiver', str(fixture),
                                         'white' if bot_color else 'black'])
    root = tk.Tk()
    app = App(root, home=folder / 'app-data')
    app.advice_only.set(False)
    app.color.set('White' if bot_color else 'Black')
    app.elo.set('2000')
    app.delay.set('10')
    app.think.set('0.05')
    app.new_game()
    started = time.monotonic()
    launched = False
    report = {'passed': False, 'packaged': bool(getattr(sys, 'frozen', False)),
              'bot_color': 'white' if bot_color else 'black'}

    def finish(error=None):
        report.update({'passed': error is None, 'error': error,
                       'elapsed_seconds': round(time.monotonic() - started, 2),
                       'plies': app.session.board.ply(), 'pgn': str(app.session.path),
                       'result': app.session.game.headers['Result']})
        write_json(folder / 'verification.json', report)
        app.close()
        process.terminate()
        process.wait(timeout=10)

    def tick():
        nonlocal launched
        try:
            if time.monotonic() - started > 300:
                raise RuntimeError('Integration test timed out: ' + app.status.get())
            if process.poll() is not None:
                raise RuntimeError('Local receiver exited unexpectedly')
            if not handshake.exists():
                root.after(50, tick)
                return
            state = json.loads(handshake.read_text())
            if state['errors']:
                raise RuntimeError(str(state['errors']))
            if not launched:
                targets = [w for w in windows.list_windows() if w.pid == state['pid']
                           and w.title == f'Chess Sparring Test Receiver {fixture.name}']
                if len(targets) != 1:
                    root.after(50, tick)
                    return
                app.target = targets[0]
                launched = True
                app.toggle()
            local_moves = [m.uci() for m in app.session.board.move_stack]
            shared_length = min(len(local_moves), len(state['moves']))
            if local_moves[:shared_length] != state['moves'][:shared_length]:
                raise RuntimeError('Keyboard receiver and bot move histories diverged')
            if len(state['moves']) > len(local_moves) and app.session.board.turn != bot_color:
                app.move_entry.insert(0, state['moves'][len(local_moves)])
                app.opponent_move()  # Simulates the user submitting the opponent coordinate.
            if app.session.board.is_game_over(claim_draw=True):
                if state['fen'] != app.session.board.fen():
                    root.after(50, tick)
                    return
                with app.session.path.open(encoding='utf-8') as saved:
                    game = chess.pgn.read_game(saved)
                if game.errors or game.end().board().fen() != state['fen']:
                    raise RuntimeError('PGN replay differs from the keyboard receiver position')
                finish()
                return
            if launched and not app.active:
                raise RuntimeError(app.status.get())
            root.after(25, tick)
        except Exception as exc:
            finish(str(exc))

    root.after(100, tick)
    root.mainloop()


def main():
    folder = Path(sys.argv[2]).resolve()
    bot_color = len(sys.argv) < 4 or sys.argv[3].lower() == 'white'
    if sys.argv[1] == '--smoke-test':
        smoke_test(folder)
    elif sys.argv[1] == '--test-receiver':
        receiver(folder, bot_color)
    else:
        verify(folder, bot_color)


def smoke_test(folder: Path):
    """Check bundled runtimes without registering hotkeys or sending any keys."""
    from PIL import Image, ImageTk
    from .vision import parse_placement
    from .analysis import analyze_position
    from .board_reader import BoardReader
    from .core import resource_root
    from .capture import capture_game  # Verify native capture imports are bundled.
    folder.mkdir(parents=True, exist_ok=True)
    result = {'passed': False, 'packaged': bool(getattr(sys, 'frozen', False))}
    root = None
    try:
        root = tk.Tk()
        root.withdraw()
        photo = ImageTk.PhotoImage(Image.new('RGB', (16, 16), 'white'), master=root)
        assert photo.width() == 16
        board = chess.Board()
        moves = {}
        for full_strength in (False, True):
            move = choose_move(board, Settings(full_strength=full_strength, move_time=0.05)).move
            if move not in board.legal_moves:
                raise RuntimeError('Bundled engine returned an illegal move')
            moves['full' if full_strength else 'elo_2000'] = move.uci()
        placement = parse_placement(json.dumps({'confident': True, 'board_fen': board.board_fen()}))
        assert placement == board.board_fen()
        coaching = analyze_position(board, 0.05, chess.WHITE)
        if not coaching.candidates or chess.Move.from_uci(coaching.candidates[0].uci) not in board.legal_moves:
            raise RuntimeError('Bundled coaching analysis did not return a legal recommendation')
        if not coaching.winning_ideas:
            raise RuntimeError('Bundled coaching analysis did not return tactical ideas')
        fixture_board = chess.Board()
        fixture_board.push_uci('e2e4')
        fixture_board.push_uci('c7c5')
        with Image.open(resource_root() / 'validation' / 'vision-known-board.png') as fixture:
            board_image = fixture.crop((40, 40, 680, 680))
        reader = BoardReader().fit(board_image, fixture_board)
        if reader.read(board_image) != fixture_board.board_fen():
            raise RuntimeError('Bundled 2D board-reader calibration check failed')
        result.update({'passed': True, 'moves': moves, 'tk': root.tk.call('info', 'patchlevel'),
                       'pillow': Image.__version__, 'vision_parser': 'passed',
                       'calibrated_2d_reader': 'passed on bundled labeled board fixture',
                       'coaching': {'best_input': coaching.candidates[0].uci, 'candidates': len(coaching.candidates),
                                    'winning_ideas': len(coaching.winning_ideas)},
                       'ollama_inference': 'not run; requires separately installed model'})
    except Exception as exc:
        result['error'] = str(exc)
    finally:
        if root is not None:
            root.destroy()
        write_json(folder / 'smoke-test.json', result)
