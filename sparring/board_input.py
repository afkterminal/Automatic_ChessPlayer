"""Direct manipulation of the app's board, independent of external windows."""
import tkinter as tk
from tkinter import ttk

import chess


class BoardInputControls:
    def init_board_input(self):
        self.board_selected = None
        self.board_press_source = None
        self.board_press_fen = None
        self.board_press_epoch = None
        self.board_press_point = None
        self.board_dragged = False
        self.board_ghost = None
        self.piece_items = {}
        self.board_turn = tk.StringVar(value='White to move')

    def build_board_toolbar(self, parent):
        ttk.Label(parent, textvariable=self.board_turn, font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=6)
        ttk.Button(row, text='Move both sides manually', command=self.activate_manual_board).pack(side='left')
        ttk.Button(row, text='Undo last move', command=self.undo_board_move).pack(side='left', padx=6)

    def bind_board_input(self):
        self.canvas.bind('<ButtonPress-1>', self.board_press)
        self.canvas.bind('<B1-Motion>', self.board_drag)
        self.canvas.bind('<ButtonRelease-1>', self.board_release)
        self.canvas.bind('<ButtonPress-3>', lambda _: self.cancel_board_selection())
        self.canvas.bind('<Escape>', lambda _: self.cancel_board_selection())

    def board_square_at(self, x, y):
        if not (20 <= x < 340 and 20 <= y < 340):
            return None
        col, row = int((x - 20) // 40), int((y - 20) // 40)
        return chess.square(col, 7 - row) if self.session.bot_color else chess.square(7 - col, row)

    def board_square_center(self, square):
        file, rank = chess.square_file(square), chess.square_rank(square)
        col, row = (file, 7 - rank) if self.session.bot_color else (7 - file, rank)
        return 40 + col * 40, 40 + row * 40

    def clear_board_pointer(self):
        self.board_press_source = None
        self.board_press_fen = None
        self.board_press_epoch = None
        self.board_press_point = None
        self.board_dragged = False
        self.board_ghost = None

    def cancel_board_selection(self):
        self.board_selected = None
        self.clear_board_pointer()
        self.render()

    def activate_manual_board(self):
        from .analysis_ui import BOARD_PROFILE
        self.practice_profile.set(BOARD_PROFILE)
        self.advice_only.set(True)
        self.vision_enabled.set(False)
        self.change_play_mode()
        self.cancel_board_selection()
        self.status.set('Manual board: move White and Black in turn by dragging or clicking two squares.'
                        if not self.stopped and not self.recovery else
                        'Manual board selected. Start a new game or synchronize the position before editing.')

    def board_editable(self):
        if self.stopped or self.recovery:
            self.status.set('Start a new game or synchronize the position before moving pieces.')
            return False
        if self.sending or self.vision_enabled.get() or not (self.advice_only.get() or self.manual_board_profile()):
            self.status.set('Click Move both sides manually to pause watching/automatic play first.')
            return False
        if self.session.board.is_game_over(claim_draw=True):
            self.status.set('Game over. Undo a move or start a new game.')
            return False
        return True

    def board_press(self, event):
        if not self.board_editable():
            return
        if not self.manual_board_profile():
            self.activate_manual_board()
        self.canvas.focus_set()
        square = self.board_square_at(event.x, event.y)
        if square is None:
            self.cancel_board_selection()
            return
        board = self.session.board
        piece = board.piece_at(square)
        if piece is not None and piece.color == board.turn:
            self.board_selected = square
        elif self.board_selected is None:
            self.status.set(f'{"White" if board.turn else "Black"} to move. Select a piece of that color.')
            return
        self.board_press_source = self.board_selected
        self.board_press_fen = board.fen()
        self.board_press_epoch = self.epoch
        self.board_press_point = (event.x, event.y)
        self.board_dragged = False
        self.render()

    def board_drag(self, event):
        source = self.board_press_source
        if (source is None or self.board_press_fen != self.session.board.fen()
                or self.board_press_epoch != self.epoch):
            return
        if self.board_square_at(*self.board_press_point) != source:
            return  # Second click chooses a destination; it does not start a drag.
        if abs(event.x - self.board_press_point[0]) + abs(event.y - self.board_press_point[1]) < 5:
            return
        self.board_dragged = True
        item = self.piece_items.get(source)
        if item:
            self.canvas.itemconfigure(item, state='hidden')
        if self.board_ghost is None:
            piece = self.session.board.piece_at(source)
            self.board_ghost = self.canvas.create_text(event.x, event.y, text=piece.unicode_symbol(),
                                                       font=('Segoe UI Symbol', 29), fill='#161f24')
        else:
            self.canvas.coords(self.board_ghost, event.x, event.y)

    def board_release(self, event):
        source, fen, epoch = self.board_press_source, self.board_press_fen, self.board_press_epoch
        target = self.board_square_at(event.x, event.y)
        self.clear_board_pointer()
        if source is None:
            return
        if fen != self.session.board.fen() or epoch != self.epoch:
            self.board_selected = None
            self.status.set('The position changed during the gesture. Select the piece again.')
            self.render()
            return
        if target is None:
            self.board_selected = None
            self.status.set('Move canceled: drop inside the board.')
            self.render()
            return
        if source == target:
            self.render()  # A first click keeps the source selected.
            return
        self.play_board_move(source, target, fen)

    def choose_promotion(self):
        selected = []
        dialog = tk.Toplevel(self.root)
        dialog.title('Promote pawn')
        dialog.transient(self.root)
        ttk.Label(dialog, text='Choose the promotion piece:', padding=12).pack()
        row = ttk.Frame(dialog, padding=10)
        row.pack()

        def choose(piece):
            selected.append(piece)
            dialog.destroy()
        for name, piece in (('Queen', chess.QUEEN), ('Rook', chess.ROOK),
                            ('Bishop', chess.BISHOP), ('Knight', chess.KNIGHT)):
            ttk.Button(row, text=name, command=lambda value=piece: choose(value)).pack(side='left', padx=3)
        ttk.Button(dialog, text='Cancel', command=dialog.destroy).pack(pady=(0, 10))
        dialog.grab_set()
        self.root.wait_window(dialog)
        return selected[0] if selected else None

    def play_board_move(self, source, target, expected_fen=None):
        if not self.board_editable():
            self.render()
            return
        board = self.session.board
        epoch = self.epoch
        expected_fen = expected_fen or board.fen()
        candidates = [move for move in board.legal_moves if move.from_square == source and move.to_square == target]
        if not candidates:
            self.status.set(f'Illegal move {chess.square_name(source)}–{chess.square_name(target)}. Choose a legal square.')
            self.render()
            return
        if candidates[0].promotion:
            choice = self.choose_promotion()
            if choice is None:
                self.board_selected = None
                self.render()
                return
            candidates = [move for move in candidates if move.promotion == choice]
        if (self.session.board.fen() != expected_fen or self.epoch != epoch
                or not candidates or not self.board_editable()):
            self.status.set('Position changed or move canceled. Try again.')
            self.render()
            return
        self.board_selected = None
        self.observed_move.set(candidates[0].uci())
        self.opponent_move()

    def undo_board_move(self):
        from .core import engine_manager
        if not self.manual_board_profile():
            self.status.set('Select Move both sides manually before undoing recorded board moves.')
            return
        if self.stopped or self.recovery:
            self.status.set('Start a new game or synchronize the position before undoing moves.')
            return
        if not self.session.board.move_stack:
            self.status.set('No recorded move to undo.')
            return
        try:
            self.epoch += 1
            engine_manager.reset()
            self.session.undo()
            self.invalidate_vision()
            self.invalidate_analysis()
            self.board_selected = None
            self.clear_board_pointer()
            self.render()
            self.status.set('Last move undone. Analysis is updating.')
            self.request_analysis(force=True)
        except (ValueError, OSError) as exc:
            self.fail(exc)

    def draw_board_input(self):
        board = self.session.board
        side = 'White' if board.turn else 'Black'
        role = 'your move' if board.turn == self.session.bot_color else 'opponent’s move'
        self.board_turn.set(f'{side} to move — {role}' + (' (check)' if board.is_check() else ''))
        if board.is_game_over(claim_draw=True):
            self.board_turn.set(f'Game over: {board.result(claim_draw=True)} — Undo or New game')
        if self.board_selected is not None:
            piece = board.piece_at(self.board_selected)
            if piece is None or piece.color != board.turn:
                self.board_selected = None
        if self.board_selected is not None:
            x, y = self.board_square_center(self.board_selected)
            self.canvas.create_rectangle(x - 19, y - 19, x + 19, y + 19, outline='#db9e14', width=3)
            for move in board.legal_moves:
                if move.from_square == self.board_selected:
                    x, y = self.board_square_center(move.to_square)
                    if board.piece_at(move.to_square):
                        self.canvas.create_oval(x - 17, y - 17, x + 17, y + 17, outline='#d79a10', width=3)
                    else:
                        self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill='#4b685c', outline='')
