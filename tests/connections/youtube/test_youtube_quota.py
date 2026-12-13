import unittest

from streamer_toolbox.connections.youtube.youtube_quota import DAY_POINTS, FASTEST, fastest_chat, quota_day


class TestYouTubeQuota(unittest.TestCase):
    def test_the_old_defaults_dont_fit_five_hours(self) -> None:
        day = quota_day(5, 10, 60)  # chat every 10 s, subscribers every 60 s
        self.assertEqual((1140, 9000, 1440, 0), (day.looking, day.chat, day.subscribers, day.sending))
        self.assertEqual(11580, day.total)
        self.assertFalse(day.fits)

    def test_sending_costs_fifty_and_accounts_multiply_the_asks(self) -> None:
        self.assertEqual(1000, quota_day(0, 10, 0, sent=20).sending)
        one, two = quota_day(2, 10, 60), quota_day(2, 10, 60, accounts=2)
        self.assertEqual(2 * (one.looking + one.chat + one.subscribers), two.total)

    def test_off_and_never_faster_than_fastest(self) -> None:
        self.assertEqual(0, quota_day(2, 10, 0).subscribers)
        self.assertEqual(quota_day(1, FASTEST, 0).chat, quota_day(1, 1, 0).chat)

    def test_the_fastest_chat_that_fits(self) -> None:
        best = fastest_chat(4, 60)
        self.assertTrue(quota_day(4, best, 60).fits)
        self.assertFalse(quota_day(4, best - 1, 60).fits)
        self.assertIsNone(fastest_chat(4, 60, sent=DAY_POINTS))  # sending alone is too much
        self.assertEqual(FASTEST, fastest_chat(0, 60))


if __name__ == "__main__":
    unittest.main()
