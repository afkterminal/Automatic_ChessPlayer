"""Live coaching, observed-move review, and explicit midgame synchronization."""
import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

import chess

from .analysis import analyze_position, validated_fen
from .capture import capture_game
from .core import GameSession, strength_label, engine_manager, StaleEngineResult
from .vision import read_position
from . import windows

LOCAL_PROFILE = 'Local game'
BOT_PROFILE = 'Chess.com computer bots — manual'
LIVE_PROFILE = 'Chess.com computer bots — live screen'
BOARD_PROFILE = 'Manual board — move both sides'


class AnalysisControls:
    def init_analysis(self):
        self.advice_only = tk.BooleanVar(value=True)
        self.practice_profile = tk.StringVar(value=LOCAL_PROFILE)
        self.observed_move = tk.StringVar()
        self.advice_text = tk.StringVar(value='Start watching or click Analyze now for the best inputs.')
        self.candidate_text = tk.StringVar(value='')
        self.review_text = tk.StringVar(value='Opponent review appears after an observed opponent move.')
        self.ideas_text = tk.StringVar(value='Winning ideas appear after analysis.')
        self.analysis_results = queue.Queue()
        self.analysis_busy = False
        self.analysis_generation = 0
        self.analysis_requested = None
        self.current_analysis = None

    def build_analysis_ui(self, parent):
        ttk.Label(parent, text='BEST INPUT', font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        ttk.Label(parent, textvariable=self.advice_text, wraplength=390,
                  font=('Segoe UI', 12, 'bold')).pack(anchor='w', pady=6)
        ttk.Label(parent, textvariable=self.candidate_text, wraplength=390).pack(anchor='w', pady=6)
        ttk.Label(parent, text='WINNING IDEAS / THREATS', font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(6, 0))
        ttk.Label(parent, textvariable=self.ideas_text, wraplength=390).pack(anchor='w', pady=4)
        controls = ttk.Frame(parent)
        controls.pack(anchor='w')
        ttk.Button(controls, text='Analyze now', command=lambda: self.request_analysis(force=True)).pack(side='left')
        ttk.Button(controls, text='Copy best input', command=self.copy_best_input).pack(side='left', padx=6)
        ttk.Separator(parent).pack(fill='x', pady=10)
        ttk.Label(parent, text='OPPONENT’S LAST MOVE', font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        ttk.Label(parent, textvariable=self.review_text, wraplength=390).pack(anchor='w', pady=6)
        ttk.Label(parent, text='Full-strength analysis · evaluations favor White when positive.\n'
                  'Estimated move loss uses short engine searches, not a guaranteed verdict.',
                  wraplength=390).pack(anchor='w', pady=6)
        entry_row = ttk.Frame(parent)
        entry_row.pack(fill='x', pady=6)
        self.analysis_move_entry = ttk.Entry(entry_row, textvariable=self.observed_move, width=15)
        self.analysis_move_entry.pack(side='left', fill='x', expand=True)
        self.analysis_move_entry.bind('<Return>', lambda _: self.opponent_move())
        ttk.Button(entry_row, text='Record move (e4 / e2e4)', command=self.opponent_move).pack(side='left', padx=6)

    def bot_practice(self):
        return self.practice_profile.get() in (BOT_PROFILE, LIVE_PROFILE)

    def manual_bot_practice(self):
        return self.practice_profile.get() in (BOT_PROFILE, BOARD_PROFILE)

    def manual_board_profile(self):
        return self.practice_profile.get() == BOARD_PROFILE

    def live_bot_practice(self):
        return self.practice_profile.get() == LIVE_PROFILE

    def change_profile(self, _=None):
        if self.bot_practice() or self.manual_board_profile():
            self.advice_only.set(True)
            self.vision_enabled.set(False)
        self.change_play_mode()
        self.status.set('Manual board: drag pieces or click source and destination; move both sides in turn.' if self.manual_board_profile()
                        else 'Live profile: select the browser window and click Calibrate live board.' if self.live_bot_practice()
                        else 'Bot practice: record both sides’ moves in order; play suggestions manually on the board.'
                        if self.manual_bot_practice() else 'Local game profile selected. Press F8 to resume.')
        if not self.stopped and not self.live_bot_practice():
            self.request_analysis(force=True)

    def invalidate_analysis(self):
        self.analysis_generation += 1
        self.analysis_requested = None
        self.current_analysis = None
        self.draw_best_move_arrow()
        self.advice_text.set('Position changed — waiting for analysis.')
        self.candidate_text.set('')
        self.review_text.set('Opponent review is pending for this position.')
        self.ideas_text.set('Waiting for analysis of this position.')

    def draw_best_move_arrow(self):
        """Overlay only a legal recommendation for the currently displayed position."""
        if not hasattr(self, 'canvas'):
            return
        self.canvas.delete('best_move_arrow')
        result = self.current_analysis
        if (self.session is None or result is None or not result.candidates
                or result.fen != self.session.board.fen()
                or (self.live_bot_practice() and (not self.screen_verified
                    or self.session.board.turn != self.session.bot_color))):
            return
        try:
            move = chess.Move.from_uci(result.candidates[0].uci)
        except ValueError:
            return
        if move not in self.session.board.legal_moves:
            return
        source = self.board_square_center(move.from_square)
        target = self.board_square_center(move.to_square)
        self.canvas.create_line(*source, *target, fill='#d32f2f', width=5,
                                arrow=tk.LAST, arrowshape=(12, 15, 6),
                                tags=('best_move_arrow',))
        if self.board_ghost is not None:
            self.canvas.tag_raise(self.board_ghost)

    def change_play_mode(self):
        if self.bot_practice() or self.manual_board_profile():
            self.advice_only.set(True)
            self.vision_enabled.set(False)
        self.confirm_automatic_typing()
        self.pause('Paused: play mode changed. Press F8 to resume.')
        self.epoch += 1
        self.thinking = False
        self.pending = None
        self.invalidate_analysis()
        try:
            self.save_settings()
        except (ValueError, OSError) as exc:
            self.fail(exc)

    def copy_best_input(self):
        if self.live_bot_practice() and not self.screen_verified:
            self.status.set('Wait for the live board position to be confirmed before copying a move.')
            return
        if self.session.board.turn != self.session.bot_color:
            self.status.set('Opponent to move. Wait for their reply before copying your input.')
            return
        if (self.current_analysis is None or not self.current_analysis.candidates
                or self.current_analysis.fen != self.session.board.fen()):
            self.status.set('No current recommendation to copy. Click Analyze now.')
            return
        self.root.clipboard_clear()
        top = self.current_analysis.candidates[0]
        self.root.clipboard_append(top.san if self.bot_practice() or self.manual_board_profile() else top.uci)
        self.status.set('Copied move notation. Move the piece on the displayed board when ready.' if self.manual_board_profile()
                        else 'Copied move notation. Make the move manually on the bot board.' if self.bot_practice()
                        else 'Copied coordinates. Paste into your game and press Enter.')

    def request_analysis(self, force=False):
        if self.stopped or self.closed or self.analysis_busy:
            return
        if self.vision_enabled.get() and not self.manual_bot_practice() and not self.screen_verified and not force:
            return
        try:
            settings = self.settings()
            seconds = settings.move_time
        except ValueError as exc:
            self.fail(exc)
            return
        board = self.session.board.copy()
        key = (self.epoch, self.analysis_generation, board.fen(), seconds, self.session.bot_color,
               settings.analysis_threads, settings.analysis_hash_mb)
        if key == self.analysis_requested and not force:
            return
        if force:
            self.analysis_generation += 1
            key = (self.epoch, self.analysis_generation, board.fen(), seconds, self.session.bot_color,
                   settings.analysis_threads, settings.analysis_hash_mb)
        self.analysis_requested = key
        self.analysis_busy = True
        self.advice_text.set('Analyzing with full-strength Stockfish…')
        color = self.session.bot_color

        def worker():
            try:
                self.analysis_results.put((key, analyze_position(board, seconds, color,
                    threads=settings.analysis_threads, hash_mb=settings.analysis_hash_mb), None))
            except Exception as exc:
                self.analysis_results.put((key, None, exc))
        threading.Thread(target=worker, daemon=True).start()

    def poll_analysis(self):
        try:
            while True:
                key, result, error = self.analysis_results.get_nowait()
                self.analysis_busy = False
                if (key != self.analysis_requested or key[:2] != (self.epoch, self.analysis_generation)
                        or key[2] != self.session.board.fen()):
                    continue
                if self.active and self.live_bot_practice() and not self.screen_verified:
                    self.analysis_requested = None
                    continue
                if error:
                    if isinstance(error, StaleEngineResult):
                        self.analysis_requested = None
                        continue
                    self.advice_text.set(f'Analysis failed: {error}')
                    continue
                self.current_analysis = result
                self.draw_best_move_arrow()
                if result.candidates:
                    top = result.candidates[0]
                    if self.session.board.turn == self.session.bot_color:
                        instruction = (f'Play {top.san}: {top.uci[:2]} → {top.uci[2:4]}' if self.bot_practice() or self.manual_board_profile()
                                       else f'Enter {top.uci} + Enter')
                        self.advice_text.set(f'{instruction}\n{top.san} · {top.evaluation}')
                    else:
                        self.advice_text.set(f'Opponent to move. Expected best: {top.san} ({top.uci})')
                    self.candidate_text.set('\n'.join(
                        f'{index}. {line.san} ({line.uci}) · {line.evaluation}\n   {line.continuation}'
                        for index, line in enumerate(result.candidates, 1)))
                else:
                    self.advice_text.set(f'Game over: {self.session.board.result(claim_draw=True)}')
                    self.candidate_text.set('')
                self.review_text.set(result.opponent_review)
                self.ideas_text.set('\n'.join(result.winning_ideas) or 'No further moves to analyze.')
                node = self.session.node
                if result.review_distance is not None:
                    for _ in range(result.review_distance):
                        node = node.parent
                if result.review_distance is not None and node is not self.session.game:
                    review_marker = 'Coach: '
                    comment = node.comment.split(review_marker, 1)[0].strip()
                    node.comment = (comment + ' ' + review_marker + result.opponent_review).strip()
                    try:
                        self.session.save()
                    except OSError as exc:
                        self.fail(exc)
        except queue.Empty:
            pass
        if (self.active or self.manual_bot_practice()) and not self.sending:
            self.request_analysis()

    def use_position(self, board):
        """Keep the previous PGN and begin a new log rooted at an explicit FEN."""
        if not board.is_valid():
            raise ValueError('Cannot synchronize an illegal position.')
        settings = self.settings()
        self.pause('Paused: current position synchronized. Press F8 to watch.')
        engine_manager.reset()
        self.session.finish('abandoned: position resynchronized')
        self.epoch += 1
        self.thinking = False
        self.pending = None
        self.index = 0
        self.recovery = False
        self.stopped = False
        # Reconstruct from FEN so unavailable prior history is not fabricated.
        self.session = GameSession(self.home / 'games', self.color.get() == 'White',
                                   settings.elo, board=chess.Board(board.fen(en_passant='fen')))
        self.configure_session_metadata()
        self.session.game.headers['Synchronization'] = 'User-confirmed current-game FEN'
        self.session.save()
        self.invalidate_analysis()
        self.render()
        self.request_analysis(force=True)

    def sync_current_game(self):
        self.pause('Paused: synchronize the current game before continuing.')
        dialog = tk.Toplevel(self.root)
        dialog.title('Synchronize current game')
        dialog.transient(self.root)
        body = ttk.Frame(dialog, padding=14)
        body.pack(fill='both', expand=True)
        instructions = ('Paste the game’s complete FEN. This profile uses manual position entry.\n'
                        if self.bot_practice() else
                        'Paste the game’s complete FEN, or read its board from the screen.\n')
        ttk.Label(body, text=instructions +
                  'A board image cannot reveal turn, castling history, en passant, or draw counters.\n'
                  'Verify these fields and the piece placement before using the position.',
                  wraplength=700).pack(anchor='w')
        fen = tk.StringVar()
        ttk.Entry(body, textvariable=fen, width=100).pack(fill='x', pady=10)
        fields = ttk.Frame(body)
        fields.pack(fill='x')
        turn = tk.StringVar(value='White')
        rights = tk.StringVar(value='-')
        ep = tk.StringVar(value='-')
        half = tk.StringVar(value='0')
        full = tk.StringVar(value='1')
        ttk.Label(fields, text='To move').pack(side='left')
        ttk.Combobox(fields, textvariable=turn, values=('White', 'Black'), state='readonly', width=7).pack(side='left', padx=6)
        for label, variable, width in (('Castling', rights, 6), ('En passant', ep, 4),
                                       ('Halfmove', half, 4), ('Fullmove', full, 4)):
            ttk.Label(fields, text=label).pack(side='left')
            ttk.Entry(fields, textvariable=variable, width=width).pack(side='left', padx=5)
        ttk.Label(body, text='Fields above are appended to a screen-read placement. For a pasted full FEN, edit the FEN directly.\n'
                  'Castling: KQkq or -; en passant: target square or -. Choose your side in the main window.\n'
                  'Unknown move counters affect draw rules; enter the game’s actual values when available.',
                  wraplength=700).pack(anchor='w', pady=8)
        info = tk.StringVar(value='Nothing has been read or applied yet.')
        ttk.Label(body, textvariable=info, wraplength=700).pack(anchor='w', pady=8)
        verified = tk.BooleanVar(value=False)
        ttk.Checkbutton(body, text='I verified the board, side to move, history fields, and my selected side.',
                        variable=verified).pack(anchor='w')
        local_results = queue.Queue()
        token = (self.epoch, self.vision_generation)
        reading = [False]

        def read_screen():
            if self.manual_bot_practice():
                info.set('Bot practice uses manually supplied FEN/moves. Screen capture is disabled in this profile.')
                return
            if self.live_bot_practice() and self.live_reader is None:
                info.set('Calibrate from the starting position first, or paste a complete FEN manually.')
                return
            if reading[0]:
                return
            if self.target is None:
                messagebox.showerror('Select game', 'Select the game window first.', parent=dialog)
                return
            reading[0] = True
            verified.set(False)
            info.set('Reading two fresh images. Keep the game window visible until this dialog returns.')
            dialog.withdraw()
            try:
                windows.focus(self.target)
            except RuntimeError as exc:
                dialog.deiconify()
                reading[0] = False
                info.set(str(exc))
                return
            target, settings = self.target, self.vision_settings
            reader, crop = (self.live_reader, self.live_crop) if self.live_bot_practice() else (None, settings.crop)

            def worker():
                try:
                    first_image = capture_game(target, crop)
                    first = reader.read(first_image) if reader else read_position(first_image, settings)
                    time.sleep(0.6)
                    second_image = capture_game(target, crop)
                    second = reader.read(second_image) if reader else read_position(second_image, settings)
                    if first != second:
                        raise ValueError('Screen readings differed. Wait for a stable board and retry.')
                    local_results.put((second, None))
                except Exception as exc:
                    local_results.put((None, exc))

            def start():
                if dialog.winfo_exists():
                    threading.Thread(target=worker, daemon=True).start()
            self.root.after(400, start)

        def poll():
            if not dialog.winfo_exists():
                return
            try:
                placement, error = local_results.get_nowait()
                reading[0] = False
                dialog.deiconify()
                dialog.lift()
                if token != (self.epoch, self.vision_generation):
                    info.set('Game or mode changed. Close and reopen synchronization.')
                elif error:
                    info.set(str(error))
                else:
                    fen.set(f'{placement} {"w" if turn.get() == "White" else "b"} '
                            f'{rights.get()} {ep.get()} {half.get()} {full.get()}')
                    info.set('Two matching board readings received. Verify and correct the FEN before using it.')
            except queue.Empty:
                pass
            self.root.after(100, poll)

        def apply():
            try:
                if reading[0]:
                    raise ValueError('Wait for screen reading to finish.')
                if not verified.get():
                    raise ValueError('Verify the full position and select the confirmation checkbox first.')
                board = validated_fen(fen.get())
                self.use_position(board)
                dialog.destroy()
            except (ValueError, OSError) as exc:
                messagebox.showerror('Cannot synchronize', str(exc), parent=dialog)

        actions = ttk.Frame(body)
        actions.pack(fill='x', pady=8)
        ttk.Button(actions, text='Read current board from screen', command=read_screen,
                   state='disabled' if self.manual_bot_practice() else 'normal').pack(side='left')
        ttk.Button(actions, text='Use verified position', command=apply).pack(side='right')
        self.root.after(100, poll)
