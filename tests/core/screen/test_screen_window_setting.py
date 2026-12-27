import unittest

from streamer_toolbox.core.screen.screen_window_setting import ScreenWindowSetting


class ScreenWindowSettingTest(unittest.TestCase):
    def test_round_trip(self):
        setting = ScreenWindowSetting("chat", r"\\.\DISPLAY2", False, 60, False, True, True, "F13", "F14")
        self.assertEqual(ScreenWindowSetting.from_dict(setting.to_dict()), setting)

    def test_odd_values_fall_back(self):
        setting = ScreenWindowSetting.from_dict({"widget": 5, "fit": "yes", "visible": True, "click_through": 1})
        self.assertEqual(setting, ScreenWindowSetting())
        self.assertEqual(ScreenWindowSetting.from_dict([1]), ScreenWindowSetting())

    def test_visible_is_kept_between_10_and_100(self):
        self.assertEqual(ScreenWindowSetting.from_dict({"visible": 3}).visible, 10)
        self.assertEqual(ScreenWindowSetting().with_(visible=400).visible, 100)

    def test_keys_are_the_ones_set(self):
        self.assertEqual(ScreenWindowSetting(key_click="F14").keys(), {"F14"})


if __name__ == "__main__":
    unittest.main()
