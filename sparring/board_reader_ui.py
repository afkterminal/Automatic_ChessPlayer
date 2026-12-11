"""One-time visual calibration for the automatic read-only 2D board watcher."""
import tkinter as tk
from tkinter import messagebox, ttk

import chess
from PIL import ImageTk

from .board_reader import BoardReader
from .capture import capture_game
from . import windows


class BoardReaderControls:
    def calibrate_live_board(self):
        self.pause('Paused: calibrating the visible 2D board.')
        if self.target is None:
            self.status.set('Select the browser window containing your computer-bot game first.')
            return
        dialog = tk.Toplevel(self.root)
        dialog.title('Calibrate live 2D board')
        dialog.transient(self.root)
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='Set the game to its starting position, using flat 2D pieces.\n'
                  'Keep the board visible and its size/zoom unchanged after calibration.\n'
                  'Select the exact outer edges of the 64 squares in the preview.\n'
                  'Coordinates inside the squares are fine; exclude outside margins.\n'
                  'Calibration starts a new tracked game and preserves the previous PGN.',
                  wraplength=620).pack(anchor='w')
        orientation = tk.StringVar(value='White at bottom' if self.color.get() == 'White' else 'Black at bottom')
        ttk.Combobox(body, textvariable=orientation, values=('White at bottom', 'Black at bottom'),
                     state='readonly', width=24).pack(anchor='w', pady=10)
        ready = tk.BooleanVar(value=False)
        ttk.Checkbutton(body, text='The computer-bot board is at the initial position and uses 2D graphics.',
                        variable=ready).pack(anchor='w', pady=6)
        status = tk.StringVar()
        ttk.Label(body, textvariable=status, wraplength=620).pack(anchor='w', pady=6)

        def choose():
            if not ready.get():
                status.set('Verify the starting position before taking the calibration snapshot.')
                return
            target = self.target
            dialog.withdraw()
            try:
                windows.focus(target)
            except RuntimeError as exc:
                dialog.deiconify()
                status.set(str(exc))
                return

            def snapshot():
                try:
                    original = capture_game(target)
                except (ValueError, OSError) as exc:
                    dialog.deiconify()
                    status.set(str(exc))
                    return
                dialog.deiconify()
                preview = tk.Toplevel(dialog)
                preview.title('Drag around the exact 8×8 board — exclude outside margins')
                display = original.copy()
                display.thumbnail((1100, 700))
                width, height = display.size
                photo = ImageTk.PhotoImage(display)
                canvas = tk.Canvas(preview, width=width, height=height, cursor='crosshair')
                canvas.pack()
                canvas.create_image(0, 0, anchor='nw', image=photo)
                canvas.photo = photo
                anchor, selection = [], []

                def start(event):
                    anchor[:] = [max(0, min(width, event.x)), max(0, min(height, event.y))]
                    if selection:
                        canvas.delete(selection.pop())
                    selection.append(canvas.create_rectangle(*anchor, *anchor, outline='#ff9900', width=3))

                def drag(event):
                    if anchor:
                        canvas.coords(selection[0], *anchor,
                                      max(0, min(width, event.x)), max(0, min(height, event.y)))

                def finish(event):
                    if not anchor:
                        return
                    x0, x1 = sorted((anchor[0], max(0, min(width, event.x))))
                    y0, y1 = sorted((anchor[1], max(0, min(height, event.y))))
                    crop = (x0 / width, y0 / height, x1 / width, y1 / height)
                    bounds = tuple(round(value * original.size[index % 2]) for index, value in enumerate(crop))
                    try:
                        reader = BoardReader(white_bottom=orientation.get() == 'White at bottom')
                        reader.fit(original.crop(bounds))
                        if self.target != target:
                            raise ValueError('Selected game window changed. Reopen calibration.')
                        self.live_reader = reader
                        self.live_crop = crop
                        self.live_target = (target.hwnd, target.pid)
                        self.use_position(chess.Board())
                        self.vision_enabled.set(True)
                        self.vision_status.set('2D reader calibrated. Press F8 for automatic board watching.')
                        self.status.set('Ready: keep the board visible, press F8, and play the moves yourself.')
                        preview.destroy()
                        dialog.destroy()
                    except (ValueError, OSError) as exc:
                        messagebox.showerror('Calibration failed', str(exc), parent=preview)
                canvas.bind('<ButtonPress-1>', start)
                canvas.bind('<B1-Motion>', drag)
                canvas.bind('<ButtonRelease-1>', finish)
            self.root.after(400, snapshot)

        ttk.Button(body, text='Choose board in snapshot', command=choose).pack(anchor='e', pady=8)
