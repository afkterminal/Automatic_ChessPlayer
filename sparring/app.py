from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

import chess

from .core import (GameSession, Settings, choose_move, data_root, evaluation_text, strength_label,
                   engine_manager, StaleEngineResult, DEFAULT_ANALYSIS_THREADS)
from .vision import VisionSettings
from .vision_ui import VisionControls
from .analysis_ui import AnalysisControls, BOT_PROFILE, LOCAL_PROFILE, LIVE_PROFILE, BOARD_PROFILE
from .board_reader_ui import BoardReaderControls
from .board_input import BoardInputControls
from . import windows


class App(VisionControls, AnalysisControls, BoardReaderControls, BoardInputControls):
    def __init__(self, root: tk.Tk, home: Path | None = None):
        self.root = root
        self.home = home or data_root()
        self.home.mkdir(parents=True, exist_ok=True)
        self.active = False
        self.stopped = False
        self.epoch = 0
        self.thinking = False
        self.pending = None
        self.sending = False
        self.index = 0
        self.recovery = False
        self.target = None
        self.results = queue.Queue()
        self.session = None
        self.closed = False
        self.job = None
        self.first_run_notice_seen = False
        self.typing_confirmed = False
        root.title('Chess Sparring — local game')
        root.minsize(860, 720)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.elo = tk.StringVar(value='2000')
        self.delay = tk.StringVar(value='80')
        self.think = tk.StringVar(value='1.0')
        self.full_strength = tk.BooleanVar(value=False)
        self.beginner = tk.BooleanVar(value=False)
        self.skill_level = tk.StringVar(value='0')
        self.beginner_depth = tk.StringVar(value='4')
        self.analysis_threads = tk.StringVar(value=str(DEFAULT_ANALYSIS_THREADS))
        self.analysis_hash_mb = tk.StringVar(value='128')
        self.color = tk.StringVar(value='White')
        self.status = tk.StringVar(value='Paused')
        self.chosen = tk.StringVar(value='Chosen move: —')
        self.evaluation = tk.StringVar(value='Evaluation: —')
        self.path_text = tk.StringVar()
        self.fen = tk.StringVar()
        self.window_name = tk.StringVar()
        self.init_vision()
        self.init_analysis()
        self.init_board_input()
        self.load_settings()
        self.build_ui()
        self.refresh_windows()
        try:
            self.hotkeys = windows.Hotkeys()
        except RuntimeError as exc:
            self.hotkeys = None
            messagebox.showerror('Hotkeys unavailable', str(exc))
        self.new_game(initial=True)
        self.show_first_run_notice()
        root.after(40, self.poll)

    def show_first_run_notice(self):
        if self.first_run_notice_seen:
            return
        messagebox.showinfo('Welcome to Chess Sparring',
                            'This app analyzes chess positions with local Stockfish. It can use global hotkeys, '
                            'type moves into your selected game window, and read a visible board.\n\n'
                            'Screen capture is OFF by default on each launch. Nothing is uploaded; '
                            'games and settings are saved locally.\n\n'
                            'Engine assistance in rated games against humans is cheating and violates site rules. '
                            'Use this tool for bot games, local games and analysis.', parent=self.root)
        self.first_run_notice_seen = True
        try:
            self.save_settings()
        except (OSError, ValueError) as exc:
            self.fail(exc)

    def confirm_automatic_typing(self):
        if self.advice_only.get() or self.bot_practice() or self.manual_board_profile():
            return True
        if self.typing_confirmed:
            return True
        if not messagebox.askyesno('Enable automatic key typing?',
                'Allow this app to focus your selected game window and type move coordinates plus Enter?\n\n'
                'Only use automatic typing in your own local game. Engine assistance in rated games '
                'against humans is cheating and violates site rules. F8 pauses and F9 stops.\n\n'
                'This permission lasts until you close the app.', parent=self.root):
            self.advice_only.set(True)
            self.status.set('Automatic typing declined. Advice-only mode is enabled.')
            return False
        self.typing_confirmed = True
        return True

    def build_ui(self):
        outer = ttk.Frame(self.root, padding=16)
        outer.pack(fill='both', expand=True)
        ttk.Label(outer, text='CHESS SPARRING', font=('Segoe UI', 18, 'bold')).pack(anchor='w')
        ttk.Label(outer, text='Local keyboard play · F8 start/pause · F9 stop',
                  font=('Segoe UI', 10)).pack(anchor='w', pady=(0, 10))
        settings = ttk.LabelFrame(outer, text='Engine and input settings', padding=8)
        settings.pack(fill='x')
        profile_row = ttk.Frame(outer)
        profile_row.pack(fill='x', pady=(6, 0))
        ttk.Label(profile_row, text='Practice profile').pack(side='left')
        profile_box = ttk.Combobox(profile_row, textvariable=self.practice_profile,
                                  values=(BOARD_PROFILE, LOCAL_PROFILE, BOT_PROFILE, LIVE_PROFILE), state='readonly', width=42)
        profile_box.pack(side='left', padx=8)
        profile_box.bind('<<ComboboxSelected>>', self.change_profile)
        for col, (label, var, width) in enumerate([
                ('Elo (1320–3190)', self.elo, 9), ('Key delay (ms)', self.delay, 9),
                ('Think time (s)', self.think, 9)]):
            ttk.Label(settings, text=label).grid(row=0, column=col * 2, padx=4)
            ttk.Entry(settings, textvariable=var, width=width).grid(row=0, column=col * 2 + 1, padx=4)
        ttk.Label(settings, text='Your / bot side').grid(row=1, column=0, pady=8)
        ttk.Combobox(settings, textvariable=self.color, values=('White', 'Black'),
                     state='readonly', width=9).grid(row=1, column=1)
        ttk.Label(settings, text='Side applies on New game; settings apply on next search.').grid(
            row=1, column=2, columnspan=4, padx=8)
        ttk.Checkbutton(settings, text='Full-strength Stockfish (ignores Elo limit)',
                        variable=self.full_strength, command=lambda: self.beginner.set(False)).grid(row=2, column=0, columnspan=6, sticky='w', padx=4)
        beginner_row = ttk.Frame(settings)
        beginner_row.grid(row=4, column=0, columnspan=6, sticky='w')
        ttk.Checkbutton(beginner_row, text='Beginner (no Elo estimate)', variable=self.beginner,
                        command=lambda: self.full_strength.set(False)).pack(side='left')
        for label, variable in (('Skill 0–19', self.skill_level), ('Depth 1–20', self.beginner_depth),
                                ('Analysis threads', self.analysis_threads), ('Hash MB', self.analysis_hash_mb)):
            ttk.Label(beginner_row, text=label).pack(side='left', padx=(6, 2))
            ttk.Entry(beginner_row, textvariable=variable, width=4).pack(side='left')
        ttk.Checkbutton(settings, text='Advice only — show best inputs; I make the moves',
                        variable=self.advice_only, command=self.change_play_mode).grid(
                            row=3, column=0, columnspan=6, sticky='w', padx=4)
        self.build_vision_ui(outer)
        target = ttk.Frame(outer)
        target.pack(fill='x', pady=10)
        ttk.Label(target, text='Your game window:').pack(side='left')
        self.window_box = ttk.Combobox(target, textvariable=self.window_name, state='readonly', width=58)
        self.window_box.pack(side='left', fill='x', expand=True, padx=8)
        self.window_box.bind('<<ComboboxSelected>>', self.select_window)
        ttk.Button(target, text='Refresh', command=self.refresh_windows).pack(side='right')
        buttons = ttk.Frame(outer)
        buttons.pack(fill='x')
        for title, command in [('Start / Pause (F8)', self.toggle), ('Stop (F9)', self.stop),
                               ('New game', self.new_game), ('Retry interrupted input', self.retry),
                               ('Open PGNs', self.open_games)]:
            ttk.Button(buttons, text=title, command=command).pack(side='left', padx=(0, 6))
        ttk.Label(outer, textvariable=self.status, wraplength=800,
                  font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=10)
        center = ttk.Frame(outer)
        center.pack(fill='both', expand=True)
        board_panel = ttk.Frame(center)
        board_panel.pack(side='left', anchor='n')
        self.build_board_toolbar(board_panel)
        self.canvas = tk.Canvas(board_panel, width=360, height=360, highlightthickness=0, bg='#f4f1e9')
        self.canvas.pack()
        self.bind_board_input()
        ttk.Label(board_panel, text='Drag a piece, or click source then destination.\nRight-click / Esc cancels selection.',
                  wraplength=350).pack(anchor='w', pady=6)
        notebook = ttk.Notebook(center)
        notebook.pack(side='left', fill='both', expand=True, padx=(16, 0))
        analysis_tab = ttk.Frame(notebook, padding=10)
        side = ttk.Frame(notebook, padding=10)
        notebook.add(analysis_tab, text='Live analysis')
        notebook.add(side, text='Moves / automatic play')
        self.build_analysis_ui(analysis_tab)
        ttk.Label(side, textvariable=self.chosen, font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        ttk.Label(side, textvariable=self.evaluation, wraplength=380).pack(anchor='w', pady=8)
        ttk.Label(side, text='Search evaluation before the move; positive favors White.',
                  wraplength=380).pack(anchor='w')
        ttk.Label(side, text='Observed move (either side in advice mode)').pack(anchor='w', pady=(18, 4))
        self.move_entry = ttk.Entry(side, textvariable=self.observed_move, font=('Consolas', 14))
        self.move_entry.pack(fill='x')
        self.move_entry.bind('<Return>', lambda _: self.opponent_move())
        ttk.Button(side, text='Submit observed move', command=self.opponent_move).pack(anchor='w', pady=6)
        ttk.Label(side, text='Examples: e2e4, e1g1 (castle), e7e8q (promote).\n'
                  'The bot types its move into the selected window and presses Enter.\n'
                  'Reset your game separately before New game.\n'
                  'Claimable threefold/50-move draws end the game automatically.',
                  wraplength=380).pack(anchor='w', pady=10)
        ttk.Label(outer, text='Position (FEN)').pack(anchor='w', pady=(8, 0))
        ttk.Entry(outer, textvariable=self.fen, state='readonly').pack(fill='x')
        ttk.Label(outer, textvariable=self.path_text, wraplength=800).pack(anchor='w', pady=(8, 0))

    def settings(self):
        try:
            return Settings(int(self.elo.get()), int(self.delay.get()), float(self.think.get()), self.full_strength.get(),
                            analysis_threads=int(self.analysis_threads.get()), analysis_hash_mb=int(self.analysis_hash_mb.get()),
                            beginner=self.beginner.get(), skill_level=int(self.skill_level.get()),
                            beginner_depth=int(self.beginner_depth.get()))
        except (TypeError, ValueError) as exc:
            raise ValueError(f'Invalid settings: {exc}') from None

    def load_settings(self):
        try:
            values = json.loads((self.home / 'settings.json').read_text())
            self.first_run_notice_seen = values.get('first_run_notice_seen') is True
            settings = Settings(**values['engine'])
            self.elo.set(str(settings.elo))
            self.delay.set(str(settings.key_delay_ms))
            self.think.set(str(settings.move_time))
            self.full_strength.set(settings.full_strength)
            self.beginner.set(settings.beginner)
            self.skill_level.set(str(settings.skill_level))
            self.beginner_depth.set(str(settings.beginner_depth))
            self.analysis_threads.set(str(settings.analysis_threads))
            self.analysis_hash_mb.set(str(settings.analysis_hash_mb))
            self.color.set('Black' if values.get('side') == 'Black' else 'White')
            self.vision_settings = VisionSettings(**values.get('vision', {}))
            self.advice_only.set(values.get('advice_only', True) is not False)
            profile = values.get('practice_profile', LOCAL_PROFILE)
            self.practice_profile.set(profile if profile in (LOCAL_PROFILE, BOT_PROFILE, LIVE_PROFILE, BOARD_PROFILE) else LOCAL_PROFILE)
            if self.bot_practice() or self.manual_board_profile():
                self.advice_only.set(True)
                self.vision_enabled.set(False)
            # Screen capture always starts opt-in for the current launch.
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def save_settings(self):
        from dataclasses import asdict
        values = {'engine': asdict(self.settings()), 'side': self.color.get(),
                  'vision': asdict(self.vision_settings), 'advice_only': self.advice_only.get(),
                  'practice_profile': self.practice_profile.get()}
        values['first_run_notice_seen'] = self.first_run_notice_seen
        (self.home / 'settings.json').write_text(json.dumps(values, indent=2))

    def refresh_windows(self):
        if self.active or self.sending:
            self.pause('Paused: window list refreshed. Verify the selected target before resuming.')
        self.windows = windows.list_windows()
        self.window_box['values'] = [f'{w.title} [PID {w.pid}, {w.hwnd:#x}]' for w in self.windows]
        if self.target in self.windows:
            self.window_box.current(self.windows.index(self.target))
        else:
            self.target = None
            self.window_name.set('Select your own game window')

    def select_window(self, _=None):
        if self.active or self.sending or self.recovery:
            self.pause('Paused: target selection changed. Verify the input buffer.')
        index = self.window_box.current()
        self.target = self.windows[index] if index >= 0 else None

    def new_game(self, initial=False):
        try:
            settings = self.settings()
            if not initial and self.session and self.session.board.move_stack:
                if not messagebox.askyesno('New game', 'Save this game and start from the initial position?\n'
                                          'Reset your own game to its initial position too.'):
                    return
            self.pause('Paused')
            engine_manager.reset()
            if self.session:
                self.session.finish('abandoned: new game')
            self.epoch += 1
            self.thinking = False
            self.pending = None
            self.index = 0
            self.recovery = False
            self.stopped = False
            self.session = GameSession(self.home / 'games', self.color.get() == 'White', settings.elo)
            self.configure_session_metadata()
            self.invalidate_analysis()
            self.chosen.set('Chosen move: —')
            self.evaluation.set('Evaluation: —')
            self.status.set(f'New game — bot is {self.color.get()}, {strength_label(settings)}. Press F8 to start.')
            self.move_entry.delete(0, 'end')
            self.save_settings()
            self.render()
        except (ValueError, OSError) as exc:
            self.fail(exc)

    def toggle(self):
        if self.active:
            self.pause('Paused. F8 resumes.')
            return
        if self.stopped:
            self.status.set('Stopped. Use New game to start again.')
            return
        if self.recovery:
            self.status.set('Input was interrupted. Clear the target move buffer, then use Retry interrupted input.')
            return
        if self.session.board.is_game_over(claim_draw=True):
            self.status.set('Game over. Use New game.')
            return
        try:
            self.settings()
            if not self.confirm_automatic_typing():
                return
            if self.live_bot_practice():
                if self.target is None or self.live_reader is None:
                    raise ValueError('Select your browser window and calibrate the live board first.')
                if self.live_target != (self.target.hwnd, self.target.pid):
                    raise ValueError('The selected window changed. Calibrate its board before starting.')
                self.advice_only.set(True)
                self.vision_enabled.set(True)
            if (self.target is None and not self.bot_practice() and not self.manual_board_profile()
                    and (self.vision_enabled.get() or not self.advice_only.get())):
                raise ValueError('Select your game window first.')
            self.save_settings()
            self.active = True
            if self.vision_enabled.get() and not self.bot_practice() and not self.manual_board_profile():
                windows.focus(self.target)
                self.vision_due = time.monotonic() + 0.5
            self.status.set('Running. Waiting for opponent move.' if
                            self.session.board.turn != self.session.bot_color else 'Running.')
            self.maybe_play()
        except (ValueError, RuntimeError, OSError) as exc:
            self.fail(exc)

    def pause(self, message):
        self.active = False
        self.invalidate_vision()
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None
        if self.sending and self.index:
            self.recovery = True
            message += ' Partial move: clear the target buffer, then Retry interrupted input.'
        self.sending = False
        self.status.set(message)

    def stop(self):
        self.pause('Stopped; game saved. Use New game to restart.')
        self.stopped = True
        self.invalidate_analysis()
        self.epoch += 1
        engine_manager.reset()
        self.thinking = False
        self.pending = None
        try:
            self.session.finish('abandoned: stopped')
        except OSError as exc:
            self.fail(exc)

    def retry(self):
        if self.stopped:
            self.status.set('Stopped. Use New game.')
            return
        if not self.recovery:
            self.status.set('No interrupted input to retry. F8 starts/resumes.')
            return
        if messagebox.askyesno('Verify target input', 'Has your game NOT accepted the pending move, and have you '
                               'cleared all partially typed coordinates from its input buffer?\n\n'
                               'Yes resets the send cursor. Press F8 to retry the complete move.'):
            self.index = 0
            self.recovery = False
            self.status.set('Ready to retry the complete move. Press F8.')

    def opponent_move(self):
        if self.stopped:
            self.status.set('Stopped. Use New game.')
            return
        try:
            move = self.session.parse_opponent(self.move_entry.get(),
                                               allow_own_moves=self.advice_only.get() or self.bot_practice() or self.manual_board_profile())
            self.session.push(move)
            self.invalidate_analysis()
            self.screen_verified = False
            self.move_entry.delete(0, 'end')
            self.render()
            self.status.set('Move recorded. Updating analysis.' if self.bot_practice() or self.manual_board_profile() else
                            'Move accepted.' if self.active else 'Move accepted; paused. F8 resumes.')
            self.maybe_play()
            if self.bot_practice() or self.manual_board_profile():
                self.request_analysis(force=True)
        except ValueError as exc:
            self.status.set(str(exc))
            self.move_entry.selection_range(0, 'end')
            (self.analysis_move_entry if self.bot_practice() else self.move_entry).focus_set()
        except OSError as exc:
            self.fail(exc)

    def maybe_play(self):
        board = self.session.board
        if board.is_game_over(claim_draw=True):
            if self.active:
                self.request_analysis()
            self.active = False
            self.status.set(f'Game over: {board.result(claim_draw=True)} — {self.session.game.headers["Termination"]}. PGN saved.')
            return
        if not self.active:
            return
        if self.advice_only.get() or self.bot_practice() or self.manual_board_profile():
            self.request_analysis()
            return
        if board.turn != self.session.bot_color or self.thinking or self.sending:
            return
        if self.vision_enabled.get() and not self.screen_verified:
            self.status.set('Waiting for two matching screen readings before the bot moves.')
            return
        if not self.confirm_automatic_typing():
            self.pause('Automatic typing declined. Advice-only mode is enabled.')
            return
        if self.pending:
            self.begin_send()
            return
        try:
            settings = self.settings()
        except ValueError as exc:
            self.fail(exc)
            return
        self.thinking = True
        self.status.set(f'Thinking — {strength_label(settings)}… F8 pauses, F9 stops.')
        epoch = self.epoch
        snapshot = board.copy()

        def worker():
            try:
                result = choose_move(snapshot, settings)
                self.results.put((epoch, result, settings, None))
            except Exception as exc:
                logging.exception('Stockfish search failed')
                self.results.put((epoch, None, settings, exc))

        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        if self.closed:
            return
        if self.hotkeys:
            for key in self.hotkeys.poll():
                self.toggle() if key == 1 else self.stop()
        try:
            while True:
                epoch, result, settings, error = self.results.get_nowait()
                if epoch != self.epoch:
                    continue
                self.thinking = False
                if error:
                    if not isinstance(error, StaleEngineResult):
                        self.fail(error)
                elif result.move is None or result.move not in self.session.board.legal_moves:
                    self.fail(ValueError('Engine did not return a legal move.'))
                else:
                    self.pending = (result, settings)
                    self.chosen.set(f'Chosen move: {result.move.uci()} · {strength_label(settings)}')
                    self.evaluation.set('Evaluation: ' + evaluation_text(result.info.get('score')))
                    if self.active:
                        self.begin_send()
        except queue.Empty:
            pass
        self.poll_vision()
        self.poll_analysis()
        self.root.after(40, self.poll)

    def begin_send(self):
        if self.advice_only.get() or self.bot_practice() or self.manual_board_profile():
            return
        if not self.confirm_automatic_typing():
            return
        try:
            if self.target is None:
                raise ValueError('Select your game window.')
            windows.focus(self.target)
            self.sending = True
            self.status.set('Sending coordinates to your game… F8 pauses, F9 stops.')
            # Let the hotkey be released and foreground activation settle.
            self.job = self.root.after(400, self.send_next)
        except (ValueError, RuntimeError) as exc:
            self.fail(exc)

    def send_next(self):
        self.job = None
        if (not self.active or not self.sending or not self.typing_confirmed
                or self.advice_only.get() or self.bot_practice() or self.manual_board_profile()):
            return
        result, settings = self.pending
        text = result.move.uci() + '\n'
        try:
            windows.press(self.target, text[self.index])
            self.index += 1
            if self.index < len(text):
                self.job = self.root.after(settings.key_delay_ms, self.send_next)
                return
            # Enter was injected. Commit only now, never when merely choosing a move.
            self.sending = False
            self.index = 0
            self.pending = None
            self.session.push(result.move, f'{strength_label(settings)}; '
                              f'search eval {evaluation_text(result.info.get("score"))}')
            self.invalidate_analysis()
            self.screen_verified = False
            self.vision_consensus.reset()
            self.render()
            self.status.set('Move sent. Watching the game for the opponent reply.' if self.vision_enabled.get()
                            else 'Move sent. Type the opponent move here when ready.')
            self.maybe_play()
        except (RuntimeError, ValueError, OSError) as exc:
            self.fail(exc)

    def fail(self, exc):
        logging.error('%s', exc)
        engine_manager.reset()
        self.pause(f'Paused: {exc}')

    def configure_session_metadata(self):
        settings = self.settings()
        headers = self.session.game.headers
        headers['EngineStrength'] = 'Full-strength coaching' if self.advice_only.get() else strength_label(settings)
        if settings.full_strength or settings.beginner or self.advice_only.get():
            headers.pop('WhiteElo' if self.session.bot_color else 'BlackElo', None)
        if self.advice_only.get():
            headers['White' if self.session.bot_color else 'Black'] = 'Local Player'
        if self.bot_practice():
            headers['Event'] = 'Computer bot practice — manually entered moves'
            headers['Site'] = 'Chess.com computer bots'
        if self.manual_board_profile():
            headers['Event'] = 'Manual board coaching'
            headers['Site'] = 'Local interactive board'
        self.session.save()

    def render(self):
        board = self.session.board
        self.canvas.delete('all')
        self.piece_items = {}
        self.board_ghost = None
        if self.board_press_fen is not None and (self.board_press_fen != board.fen() or self.board_press_epoch != self.epoch):
            self.board_selected = None
            self.clear_board_pointer()
        square_size, margin = 40, 20
        for row in range(8):
            for col in range(8):
                file = col if self.session.bot_color else 7 - col
                rank = 7 - row if self.session.bot_color else row
                x, y = margin + col * square_size, margin + row * square_size
                self.canvas.create_rectangle(x, y, x + square_size, y + square_size,
                                             fill='#e8dfcc' if (row + col) % 2 == 0 else '#779181', outline='')
                piece = board.piece_at(chess.square(file, rank))
                if piece:
                    self.piece_items[chess.square(file, rank)] = self.canvas.create_text(
                        x + 20, y + 20, text=piece.unicode_symbol(), font=('Segoe UI Symbol', 29), fill='#161f24')
            rank = 8 - row if self.session.bot_color else row + 1
            self.canvas.create_text(9, margin + row * 40 + 20, text=str(rank))
        for col in range(8):
            file = col if self.session.bot_color else 7 - col
            self.canvas.create_text(margin + col * 40 + 20, 350, text=chess.FILE_NAMES[file])
        self.fen.set(board.fen())
        self.draw_board_input()
        self.draw_best_move_arrow()
        self.path_text.set(f'PGN saved after every move: {self.session.path}')

    def open_games(self):
        os.startfile(str(self.home / 'games'))

    def close(self):
        self.pause('Closing')
        engine_manager.close()
        self.closed = True
        self.epoch += 1
        if self.hotkeys:
            self.hotkeys.close()
        try:
            self.session.finish('abandoned: window closed')
            self.save_settings()
        except (OSError, ValueError) as exc:
            messagebox.showerror('Save failed', str(exc))
        self.root.destroy()


def main():
    folder = data_root()
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=folder / 'app.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s')
    root = tk.Tk()
    try:
        ttk.Style().theme_use('vista')
        App(root)
        root.mainloop()
    except Exception as exc:
        logging.exception('Application failure')
        messagebox.showerror('Chess Sparring', f'{exc}\n\nDetails: {folder / "app.log"}')
        root.destroy()
