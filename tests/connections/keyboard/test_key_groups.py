import unittest

from streamer_toolbox.connections.keyboard.key_groups import KEY_GROUPS, group_of


class TestKeyGroups(unittest.TestCase):
    def test_his_groups_are_there_and_every_key_is_found(self) -> None:
        for title in ("Letters", "Numbers", "F keys", "Numpad", "Media", "Mouse"):
            self.assertIn(title, KEY_GROUPS)
        self.assertEqual([group_of(k) for k in ("k", "5", "f23", "num_5", "media_next", "mouse_back", "space",
                                                "vk173")],
                         ["Letters", "Numbers", "F keys", "Numpad", "Media", "Mouse", "Other keys", ""])

    def test_no_key_is_twice_in_one_group(self) -> None:
        for title, keys in KEY_GROUPS.items():
            names = [name for name, _ in keys]
            self.assertEqual(len(names), len(set(names)), title)


if __name__ == "__main__":
    unittest.main()
