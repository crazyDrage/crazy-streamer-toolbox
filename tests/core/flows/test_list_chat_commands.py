import unittest
from types import SimpleNamespace

from streamer_toolbox.core.flows.boxes.list_chat_commands import ListChatCommands
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_trigger import FlowTrigger


def chat(command: str, kind: str = "chat", **more: str) -> FlowTrigger:
    return FlowTrigger(kind, {"command": command, **more}, "t1")


class TestListChatCommands(unittest.IsolatedAsyncioTestCase):
    """His 12-23: "a flow box listing all commands ... at least the flow folder and flow name listed"."""

    def setUp(self) -> None:
        self.flows = [
            Flow("lurk", "chat - lurk", triggers=(chat("!lurk"), FlowTrigger("twitch.redeem", {"reward": "x"})),
                 folder="chat", description="a lurk message"),
            Flow("dog", "sound board - dog", triggers=(chat("!dog"),), folder="9. sound board"),
            Flow("rip", "sound board - RIP", triggers=(chat("!rip"),), folder="9. sound board",
                 triggers_enabled=False),
            Flow("so", "shoutout", triggers=(chat("!so", roles="mod, broadcaster"),), folder="chat"),
            Flow("yt", "youtube only", triggers=(chat("!yt", "youtube.chat"),)),
            Flow("words", "lizard", triggers=(FlowTrigger("chat", {"words": "lizard"}),), folder="chat"),
            Flow("off_folder", "in an off folder", triggers=(chat("!gone"),), folder="old"),
        ]
        library = SimpleNamespace(all=lambda: self.flows, folders=lambda: ["9. sound board", "chat", "old"],
                                  folder_settings=SimpleNamespace(off=lambda folder: folder == "old"))
        self.box = ListChatCommands(lambda: library)

    async def test_every_command_with_its_flow_and_folder(self) -> None:
        got = await self.box.run()
        self.assertEqual(["!yt", "!dog", "!lurk", "!so"], got["names"])  # by folder, then command
        self.assertEqual("!yt, !dog, !lurk, !so", got["text"])
        self.assertEqual(4, got["count"])
        lurk = next(c for c in got["commands"] if c["command"] == "!lurk")
        self.assertEqual({"command": "!lurk", "flow": "chat - lurk", "flow_name": "lurk", "folder": "chat",
                          "description": "a lurk message", "platform": "any", "who": "everyone", "on": True,
                          "also": []}, lurk)
        self.assertEqual("youtube", got["commands"][0]["platform"])

    async def test_only_some_folders_for_a_commands_soundboard(self) -> None:
        got = await self.box.run(folders="9. Sound Board", separator=" | ")
        self.assertEqual(("!dog", "!dog"), (got["text"], got["names"][0]))
        got = await self.box.run(folders="9. sound board, chat", include_off=True)
        self.assertEqual(["!dog", "!rip", "!lurk", "!so"], got["names"])
        self.assertFalse(next(c for c in got["commands"] if c["command"] == "!rip")["on"])

    async def test_off_flows_and_folders_only_when_asked(self) -> None:
        names = (await self.box.run(include_off="true"))["names"]
        self.assertIn("!rip", names)
        self.assertIn("!gone", names)

    async def test_one_per_flow_keeps_the_first_and_the_rest_in_also(self) -> None:
        self.flows.append(Flow("fan", "best fan", triggers=(chat("!best-fan"), chat("!bestfan")), folder="toys"))
        got = await self.box.run(folders="toys")
        self.assertEqual(["!best-fan", "!bestfan"], got["names"])
        self.assertEqual(["!bestfan"], got["commands"][0]["also"])
        got = await self.box.run(folders="toys", one_per_flow=True)
        self.assertEqual((["!best-fan"], ["!bestfan"]), (got["names"], got["commands"][0]["also"]))

    async def test_usable_by_a_viewer_leaves_mod_commands_out(self) -> None:
        got = await self.box.run(usable_by="viewer")
        self.assertNotIn("!so", got["names"])
        self.assertIn("!so", (await self.box.run(usable_by="mod"))["names"])
        self.assertEqual("mod, broadcaster",
                         next(c for c in (await self.box.run())["commands"] if c["command"] == "!so")["who"])


if __name__ == "__main__":
    unittest.main()
