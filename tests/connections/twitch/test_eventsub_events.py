import unittest

from streamer_toolbox.connections.twitch.eventsub_events import role, subscriptions, to_event


class TestEventSubEvents(unittest.TestCase):
    def test_every_subscription_has_a_mapping(self) -> None:
        for kind, _, _ in subscriptions("42"):
            self.assertIsNotNone(to_event(kind, {"broadcaster_user_id": "42", "reward": {}, "message": {},
                                                "type": "power_up"}), kind)

    def test_chat_role_and_shared_chat(self) -> None:
        mod = to_event("channel.chat.message", {"message": {"text": "hi"}, "badges": [
            {"set_id": "subscriber"}, {"set_id": "moderator"}]})
        self.assertEqual(mod[1]["role"], "mod")
        here = {"broadcaster_user_id": "42", "broadcaster_user_name": "CrazyDrage", "broadcaster_user_login": "crazydrage"}
        shared = to_event("channel.chat.message", {
            **here, "source_broadcaster_user_id": "77", "source_broadcaster_user_name": "Guest",
            "source_broadcaster_user_login": "guest", "badges": [], "source_badges": [{"set_id": "moderator"}]})[1]
        self.assertEqual((shared["channel"], shared["channel_login"], shared["shared"], shared["role"]),
                         ("Guest", "guest", True, "mod"))  # the role it has where it was written
        own = to_event("channel.chat.message", {**here, "source_broadcaster_user_id": "42",
                                                "message": {"text": "lizard"}})[1]
        self.assertEqual((own["message"], own["channel"], own["channel_login"], own["shared"]),
                         ("lizard", "CrazyDrage", "crazydrage", False))
        alone = to_event("channel.chat.message", {**here, "message": {"text": "hi"}})[1]  # no shared chat at all
        self.assertEqual((alone["channel"], alone["shared"]), ("CrazyDrage", False))
        self.assertEqual(role([]), "viewer")
        self.assertEqual(role([{"set_id": "broadcaster"}, {"set_id": "vip"}]), "broadcaster")

    def test_badges_as_twitch_sent_them(self) -> None:
        """His 12-07: "We need to save the list ... as raw as possible for the trigger boxes"."""
        badges = [{"set_id": "moderator", "id": "1", "info": ""}, {"set_id": "vip", "id": "1", "info": ""},
                  {"set_id": "subscriber", "id": "3012", "info": "14"}]
        chat = to_event("channel.chat.message", {"message": {"text": "hi"}, "badges": badges,
                                                 "source_badges": None})[1]
        self.assertEqual((chat["badges"], chat["source_badges"], chat["role"]), (badges, [], "mod"))
        guest = [{"set_id": "broadcaster", "id": "1", "info": ""}]
        shared = to_event("channel.chat.message", {"broadcaster_user_id": "42", "source_broadcaster_user_id": "77",
                                                   "badges": [], "source_badges": guest})[1]
        self.assertEqual((shared["badges"], shared["source_badges"]), ([], guest))
        self.assertEqual(to_event("channel.chat.message", {"message": {"text": "hi"}})[1]["badges"], [])

    def test_emotes_in_a_chat_message_and_where_they_sit(self) -> None:
        chat = to_event("channel.chat.message", {"message": {"text": " hi Kappa <3 Kappa", "fragments": [
            {"type": "text", "text": " hi "},
            {"type": "emote", "text": "Kappa", "emote": {"id": "25", "emote_set_id": "0"}},
            {"type": "text", "text": " "},
            {"type": "emote", "text": "<3", "emote": {"id": "9"}},
            {"type": "text", "text": " "},
            {"type": "emote", "text": "Kappa", "emote": {"id": "25"}}]}})[1]
        self.assertEqual(chat["message"], "hi Kappa <3 Kappa")  # trimmed: the places count from its first letter
        self.assertEqual(chat["emotes"], [{"name": "Kappa", "id": "25", "start": 3, "end": 7},
                                          {"name": "<3", "id": "9", "start": 9, "end": 10},
                                          {"name": "Kappa", "id": "25", "start": 12, "end": 16}])
        self.assertEqual(to_event("channel.chat.message", {"message": {"text": "plain"}})[1]["emotes"], [])

    def test_shared_chat_start_change_end(self) -> None:
        """His 12-01: whether the chat is shared, with whom (the other channels, not this one), the host."""
        def p(user_id: str, name: str) -> dict[str, str]:
            return {"broadcaster_user_id": user_id, "broadcaster_user_name": name,
                    "broadcaster_user_login": name.lower()}
        e = {"session_id": "s1", "broadcaster_user_id": "42", "host_broadcaster_user_id": "77",
             "host_broadcaster_user_name": "Guest", "host_broadcaster_user_login": "guest",
             "participants": [p("77", "Guest"), p("42", "Me")]}
        self.assertEqual(("twitch.shared_chat_start", {
            "active": True, "channels": ["Guest"], "channel_logins": ["guest"], "host": "Guest",
            "host_login": "guest", "session_id": "s1"}), to_event("channel.shared_chat.begin", e))
        self.assertEqual(["Guest", "Third"], to_event("channel.shared_chat.update", {
            **e, "participants": [*e["participants"], p("88", "Third")]})[1]["channels"])
        self.assertEqual(("twitch.shared_chat_end", {"active": False, "channels": [], "channel_logins": [],
                                                     "host": "", "host_login": "", "session_id": "s1"}),
                         to_event("channel.shared_chat.end", {k: v for k, v in e.items() if k != "participants"}))
        self.assertIn(("channel.shared_chat.begin", "1", {"broadcaster_user_id": "42"}), subscriptions("42"))

    def test_deleted_messages(self) -> None:
        gone = {"target_user_name": "Kit", "target_user_login": "kit", "target_user_id": "7"}
        self.assertEqual(to_event("channel.chat.message_delete", {**gone, "message_id": "m1"}),
                         ("twitch.chat_deleted", {"user": "Kit", "user_login": "kit", "user_id": "7",
                                                  "message_id": "m1"}))
        self.assertEqual(to_event("channel.chat.clear_user_messages", gone)[1],
                         {"user": "Kit", "user_login": "kit", "user_id": "7", "message_id": ""})
        self.assertEqual(to_event("channel.chat.clear", {})[1]["user_id"], "")

    def test_a_follow_and_a_raid_say_who_by_id_too(self) -> None:
        self.assertEqual(to_event("channel.follow", {"user_name": "Kit", "user_login": "kit", "user_id": "7",
                                                     "followed_at": "2026-10-09T18:00:00Z"}),
                         ("twitch.follow", {"user": "Kit", "user_login": "kit", "user_id": "7",
                                            "followed_at": "2026-10-09T18:00:00Z"}))
        self.assertEqual(to_event("channel.raid", {"from_broadcaster_user_name": "Big",
                                                   "from_broadcaster_user_login": "big",
                                                   "from_broadcaster_user_id": "9", "viewers": 40}),
                         ("twitch.raid", {"user": "Big", "user_login": "big", "user_id": "9", "viewers": 40}))

    def test_subs_gifts_cheers(self) -> None:
        self.assertEqual(to_event("channel.subscribe", {"user_name": "A", "user_login": "a", "user_id": "7",
                                                        "tier": "2000"}),
                         ("twitch.sub", {"user": "A", "user_login": "a", "user_id": "7", "tier": 2, "gift": False}))
        self.assertEqual(to_event("channel.subscription.gift", {"user_name": "A", "user_id": "7", "total": 5,
                                                                "is_anonymous": True}),
                         ("twitch.gift", {"user": "", "user_login": "", "user_id": "", "amount": 5, "tier": 1,
                                          "anonymous": True}))
        self.assertEqual(to_event("channel.cheer", {"user_name": "B", "user_login": "b", "bits": 100,
                                                    "message": "Cheer100 hi"})[1]["bits"], 100)
        self.assertEqual(to_event("channel.ad_break.begin", {"duration_seconds": 90, "is_automatic": True}),
                         ("twitch.ad_break", {"seconds": 90, "automatic": True}))

    def test_a_power_up_is_its_own_event_and_a_cheer_is_left_to_the_cheer_event(self) -> None:
        used = {"user_id": "7", "user_login": "ann", "user_name": "Ann", "bits": 30, "type": "power_up",
                "power_up": {"type": "gigantify_an_emote", "emote": {"id": "e1", "name": "annHype"},
                             "message_effect_id": None},
                "message": {"text": "annHype", "fragments": []}}
        self.assertEqual(to_event("channel.bits.use", used),
                         ("twitch.power_up", {"user": "Ann", "user_login": "ann", "user_id": "7", "bits": 30,
                                              "kind": "gigantify_an_emote", "message": "annHype",
                                              "emote": "annHype"}))
        celebration = to_event("channel.bits.use", {**used, "power_up": {"type": "celebration", "emote": None},
                                                    "message": None})[1]
        self.assertEqual(("celebration", "", ""), (celebration["kind"], celebration["message"], celebration["emote"]))
        self.assertIsNone(to_event("channel.bits.use", {**used, "type": "cheer", "power_up": None}))

    def test_a_suspicious_chatters_message_tells_why_and_how_sure(self) -> None:
        flagged = {"user_id": "9", "user_login": "bob", "user_name": "Bob", "low_trust_status": "active_monitoring",
                   "shared_ban_channel_ids": None, "types": ["manually_added", "ban_evader"],
                   "ban_evasion_evaluation": "likely",
                   "message": {"message_id": "m1", "text": "hi again", "fragments": []}}
        self.assertEqual(to_event("channel.suspicious_user.message", flagged),
                         ("twitch.suspicious_user", {"user": "Bob", "user_login": "bob", "user_id": "9",
                                                     "message": "hi again", "message_id": "m1",
                                                     "reason": "ban_evader",
                                                     "reasons": ["manually_added", "ban_evader"],
                                                     "ban_evader": "likely", "status": "monitored"}))
        bare = to_event("channel.suspicious_user.message", {"user_id": "9", "types": None,
                                                            "low_trust_status": "none"})[1]
        self.assertEqual(("", [], "unknown", "none"),
                         (bare["reason"], bare["reasons"], bare["ban_evader"], bare["status"]))

    def test_both_are_subscribed_the_second_as_a_moderator(self) -> None:
        wanted = {kind: condition for kind, _, condition in subscriptions("42")}
        self.assertEqual({"broadcaster_user_id": "42"}, wanted["channel.bits.use"])
        self.assertEqual({"broadcaster_user_id": "42", "moderator_user_id": "42"},
                         wanted["channel.suspicious_user.message"])


if __name__ == "__main__":
    unittest.main()
