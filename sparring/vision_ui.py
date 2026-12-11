"""Nonblocking screen-reading controls and validation for the Tk app."""
import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import ImageTk

from .capture import capture_game
from .vision import Consensus, ORIENTATIONS, VisionError, VisionSettings, match_sequence, read_position
from . import windows


class VisionControls:
    def init_vision(self):
        self.vision_enabled = tk.BooleanVar(value=False)
        self.vision_settings = VisionSettings()
        self.vision_status = tk.StringVar(value='Screen reading off — enter observed moves manually.')
        self.vision_results = queue.Queue()
        self.vision_busy = False
        self.vision_due = 0.0
        self.vision_generation = 0
        self.screen_verified = False
        self.vision_failures = 0
        self.vision_consensus = Consensus()

    def build_vision_ui(self, outer):
        line = ttk.Frame(outer)
        line.pack(fill='x', pady=(8, 0))
        ttk.Checkbutton(line, text='Watch game from screen (local Ollama)',
                        variable=self.vision_enabled, command=self.change_vision).pack(side='left')
        ttk.Button(line, text='Vision settings / board crop', command=self.configure_vision).pack(side='left', padx=8)
        ttk.Button(line, text='Sync current game', command=self.sync_current_game).pack(side='left')
        ttk.Label(outer, textvariable=self.vision_status, wraplength=800).pack(anchor='w', pady=(4, 0))

    def invalidate_vision(self):
        self.vision_generation += 1
        self.screen_verified = False
        self.vision_failures = 0
        self.vision_consensus.reset()
        self.vision_due = 0.0

    def change_vision(self):
        if self.bot_practice():
            self.vision_enabled.set(False)
            self.vision_status.set('Bot practice uses manual FEN/move entry; screen capture is disabled.')
            return
        self.pause('Paused: screen-reading mode changed. Press F8 after checking both boards.')
        self.vision_status.set('Ollama screen reading enabled. Keep the full board visible in your game.'
                               if self.vision_enabled.get() else 'Screen reading off — enter observed moves manually.')
        try:
            self.save_settings()
        except (ValueError, OSError) as exc:
            self.fail(exc)

    def configure_vision(self):
        if self.bot_practice():
            self.status.set('Use Sync current game for a manually supplied FEN in this profile.')
            return
        self.pause('Paused: configuring local screen reading.')
        dialog = tk.Toplevel(self.root)
        dialog.title('Local Ollama vision settings')
        dialog.transient(self.root)
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill='both', expand=True)
        url = tk.StringVar(value=self.vision_settings.endpoint)
        model = tk.StringVar(value=self.vision_settings.model)
        interval = tk.StringVar(value=str(self.vision_settings.interval))
        orientation = tk.StringVar(value=self.vision_settings.orientation)
        crop = list(self.vision_settings.crop)
        crop_text = tk.StringVar(value=str(tuple(round(v, 3) for v in crop)))
        for row, (label, variable) in enumerate((('Ollama URL (loopback only)', url),
                                                ('Installed vision model', model),
                                                ('Seconds between readings', interval))):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky='w', pady=6)
            ttk.Entry(body, textvariable=variable, width=38).grid(row=row, column=1, padx=8)
        ttk.Label(body, text='Camera orientation').grid(row=3, column=0, sticky='w')
        ttk.Combobox(body, textvariable=orientation, values=ORIENTATIONS, state='readonly', width=35).grid(row=3, column=1)
        ttk.Label(body, text='Relative board crop').grid(row=4, column=0, sticky='w', pady=8)
        ttk.Label(body, textvariable=crop_text).grid(row=4, column=1, sticky='w')
        ttk.Label(body, text='Install Ollama, then run: ollama pull gemma3:4b\n'
                  'A vision model is required; text-only models cannot read images.\n'
                  'Auto needs visible coordinate labels. A fixed camera hint must match the game.\n'
                  'Two matching readings plus a legal transition are required. This cannot guarantee\n'
                  'correct recognition of an arbitrary 3D scene. Keep pieces unobscured.',
                  wraplength=620).grid(row=6, column=0, columnspan=2, sticky='w', pady=12)

        def reset_crop():
            crop[:] = [0, 0, 1, 1]
            crop_text.set('Whole game client area')

        def select_crop():
            if self.target is None:
                messagebox.showerror('Select game', 'Select your game window first.', parent=dialog)
                return
            dialog.withdraw()
            try:
                windows.focus(self.target)
            except RuntimeError as exc:
                dialog.deiconify()
                messagebox.showerror('Capture failed', str(exc), parent=dialog)
                return

            def capture():
                try:
                    screenshot = capture_game(self.target)
                except (ValueError, OSError) as exc:
                    dialog.deiconify()
                    messagebox.showerror('Capture failed', str(exc), parent=dialog)
                    return
                dialog.deiconify()
                preview = tk.Toplevel(dialog)
                preview.title('Drag around the entire board, including coordinate labels')
                original_width, original_height = screenshot.size
                screenshot.thumbnail((1000, 700))
                width, height = screenshot.size
                photo = ImageTk.PhotoImage(screenshot)
                canvas = tk.Canvas(preview, width=width, height=height, cursor='crosshair')
                canvas.pack()
                canvas.create_image(0, 0, anchor='nw', image=photo)
                canvas.photo = photo
                anchor = []
                selection = []

                def begin(event):
                    anchor[:] = [max(0, min(width, event.x)), max(0, min(height, event.y))]
                    if selection:
                        canvas.delete(selection.pop())
                    selection.append(canvas.create_rectangle(*anchor, *anchor, outline='#ff9900', width=3))

                def drag(event):
                    if anchor:
                        canvas.coords(selection[0], *anchor, max(0, min(width, event.x)), max(0, min(height, event.y)))

                def end(event):
                    if not anchor:
                        return
                    x0, x1 = sorted((anchor[0], max(0, min(width, event.x))))
                    y0, y1 = sorted((anchor[1], max(0, min(height, event.y))))
                    if (x1 - x0) / width * original_width < 128 or (y1 - y0) / height * original_height < 128:
                        messagebox.showerror('Crop too small', 'Select a board area of at least 128×128 pixels.', parent=preview)
                        return
                    crop[:] = [x0 / width, y0 / height, x1 / width, y1 / height]
                    crop_text.set(str(tuple(round(v, 3) for v in crop)))
                    preview.destroy()
                canvas.bind('<ButtonPress-1>', begin)
                canvas.bind('<B1-Motion>', drag)
                canvas.bind('<ButtonRelease-1>', end)
            self.root.after(400, capture)

        crop_buttons = ttk.Frame(body)
        crop_buttons.grid(row=5, column=0, columnspan=2, sticky='w')
        ttk.Button(crop_buttons, text='Select board in game preview', command=select_crop).pack(side='left')
        ttk.Button(crop_buttons, text='Use whole game window', command=reset_crop).pack(side='left', padx=8)

        def save():
            try:
                self.vision_settings = VisionSettings(url.get().strip(), model.get().strip(),
                                                      float(interval.get()), orientation.get(), tuple(crop))
                self.invalidate_vision()
                self.save_settings()
                self.vision_status.set(f'Vision configured: {self.vision_settings.model}. Press F8 to resume.')
                dialog.destroy()
            except (ValueError, OSError) as exc:
                messagebox.showerror('Invalid settings', str(exc), parent=dialog)
        ttk.Button(body, text='Save', command=save).grid(row=7, column=1, sticky='e')

    def poll_vision(self):
        if self.bot_practice():
            return
        try:
            while True:
                token, placement, error = self.vision_results.get_nowait()
                self.vision_busy = False
                current = (self.epoch, self.vision_generation, self.session.board.fen())
                if token != current or not self.active or not self.vision_enabled.get():
                    continue
                if error:
                    self.vision_consensus.reset()
                    self.vision_failures += 1
                    self.vision_status.set(str(error)[:240])
                    if self.vision_failures >= 3:
                        self.fail(ValueError(f'Screen reading failed three times: {error}'))
                else:
                    self.accept_vision(placement)
        except queue.Empty:
            pass
        if (not self.active or not self.vision_enabled.get() or self.vision_busy
                or self.thinking or self.sending or time.monotonic() < self.vision_due
                or self.session.board.is_game_over(claim_draw=True)):
            return
        self.vision_due = time.monotonic() + self.vision_settings.interval
        self.vision_busy = True
        token = (self.epoch, self.vision_generation, self.session.board.fen())
        target, settings = self.target, self.vision_settings
        self.vision_status.set(f'Reading game window with {settings.model}…')

        def worker():
            try:
                if target is None:
                    raise ValueError('Select your game window before reading the screen.')
                screenshot = capture_game(target, settings.crop)
                placement = read_position(screenshot, settings)
                self.vision_results.put((token, placement, None))
            except Exception as exc:
                self.vision_results.put((token, None, exc))
        threading.Thread(target=worker, daemon=True).start()

    def accept_vision(self, placement):
        try:
            moves = match_sequence(self.session.board, placement, self.session.bot_color,
                                   allow_own_moves=self.advice_only.get())
            if not self.vision_consensus.observe(self.session.board.fen(), placement):
                self.vision_status.set('First valid reading. Waiting for a fresh matching reading…')
                return
            self.vision_failures = 0
            self.screen_verified = True
            if moves:
                for move in moves:
                    is_opponent = self.session.board.turn != self.session.bot_color
                    who = 'Opponent' if is_opponent else 'Your'
                    self.session.push(move, f'{who} move detected from two matching local Ollama readings')
                self.invalidate_analysis()
                self.vision_consensus.reset()
                self.render()
                coordinates = ', '.join(move.uci() for move in moves)
                self.status.set(f'Move(s) seen: {coordinates}.')
                self.vision_status.set(f'Confirmed {coordinates}; updating full-strength analysis.')
            else:
                self.vision_status.set('Screen matches tracked position. Watching for the opponent move.')
            self.maybe_play()
        except VisionError as exc:
            self.vision_consensus.reset()
            self.screen_verified = False
            self.vision_failures += 1
            self.vision_status.set(str(exc))
            if self.vision_failures >= 3:
                self.fail(exc)
        except OSError as exc:
            self.fail(exc)
