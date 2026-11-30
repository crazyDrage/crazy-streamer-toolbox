import unittest

from streamer_toolbox.gui.components.app_shell import AppShell
from streamer_toolbox.gui.components.header_notice import HeaderNotice
from streamer_toolbox.gui.services.open_pages import OpenPages
from streamer_toolbox.gui.services.ui_registry import UiRegistry


class TestAppShellAreas(unittest.TestCase):
    """Which area a page is shown in, and what is below an area. The drawing itself needs a browser."""

    def setUp(self) -> None:
        self.shell = AppShell(UiRegistry(), OpenPages())
        self.shell.sub_items["/overlays"] = [("Alerts", "/overlays?show=alerts", "campaign"),
                                             ("Widgets", "/overlays?show=widgets", "widgets")]
        self.shell.sub_items["/tools"] = lambda: [("Points", "/tools?show=points", "toll")]

    def test_an_area_lists_its_sub_items_given_or_made_when_asked(self) -> None:
        self.assertEqual([title for title, _, _ in self.shell._below("/overlays")], ["Alerts", "Widgets"])
        self.assertEqual([title for title, _, _ in self.shell._below("/tools")], ["Points"])
        self.assertEqual(self.shell._below("/variables"), [])

    def test_a_plugins_page_is_shown_in_the_plugins_area_and_is_no_tab(self) -> None:
        registry = UiRegistry()
        shell = AppShell(registry, OpenPages())
        registry.pages.append(("Hello", "/plugins/hello", "waving_hand"))
        self.assertEqual(shell.area("/plugins/hello"), "/plugins")
        self.assertEqual(shell.area("/plugins/hello/more"), "/plugins")
        self.assertEqual(shell.area("/flows"), "/flows")
        self.assertEqual(shell.area("/flows/edit"), "/flows")  # an open flow keeps the Flows side list
        self.assertEqual(shell.area("/"), "/")
        self.assertEqual(shell._below("/plugins"), [("Hello", "/plugins/hello", "waving_hand")])

    def test_an_open_page_sees_a_notice_come_go_or_its_banner_closed(self) -> None:
        before = self.shell._seen()
        self.shell.notices["update"] = HeaderNotice("Update 0.6.0", "", banner="Version 0.6.0 is out.")
        added = self.shell._seen()
        self.assertNotEqual(before, added)  # the check at the start found it after the window opened
        self.shell._not_now.add(("update", "Update 0.6.0"))
        self.assertNotEqual(added, self.shell._seen())  # "Not now" on one page closes it on the others
        self.shell.notices.pop("update")
        self.shell._not_now.clear()
        self.assertEqual(before, self.shell._seen())


if __name__ == "__main__":
    unittest.main()
