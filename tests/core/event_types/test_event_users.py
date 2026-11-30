import asyncio
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import httpx

from streamer_toolbox.connections.twitch.boxes.bttv_emote_list import BttvEmoteList
from streamer_toolbox.connections.twitch.boxes.bttv_emotes import BttvEmotes
from streamer_toolbox.connections.twitch.boxes.twitch_emotes import EMOTE_PICTURE, TwitchEmotes
from streamer_toolbox.connections.twitch.boxes.twitch_profile_picture import TwitchProfilePicture
from streamer_toolbox.connections.twitch.twitch_picture_lookup import TwitchPictureLookup
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.alerts.alert_queue import AlertQueue
from streamer_toolbox.core.alerts.alert_store import AlertStore
from streamer_toolbox.core.cache.remembered_actions import RememberedActions
from streamer_toolbox.core.cache.remembered_values import RememberedValues
from streamer_toolbox.core.data.list_actions import ListActions
from streamer_toolbox.core.data.object_actions import ObjectActions
from streamer_toolbox.core.data.text_actions import TextActions
from streamer_toolbox.core.event_types.event_actions import EventActions
from streamer_toolbox.core.event_types.event_flows import FOLDER, EventFlows
from streamer_toolbox.core.event_types.event_sender import EventSender
from streamer_toolbox.core.event_types.event_type_store import EventTypeStore
from streamer_toolbox.core.event_types.event_users import EventUsers
from streamer_toolbox.core.events.common_events import SAME, common
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_trigger_router import FlowTriggerRouter
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.media.media_actions import MediaActions
from streamer_toolbox.core.media.media_buffer import MediaBuffer
from streamer_toolbox.core.variables.variable_store import VariableStore
from streamer_toolbox.core.widgets.emote_lookup import EmoteLookup
from streamer_toolbox.core.widgets.widget import Widget
from streamer_toolbox.core.widgets.widget_hub import WidgetHub
from streamer_toolbox.core.widgets.widget_store import WidgetStore
from tests.fakes.fake_helix import FakeHelix
from tests.fakes.fake_media_web import FakeMediaWeb

KIT = "https://static-cdn.jtvnw.net/jtv_user_pictures/kit-profile_image-300x300.png"
CHAT_JS = """window.addEventListener('onEventReceived', obj => {
  if (obj.detail.listener === 'message') show(obj.detail.event);
  else if (obj.detail.listener === "subscriber-latest") sub(obj.detail.event);
});"""


def _next_event(page) -> dict | None:
    """The next event a widget page got, past the session data that follows a ...-latest one."""
    while not page.empty():
        told = page.get_nowait()
        if told["type"] == "event":
            return told
    return None


class TestEventUsers(unittest.IsolatedAsyncioTestCase):
    """His round 78: widgets and alerts pick event types; one flow per type sends it to all of them."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.actions = ActionRegistry()
        self.events = EventTypeStore(folder / "event_types.json")
        self.widgets = WidgetStore(folder / "widgets")
        self.alerts = AlertStore(folder / "alerts.json")
        self.hub = WidgetHub()
        self.queue = AlertQueue(gap=0, sleep=self._sleep)
        self.overlay = self.queue.listen()
        variables = VariableStore(folder / "variables")
        runner = FlowRunner(self.actions, variables)
        LogicActions(variables).add_to(self.actions)  # the main flows' list check: Set variable, List has
        ListActions(variables).add_to(self.actions)
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"), runner, self.actions)
        self.flows.load()
        self.event_flows = EventFlows(self.flows, self.events, variables)
        self.users = EventUsers(self.events, self.widgets, self.alerts, self.event_flows)
        self.boxes = EventActions(self.events, EventSender(self.events, self.widgets, self.hub, self.alerts,
                                                           self.queue), self.users.choices)
        self.boxes.add_to(self.actions)
        self.events.on_change = lambda: (self.boxes.sync(), self.users.follow_events())
        self.router = FlowTriggerRouter(self.flows, runner)

    def tearDown(self) -> None:
        self._dir.cleanup()

    @staticmethod
    async def _sleep(seconds: float) -> None:
        await asyncio.sleep(0)

    async def _event(self, kind: str, data: dict) -> None:
        await self.router.handle(kind, data)
        if kind in SAME:
            await self.router.handle(SAME[kind], common(kind, data))
        for _ in range(30):
            await asyncio.sleep(0)

    async def test_a_new_toolbox_gets_a_flow_per_event_its_alerts_use_once(self) -> None:
        made = self.users.start()
        self.assertEqual(len(made), 7)  # follow, sub, resub, gift, cheer, raid, tip
        self.assertTrue(all(self.flows.get(name).folder == FOLDER for name in made))
        self.assertTrue(self.flows.folder_settings.hidden(FOLDER))
        self.assertFalse(self.events.get("follow").hidden)
        self.assertTrue(self.events.get("chat").hidden)  # nothing uses it
        self.flows.delete(made[0])
        self.assertEqual(self.users.start(), [])  # one he deleted isn't made again

    async def test_a_follow_reaches_the_widget_and_the_alert_through_the_events_flow(self) -> None:
        self.users.start()
        self.alerts.save(replace(self.alerts.get("follow"), on=True))
        self.widgets.save(Widget("box", js="if (listener === 'follower-latest') {}"))
        self.assertEqual(self.users.give_events("box"), [])  # follow has its flow already
        self.assertEqual(self.users.events_of("box"), ("follow",))
        page = self.hub.listen("box")
        await self._event("twitch.follow", {"user": "Kit", "platform": "twitch"})
        self.assertEqual(page.get_nowait()["event"]["name"], "Kit")
        self.assertEqual(self.overlay.get_nowait()["alert"]["text"], "Kit just followed!")

    async def test_gifted_subs_play_only_the_gifters_alert(self) -> None:
        """His answer 1: "gifted subs should not get the sub alert, but the gifter needs an alert. X gifted Y subs"."""
        self.users.start()
        for id_ in ("sub", "gift"):
            self.alerts.save(replace(self.alerts.get(id_), on=True))
        await self._event("twitch.gift", {"user": "Kit", "amount": 5, "tier": 1, "platform": "twitch"})
        for _ in range(5):
            await self._event("twitch.sub", {"user": "Someone", "tier": 1, "gift": True, "platform": "twitch"})
        self.assertEqual(self.overlay.get_nowait()["alert"]["text"], "Kit gifted 5 subs!")
        self.assertTrue(self.overlay.empty())
        await self._event("twitch.sub", {"user": "Ann", "tier": 1, "gift": False, "platform": "twitch"})
        self.assertEqual(self.overlay.get_nowait()["alert"]["text"], "Ann just subscribed!")

    async def test_a_widget_gets_the_events_its_code_listens_for(self) -> None:
        self.widgets.save(Widget("chat_box", js=CHAT_JS))
        made = self.users.give_events("chat_box")
        self.assertEqual(self.users.events_of("chat_box"), ("chat", "sub", "resub", "gift"))
        self.assertEqual(len(made), 4)
        self.assertFalse(self.events.get("chat").hidden)
        self.assertEqual(self.users.give_events("chat_box"), [])  # once
        self.assertEqual(self.users.users("chat"), ["Widget chat_box"])

    async def test_a_twitch_chat_message_reaches_the_widget_with_the_profile_picture(self) -> None:
        """His 11-14: the chat's own flow asks for the picture, keeps it on this PC, then sends; YouTube's
        chatter gets none. His round 90: the address is remembered (a second message doesn't ask Twitch), and a
        chat from another platform still goes through (the main flow: Twitch is in its list, so it is sent once)."""
        helix = FakeHelix({("GET", "users"): {"data": [{"id": "11", "login": "kit", "profile_image_url": KIT}]}})
        self.actions.add_box(TwitchProfilePicture(TwitchPictureLookup(helix, wait=0)), "twitch")
        web = FakeMediaWeb()
        web.picture(KIT.replace("300x300", "70x70"))
        web.picture(EMOTE_PICTURE.format(id="25", theme="dark"))
        buffer = MediaBuffer(Path(self._dir.name) / "media", web.transport, resolve=web.resolve)
        MediaActions(buffer).add_to(self.actions)
        self.actions.add_box(TwitchEmotes(), "twitch")
        no_bttv = EmoteLookup(httpx.MockTransport(lambda request: httpx.Response(404)))  # never the real one
        self.actions.add_box(BttvEmoteList(no_bttv, lambda: "11"), "twitch")
        self.actions.add_box(BttvEmotes(), "twitch")
        ObjectActions().add_to(self.actions)
        RememberedActions(RememberedValues(Path(self._dir.name) / "remembered.json")).add_to(self.actions)
        TextActions().add_to(self.actions)
        self.widgets.save(Widget("chat_box", js=CHAT_JS))
        self.users.give_events("chat_box")
        page = self.hub.listen("chat_box")
        kappa = {"name": "Kappa", "id": "25", "start": 3, "end": 7}
        await self._event("twitch.chat", {"user": "Kit", "user_login": "kit", "message": "hi Kappa", "user_id": "11",
                                          "platform": "twitch", "emotes": [kappa]})
        told = _next_event(page)["event"]
        picture = told["picture"]
        # kept on this PC, at the keep box of "Twitch pfp and chat emotes" (his 11-16), named after the chatter
        self.assertRegex(picture,
                         r"^/toolbox/media/flows/box/twitch_pfp_and_chat_emotes/n4/[0-9a-f]{16}_kit\.png$")
        # the emotes as an emoji dictionary, their pictures kept on this PC too (his "we save bandwidth")
        self.assertEqual(["Kappa"], list(told["emoji_dict"]))
        self.assertRegex(told["emoji_dict"]["Kappa"], r"^/toolbox/media/flows/box/twitch_pfp_and_chat_emotes/n10/")
        await self._event("twitch.chat", {"user": "Kit", "user_login": "kit", "message": "again", "user_id": "11",
                                          "platform": "twitch"})
        self.assertEqual(picture, _next_event(page)["event"]["picture"])  # remembered: Twitch isn't asked again
        await self._event("youtube.chat", {"user": "Ann", "message": "hey", "user_id": "UCx", "platform": "youtube"})
        told = _next_event(page)["event"]
        self.assertEqual(("hey", ""), (told["text"], told["picture"]))
        self.assertEqual((1, 2), (len(helix.calls), len(web.asked)))  # the picture and Kappa, once each

    async def test_imported_widgets_get_the_newer_streamelements_events_with_their_flows(self) -> None:
        """His "add the missing events" (2026-11-05): a gift bomb, YouTube's Super Chat and StreamElements'
        charity, each with its flow, in StreamElements' words."""
        self.widgets.save(Widget("se", js="""const on = {'communityGiftPurchase-latest': gift,
            'superchat-latest': chat, 'charityCampaignDonation-latest': charity};"""))
        self.assertEqual(len(self.users.give_events("se")), 3)
        self.assertEqual(self.users.events_of("se"), ("community_gift", "superchat", "charity"))
        page = self.hub.listen("se")

        await self._event("twitch.gift", {"user": "Kit", "amount": 5, "tier": 1, "platform": "twitch"})
        got = _next_event(page)
        self.assertEqual(got["listener"], "communityGiftPurchase-latest")
        self.assertEqual((got["event"]["sender"], got["event"]["amount"], got["event"]["isCommunityGift"]),
                         ("Kit", 5, True))

        await self._event("youtube.superchat", {"user": "Ann", "amount": 10, "currency": "EUR", "message": "hi",
                                                "platform": "youtube"})
        got = _next_event(page)
        self.assertEqual((got["listener"], got["event"]["name"], got["event"]["userCurrency"]),
                         ("superchat-latest", "Ann", "EUR"))

        await self._event("streamelements.activity", {"type": "merch", "user": "Bo", "amount": 1})
        self.assertIsNone(_next_event(page))  # merch isn't charity
        await self._event("streamelements.activity", {"type": "charityCampaignDonation", "user": "Bo", "amount": 7,
                                                      "platform": "twitch"})
        got = _next_event(page)
        self.assertEqual((got["listener"], got["event"]["name"], got["event"]["amount"]),
                         ("charityCampaignDonation-latest", "Bo", 7))

    async def test_a_chatters_deleted_messages_are_heard_as_delete_messages(self) -> None:
        self.widgets.save(Widget("chat_box", js="if (listener === 'delete-messages') wipe(event.userId);"))
        self.users.give_events("chat_box")
        self.assertEqual(self.users.events_of("chat_box"), ("chat_deleted",))
        page = self.hub.listen("chat_box")
        await self._event("twitch.chat_deleted", {"user_id": "42"})
        got = _next_event(page)
        self.assertEqual((got["listener"], got["event"]["userId"]), ("delete-messages", "42"))
        await self._event("twitch.chat_deleted", {"message_id": "m1", "user_id": "42"})
        got = _next_event(page)
        self.assertEqual((got["listener"], got["event"]["msgId"]), ("delete-message", "m1"))

    async def test_an_alert_on_an_event_has_its_values_and_follows_a_renamed_one(self) -> None:
        kind = self.events.add("lizard")
        self.events.save("lizard", replace(kind, values=(self.events.get("follow").values[0],)))
        rule, made = self.users.new_alert("Lizard", "lizard")
        self.assertEqual(([i.name for i in rule.inputs], rule.text, len(made)), (["user"], "{user}", 1))
        self.users.rename_value("lizard", "user", "who")
        rule = self.alerts.get(rule.id)
        self.assertEqual(([i.name for i in rule.inputs], rule.text), (["who"], "{who}"))
        box = self.flows.get(made[0]).nodes[0]
        self.assertIn("who", self.actions.get(box.action).handler.__signature__.parameters)
        self.users.rename_event("lizard", "lizards")
        self.assertEqual(self.alerts.get(rule.id).event, "lizards")
        self.assertEqual(self.flows.get(made[0]).nodes[0].action, "event.send.lizards")
        self.assertIsNotNone(self.actions.get("event.send.lizards"))
        with self.assertRaises(ValueError):
            self.users.rename_event("lizards", "follow")

    async def test_only_to_offers_who_uses_it(self) -> None:
        self.users.start()
        self.widgets.save(Widget("box", events=("raid",)))
        self.assertEqual(self.users.choices("raid"), {"widget box": "Widget box", "alert raid": "Alert Raid"})
        self.assertEqual(self.users.unreached("raid"), [])


if __name__ == "__main__":
    unittest.main()
