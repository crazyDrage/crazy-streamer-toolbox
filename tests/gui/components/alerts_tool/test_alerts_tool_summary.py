import unittest
from dataclasses import replace

from streamer_toolbox.core.alerts.alert_item import AlertItem
from streamer_toolbox.core.alerts.alert_rule import AlertRule
from streamer_toolbox.core.alerts.alert_variation import AlertVariation
from streamer_toolbox.gui.components.alerts_tool.alerts_tool import summary


class TestAlertsToolSummary(unittest.TestCase):
    def test_an_alert_in_one_line(self) -> None:
        rule = AlertRule.starter("resub")
        self.assertEqual(summary(rule), "from its input · from its input · 5 s")  # empty picture and sound items
        self.assertEqual(summary(replace(rule, items=())), "no picture · no sound · 5 s")
        card = replace(rule, seconds=8.0, variations=(AlertVariation(12),),
                       items=(AlertItem("picture", file="C:\\alerts\\sub_own_with_name.png"),
                              AlertItem("sound", file="C:\\alerts\\ding.ogg"),
                              AlertItem("text", text="{user}", free=True),
                              AlertItem("text", text="{amount}", free=True)))
        self.assertEqual(summary(card), "sub_own_with_name.png · ding.ogg · 8 s · 2 in free position · "
                                        "1 bigger alert")


if __name__ == "__main__":
    unittest.main()
