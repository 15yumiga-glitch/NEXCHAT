import unittest

from screen_control import press_navigation_key_for_duration


class NavigationControlTests(unittest.TestCase):
    def test_rejects_non_navigation_key(self):
        with self.assertRaises(ValueError):
            press_navigation_key_for_duration("F", 250, enabled=True, target_hwnd=1)

    def test_rejects_out_of_range_duration(self):
        with self.assertRaises(ValueError):
            press_navigation_key_for_duration("W", 5000, enabled=True, target_hwnd=1)

    def test_requires_explicit_screen_control_permission(self):
        with self.assertRaises(PermissionError):
            press_navigation_key_for_duration("W", 250, enabled=False, target_hwnd=1)

    def test_requires_selected_window(self):
        with self.assertRaises(ValueError):
            press_navigation_key_for_duration("W", 250, enabled=True, target_hwnd=None)


if __name__ == "__main__":
    unittest.main()
