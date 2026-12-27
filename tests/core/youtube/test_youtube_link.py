import unittest

from streamer_toolbox.core.youtube.youtube_link import YoutubeLink

ID = "jNQXAC9IVRw"


class TestYoutubeLink(unittest.TestCase):
    def test_every_kind_of_link_gives_the_id_and_start(self) -> None:
        for link, start in ((f"https://www.youtube.com/watch?v={ID}", 0),
                            (f"https://youtube.com/watch?v={ID}&t=1m30s", 90),
                            (f"https://youtu.be/{ID}?t=42", 42),
                            (f"https://youtu.be/{ID}?si=abc", 0),
                            (f"https://www.youtube.com/shorts/{ID}", 0),
                            (f"https://www.youtube.com/embed/{ID}?start=10", 10),
                            (f"https://www.youtube.com/live/{ID}?feature=share", 0),
                            (f"https://m.youtube.com/watch?v={ID}&t=1h2m3s", 3723),
                            (f"https://music.youtube.com/watch?v={ID}&list=x", 0),
                            (f"youtube.com/watch?v={ID}", 0),
                            (f" {ID} ", 0)):
            self.assertEqual((ID, start), YoutubeLink.parse(link), link)

    def test_anything_else_says_so(self) -> None:
        for link in ("", "https://www.twitch.tv/somebody", "https://www.youtube.com/@channel",
                     "https://evil.example/watch?v=" + ID, "https://youtu.be/short"):
            with self.assertRaisesRegex(ValueError, "not a YouTube video link"):
                YoutubeLink.parse(link)


if __name__ == "__main__":
    unittest.main()
