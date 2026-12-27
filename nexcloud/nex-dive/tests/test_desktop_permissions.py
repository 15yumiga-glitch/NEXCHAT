import unittest
from unittest.mock import patch

from desktop import DiveWindow


class DummyRoot:
    pass


class ScreenPermissionTests(unittest.TestCase):
    def make_window(self, enabled=False):
        window = DiveWindow.__new__(DiveWindow)
        window.root = DummyRoot()
        window.screen_control_enabled = enabled
        return window

    def test_grants_control_only_after_explicit_yes(self):
        window = self.make_window()
        def enable():
            window.screen_control_enabled = True

        with patch("desktop.messagebox.askyesno", return_value=True) as ask, \
             patch.object(window, "toggle_screen_control", side_effect=enable) as toggle:
            self.assertTrue(window.ensure_screen_control_permission())

        ask.assert_called_once()
        toggle.assert_called_once()
        self.assertTrue(window.screen_control_enabled)

    def test_refusing_permission_does_not_enable_control(self):
        window = self.make_window()
        with patch("desktop.messagebox.askyesno", return_value=False) as ask, \
             patch.object(window, "toggle_screen_control") as toggle:
            self.assertFalse(window.ensure_screen_control_permission())

        ask.assert_called_once()
        toggle.assert_not_called()
        self.assertFalse(window.screen_control_enabled)

    def test_existing_permission_does_not_prompt_again(self):
        window = self.make_window(enabled=True)
        with patch("desktop.messagebox.askyesno") as ask, \
             patch.object(window, "toggle_screen_control") as toggle:
            self.assertTrue(window.ensure_screen_control_permission())

        ask.assert_not_called()
        toggle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
