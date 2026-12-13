"""Platform interface for window listing, hotkeys and keyboard injection."""
import os


class UnsupportedPlatformError(RuntimeError):
    pass


if os.name == 'nt':
    from ._windows import Window, Hotkeys, list_windows, focus, press, process_id
else:
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Window:
        hwnd: int
        pid: int
        title: str

    def unsupported(*args, **kwargs):
        raise UnsupportedPlatformError('Desktop keyboard/window control requires Windows.')

    list_windows = focus = press = process_id = unsupported
    Hotkeys = unsupported
