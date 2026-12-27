import unittest
from screen_control import map_preview_to_screen, click_primary_screen, validate_key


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

    def test_allowed_keyboard_keys_are_normalized(self):
        self.assertEqual(validate_key("enter"), "ENTER")
        self.assertEqual(validate_key("Left"), "LEFT")

    def test_user_defined_keyboard_keys_are_normalized(self):
        self.assertEqual(validate_key("a"), "A")
        self.assertEqual(validate_key("Ctrl+Shift+S"), "CTRL+SHIFT+S")
        self.assertEqual(validate_key("F5"), "F5")
        self.assertEqual(validate_key("스페이스바"), "SPACE")
        self.assertEqual(validate_key("컨트롤 쉬프트 에스"), "CTRL+SHIFT+S")
        self.assertEqual(validate_key("컨트롤"), "CTRL")

    def test_system_critical_chords_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "SYSTEM_CRITICAL"):
            validate_key("CTRL+ALT+DELETE")
        with self.assertRaisesRegex(ValueError, "SYSTEM_CRITICAL"):
            validate_key("ALT+CTRL+DEL")
        with self.assertRaisesRegex(ValueError, "SYSTEM_CRITICAL"):
            validate_key("WIN+L")
        with self.assertRaisesRegex(ValueError, "SYSTEM_CRITICAL"):
            validate_key("CTRL+WIN+L")

    def test_spoken_f_key_and_extended_named_keys_are_normalized(self):
        self.assertEqual(validate_key("에프 5"), "F5")
        self.assertEqual(validate_key("NumPad 7"), "NUMPAD7")
        self.assertEqual(validate_key("한영"), "HANGUL")
        self.assertEqual(validate_key("볼륨업"), "VOLUME_UP")

    def test_invalid_multi_key_chord_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_key("A+B")
        with self.assertRaises(ValueError):
            validate_key("CTRL+SHIFT")

    def test_click_requires_explicit_enable(self):
        with self.assertRaises(PermissionError):
            click_primary_screen(1, 1, enabled=False)


if __name__ == "__main__":
    unittest.main()
