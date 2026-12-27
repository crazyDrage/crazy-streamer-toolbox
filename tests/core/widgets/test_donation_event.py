import unittest

from streamer_toolbox.core.widgets.widget_events import donation_event, input_event, input_listener, se_event


class DonationEventTest(unittest.TestCase):
    """His 12-27: one name (donation) for every platform; StreamElements widgets hear it in the word of where it
    came from."""

    def test_bits_are_a_cheer(self):
        self.assertEqual(("cheer-latest", {"type": "cheer", "name": "Kit", "amount": 100, "message": "hi"}),
                         donation_event({"user": "Kit", "amount": 100, "currency": "bits", "message": "hi",
                                         "platform": "twitch"}))

    def test_a_super_chat_is_a_superchat_and_the_rest_a_tip(self):
        listener, event = donation_event({"user": "Kit", "amount": 2, "currency": "EUR", "platform": "youtube"})
        self.assertEqual(("superchat-latest", "EUR", 2), (listener, event["userCurrency"], event["amount"]))
        self.assertEqual("tip-latest", donation_event({"user": "Kit", "amount": 5, "currency": "USD",
                                                       "platform": "rumble"})[0])

    def test_a_flows_send_picks_the_listener_by_platform(self):
        names = ("cheer-latest",)
        self.assertEqual("superchat-latest", input_listener("donation", {"platform": "youtube", "amount": 2}, names))
        self.assertEqual("cheer-latest", input_listener("donation", {"platform": "twitch", "amount": 2}, names))
        self.assertEqual("Kit", input_event("donation", {"user": "Kit", "platform": "rumble"})["name"])

    def test_session_data_counts_twitch_bits_once(self):
        self.assertIsNone(se_event("donation", {"user": "Kit", "amount": 100, "platform": "twitch"}))
        self.assertEqual("cheer-latest", se_event("twitch.cheer", {"user": "Kit", "bits": 100})[0])
        self.assertEqual("superchat-latest", se_event("donation", {"user": "Kit", "amount": 2,
                                                                   "platform": "youtube"})[0])

    def test_a_youtube_member_is_a_sponsor(self):
        self.assertEqual("sponsor-latest", se_event("sub", {"user": "Kit", "platform": "youtube"})[0])
        self.assertEqual("subscriber-latest", se_event("twitch.sub", {"user": "Kit", "platform": "twitch"})[0])


if __name__ == "__main__":
    unittest.main()
