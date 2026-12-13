import unittest
import os
from unittest.mock import Mock, patch

from PIL import Image

from sparring.capture import capture_game
from sparring.windows import Window


@unittest.skipUnless(os.name == 'nt', 'Win32 capture visibility')
class CaptureVisibilityTests(unittest.TestCase):
    def window_api(self):
        api = Mock()
        api.IsWindow.return_value = True
        api.IsIconic.return_value = False
        api.WindowFromPoint.return_value = 111
        api.GetAncestor.return_value = 123

        def client(_, rect):
            rect._obj.right, rect._obj.bottom = 512, 512
            return True

        def origin(_, point):
            point._obj.x, point._obj.y = 100, 200
            return True
        api.GetClientRect.side_effect = client
        api.ClientToScreen.side_effect = origin
        return api

    def test_visible_background_board_can_be_read_without_activating_window(self):
        api = self.window_api()
        with (patch('sparring._capture_windows.user32', api), patch('sparring._capture_windows.process_id', return_value=456),
              patch('sparring._capture_windows.ImageGrab.grab', return_value=Image.new('RGB', (512, 512))) as grab):
            capture_game(Window(123, 456, 'Fixture'), require_foreground=False, require_visible=True)
            self.assertEqual(grab.call_args.kwargs['bbox'], (100, 200, 612, 712))
            self.assertEqual(api.WindowFromPoint.call_count, 18)
            api.SetForegroundWindow.assert_not_called()

    def test_occlusion_stops_capture_before_pixels_are_read(self):
        api = self.window_api()
        api.GetAncestor.return_value = 999
        with (patch('sparring._capture_windows.user32', api), patch('sparring._capture_windows.process_id', return_value=456),
              patch('sparring._capture_windows.ImageGrab.grab') as grab):
            with self.assertRaisesRegex(ValueError, 'covered'):
                capture_game(Window(123, 456, 'Fixture'), require_foreground=False, require_visible=True)
            grab.assert_not_called()
