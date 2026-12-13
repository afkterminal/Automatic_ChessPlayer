"""Platform interface for native screen capture (Windows desktop only)."""
import os

from .windows import UnsupportedPlatformError

if os.name == 'nt':
    from ._capture_windows import capture_game
else:
    def capture_game(*args, **kwargs):
        raise UnsupportedPlatformError('Native screen capture requires Windows.')
