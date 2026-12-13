import importlib
import os
import unittest


class PlatformImports(unittest.TestCase):
    def test_portable_modules_import(self):
        for name in ('core', 'analysis', 'board_input', 'board_reader'):
            self.assertIsNotNone(importlib.import_module('sparring.' + name))

    @unittest.skipIf(os.name == 'nt', 'Non-Windows error contract')
    def test_native_operations_report_unsupported_platform(self):
        from sparring import windows, capture
        for operation in (windows.list_windows, windows.Hotkeys, lambda: capture.capture_game(None)):
            with self.assertRaises(windows.UnsupportedPlatformError):
                operation()
