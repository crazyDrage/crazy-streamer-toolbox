import unittest

from streamer_toolbox.connections.keyboard.windows_mouse_buttons import WindowsMouseButtons


class TestWindowsMouseButtons(unittest.TestCase):
    """Looks at the buttons by hand (no thread): a press is a button that went down since the last look."""

    def setUp(self) -> None:
        self.down: set[int] = set()
        self.keys: list[str] = []
        self.mouse = WindowsMouseButtons(down=lambda vk: vk in self.down)

    def test_a_press_is_reported_once_with_the_held_modifiers(self) -> None:
        self.mouse.start(self.keys.append)
        self.mouse.stop()  # the thread is not needed: look() by hand
        self.down = {0x05}
        self.mouse.look()
        self.mouse.look()  # still held: no second press
        self.down = set()
        self.mouse.look()
        self.down = {0x04, 0x11, 0x10}
        self.mouse.look()
        self.assertEqual(self.keys, ["mouse_back", "ctrl+shift+mouse_middle"])

    def test_held_at_the_start_counts_for_nothing(self) -> None:
        self.down = {0x06}
        self.mouse.start(self.keys.append)
        self.mouse.stop()
        self.mouse.look()
        self.assertEqual(self.keys, [])

    def test_left_and_right_click_count_too(self) -> None:
        self.mouse.start(self.keys.append)
        self.mouse.stop()
        self.down = {0x01}
        self.mouse.look()
        self.down = {0x01, 0x02}
        self.mouse.look()
        self.assertEqual(self.keys, ["mouse_left", "mouse_right"])


if __name__ == "__main__":
    unittest.main()
