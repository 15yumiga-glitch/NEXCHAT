import unittest
from screen_control import map_preview_to_screen, click_primary_screen


class ScreenControlTests(unittest.TestCase):
    def test_maps_preview_center_to_screen_center(self):
        self.assertEqual(
            map_preview_to_screen(50, 25, 100, 50, 1920, 1080),
            (960, 540),
        )

    def test_maps_last_preview_pixel_inside_screen_bounds(self):
        self.assertEqual(
            map_preview_to_screen(99, 49, 100, 50, 1920, 1080),
            (1900, 1058),
        )

    def test_rejects_out_of_preview_coordinates(self):
        with self.assertRaises(ValueError):
            map_preview_to_screen(100, 20, 100, 50, 1920, 1080)

    def test_rejects_zero_dimensions(self):
        with self.assertRaises(ValueError):
            map_preview_to_screen(0, 0, 0, 50, 1920, 1080)

    def test_click_requires_explicit_enable(self):
        with self.assertRaises(PermissionError):
            click_primary_screen(1, 1, enabled=False)


if __name__ == "__main__":
    unittest.main()
