"""Small Win32 adapter: no administrator privileges or global keyboard hooks."""
from __future__ import annotations

import ctypes as c
from ctypes import wintypes as w
import os
import queue
import threading
from dataclasses import dataclass

if os.name != 'nt':
    raise RuntimeError('Keyboard control requires Windows.')

user32 = c.WinDLL('user32', use_last_error=True)


def enable_dpi_awareness():
    # Keep capture rectangles in physical pixels when the game moves between
    # monitors with different scaling. Must run before any Tk windows exist.
    try:
        user32.SetProcessDpiAwarenessContext.argtypes = [c.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = w.BOOL
        user32.SetProcessDpiAwarenessContext(c.c_void_p(-4))  # Per-monitor aware V2
    except AttributeError:
        user32.SetProcessDPIAware()


enable_dpi_awareness()


class KEYBDINPUT(c.Structure):
    _fields_ = [('wVk', w.WORD), ('wScan', w.WORD), ('dwFlags', w.DWORD),
                ('time', w.DWORD), ('dwExtraInfo', c.c_size_t)]


class MOUSEINPUT(c.Structure):
    _fields_ = [('dx', w.LONG), ('dy', w.LONG), ('mouseData', w.DWORD),
                ('dwFlags', w.DWORD), ('time', w.DWORD), ('dwExtraInfo', c.c_size_t)]


class HARDWAREINPUT(c.Structure):
    _fields_ = [('uMsg', w.DWORD), ('wParamL', w.WORD), ('wParamH', w.WORD)]


class INPUTUNION(c.Union):
    _fields_ = [('ki', KEYBDINPUT), ('mi', MOUSEINPUT), ('hi', HARDWAREINPUT)]


class INPUT(c.Structure):
    _anonymous_ = ('value',)
    _fields_ = [('type', w.DWORD), ('value', INPUTUNION)]


ENUMPROC = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
user32.EnumWindows.argtypes = [ENUMPROC, w.LPARAM]
user32.GetForegroundWindow.restype = w.HWND
user32.IsWindow.argtypes = [w.HWND]
user32.IsWindowVisible.argtypes = [w.HWND]
user32.GetWindowTextLengthW.argtypes = [w.HWND]
user32.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
user32.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
user32.SetForegroundWindow.argtypes = [w.HWND]
user32.ShowWindow.argtypes = [w.HWND, c.c_int]
user32.SendInput.argtypes = [w.UINT, c.POINTER(INPUT), c.c_int]
user32.SendInput.restype = w.UINT
user32.RegisterHotKey.argtypes = [w.HWND, c.c_int, w.UINT, w.UINT]
user32.UnregisterHotKey.argtypes = [w.HWND, c.c_int]
user32.PeekMessageW.argtypes = [c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT]


@dataclass(frozen=True)
class Window:
    hwnd: int
    pid: int
    title: str


def process_id(hwnd: int) -> int:
    pid = w.DWORD()
    user32.GetWindowThreadProcessId(hwnd, c.byref(pid))
    return pid.value


def list_windows() -> list[Window]:
    result = []

    @ENUMPROC
    def visit(hwnd, _):
        length = user32.GetWindowTextLengthW(hwnd)
        if user32.IsWindowVisible(hwnd) and length and process_id(hwnd) != os.getpid():
            title = c.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title, len(title))
            result.append(Window(hwnd, process_id(hwnd), title.value))
        return True

    user32.EnumWindows(visit, 0)
    return sorted(result, key=lambda item: item.title.casefold())


def focus(window: Window) -> None:
    if not user32.IsWindow(window.hwnd) or process_id(window.hwnd) != window.pid:
        raise RuntimeError('The selected game window has closed. Select it again.')
    user32.ShowWindow(window.hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(window.hwnd)


def press(window: Window, character: str) -> None:
    if (not user32.IsWindow(window.hwnd) or process_id(window.hwnd) != window.pid
            or user32.GetForegroundWindow() != window.hwnd):
        raise RuntimeError('Game lost focus. No more keys were sent.')
    if any(user32.GetAsyncKeyState(key) & 0x8000 for key in
           (0x10, 0x11, 0x12, 0x5B, 0x5C)):
        raise RuntimeError('Release Shift/Ctrl/Alt/Windows before sending moves.')
    if user32.GetKeyState(0x14) & 1:
        raise RuntimeError('Turn Caps Lock off before sending moves.')
    vk = 0x0D if character == '\n' else ord(character.upper())
    events = (INPUT * 2)()
    events[0].type = events[1].type = 1  # INPUT_KEYBOARD
    events[0].ki = KEYBDINPUT(vk, 0, 0, 0, 0)
    events[1].ki = KEYBDINPUT(vk, 0, 2, 0, 0)  # KEYEVENTF_KEYUP
    sent = user32.SendInput(2, events, c.sizeof(INPUT))
    if sent != 2:
        # Best-effort key-up if Windows accepted only the first event.
        user32.SendInput(1, c.byref(events[1]), c.sizeof(INPUT))
        raise RuntimeError('Windows blocked input. Run both apps at the same privilege level.')


class Hotkeys:
    def __init__(self):
        # Tk consumes thread messages, so RegisterHotKey must live on a separate
        # thread with its own message queue rather than Tk's event thread.
        self.events = queue.Queue()
        self.ready = threading.Event()
        self.stopping = threading.Event()
        self.error = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        if not self.ready.wait(3):
            self.close()
            raise RuntimeError('Could not initialize global hotkeys.')
        if self.error:
            raise RuntimeError(self.error)

    def _run(self):
        registered = []
        try:
            for ident, vk in ((1, 0x77), (2, 0x78)):  # F8, F9
                if not user32.RegisterHotKey(None, ident, 0x4000, vk):
                    self.error = 'F8/F9 are in use by another app. Close it and relaunch.'
                    return
                registered.append(ident)
            self.ready.set()
            message = w.MSG()
            while not self.stopping.is_set():
                while user32.PeekMessageW(c.byref(message), None, 0x0312, 0x0312, 1):
                    self.events.put(message.wParam)
                self.stopping.wait(0.015)
        finally:
            for ident in registered:
                user32.UnregisterHotKey(None, ident)
            self.ready.set()

    def poll(self) -> list[int]:
        result = []
        try:
            while True:
                result.append(self.events.get_nowait())
        except queue.Empty:
            pass
        return result

    def close(self):
        self.stopping.set()
        self.thread.join(timeout=1)
