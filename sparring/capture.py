"""Capture only the explicitly selected game's visible client area."""
import ctypes as c
from ctypes import wintypes as w

from PIL import ImageGrab

from .windows import Window, process_id, user32

user32.GetClientRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
user32.ClientToScreen.argtypes = [w.HWND, c.POINTER(w.POINT)]
user32.IsIconic.argtypes = [w.HWND]


def capture_game(window: Window, crop=(0.0, 0.0, 1.0, 1.0), require_foreground=True):
    if not user32.IsWindow(window.hwnd) or process_id(window.hwnd) != window.pid:
        raise ValueError('Selected game window closed. Select it again.')
    if user32.IsIconic(window.hwnd):
        raise ValueError('Restore the game window before reading the screen.')
    if require_foreground and user32.GetForegroundWindow() != window.hwnd:
        raise ValueError('Game lost focus. Screen reading paused.')
    rect, origin = w.RECT(), w.POINT(0, 0)
    if not user32.GetClientRect(window.hwnd, c.byref(rect)) or not user32.ClientToScreen(window.hwnd, c.byref(origin)):
        raise ValueError('Cannot locate the selected game client area.')
    width, height = rect.right - rect.left, rect.bottom - rect.top
    if width < 128 or height < 128:
        raise ValueError('Game window is too small to read.')
    left, top, right, bottom = crop
    bbox = (origin.x + round(left * width), origin.y + round(top * height),
            origin.x + round(right * width), origin.y + round(bottom * height))
    if bbox[2] - bbox[0] < 128 or bbox[3] - bbox[1] < 128:
        raise ValueError('Board crop is too small. Select at least 128×128 pixels.')
    result = ImageGrab.grab(bbox=bbox, all_screens=True)
    if require_foreground and user32.GetForegroundWindow() != window.hwnd:
        raise ValueError('Game lost focus during capture. Image discarded.')
    return result
