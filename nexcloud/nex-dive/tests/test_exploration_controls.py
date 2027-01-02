import unittest

from screen_control import press_navigation_key_for_duration, move_mouse_relative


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

    def test_relative_view_movement_is_bounded(self):
        with self.assertRaises(ValueError):
            move_mouse_relative(181, 0, enabled=True, target_hwnd=1)

    def test_relative_view_movement_requires_nonzero_delta(self):
        with self.assertRaises(ValueError):
            move_mouse_relative(0, 0, enabled=True, target_hwnd=1)


if __name__ == "__main__":
    unittest.main()
