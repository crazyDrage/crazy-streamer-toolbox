import unittest

from streamer_toolbox.core.flows.boxes.color_as_text import ColorAsText
from streamer_toolbox.core.flows.boxes.color_from_text import ColorFromText
from streamer_toolbox.core.flows.boxes.invert_color import InvertColor


class TestColorBoxes(unittest.IsolatedAsyncioTestCase):
    async def test_from_text_reads_every_way_he_listed(self) -> None:
        """His 12-10 list: rgba(2,35,35,0), rgb(2,35,35), 2 35 35 0, red, #000000."""
        box = ColorFromText()
        self.assertEqual(await box.run("rgba(2,35,35,0)"), "#02232300")
        self.assertEqual(await box.run("rgb(2,35,35)"), "#022323")
        self.assertEqual(await box.run("2 35 35 0"), "#02232300")
        self.assertEqual(await box.run("2 35 35"), "#022323")
        self.assertEqual(await box.run("red"), "#FF0000")
        self.assertEqual(await box.run("#000000"), "#000000")

    async def test_from_text_reads_short_hex_alpha_percent_and_hsl(self) -> None:
        box = ColorFromText()
        self.assertEqual(await box.run("#f80"), "#FF8800")
        self.assertEqual(await box.run("ff8000"), "#FF8000")
        self.assertEqual(await box.run("#FF800080"), "#FF800080")
        self.assertEqual(await box.run("#FF8000FF"), "#FF8000")  # not see-through: no alpha part
        self.assertEqual(await box.run(" RGBA(255, 128, 0, 50%) "), "#FF800080")
        self.assertEqual(await box.run("255, 128, 0, 128"), "#FF800080")  # above 1: counted 0-255
        self.assertEqual(await box.run("rgb(255 128 0 / 0.5)"), "#FF800080")
        self.assertEqual(await box.run("hsl(120, 100%, 50%)"), "#00FF00")
        self.assertEqual(await box.run("Transparent"), "#00000000")

    async def test_from_text_refuses_what_is_no_colour(self) -> None:
        for text in ("", "banana", "1 2", "1 2 3 4 5", "rgb(1, x, 3)"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                await ColorFromText().run(text)

    async def test_as_text_writes_the_picked_way_and_gives_the_numbers(self) -> None:
        box = ColorAsText()
        cases = {"hex": "#022323", "hex_alpha": "#02232300", "rgb": "rgb(2, 35, 35)",
                 "rgba": "rgba(2, 35, 35, 0)", "numbers": "2 35 35", "numbers_alpha": "2 35 35 0",
                 "hsl": "hsl(180, 89%, 7%)"}
        for give_as, text in cases.items():
            with self.subTest(give_as=give_as):
                self.assertEqual((await box.run("#02232300", give_as))["text"], text)
        self.assertEqual(await box.run("#FF800080", "rgba"),
                         {"text": "rgba(255, 128, 0, 0.502)", "red": 255, "green": 128, "blue": 0,
                          "alpha": 0.502})
        with self.assertRaises(ValueError):
            await box.run("#000000", "cmyk")

    async def test_invert_turns_light_to_dark_or_keeps_it(self) -> None:
        box = InvertColor()
        self.assertEqual(await box.run("#FF8000"), "#007FFF")
        self.assertEqual(await box.run("white"), "#000000")
        self.assertEqual(await box.run("#FF800080"), "#007FFF80")  # how see-through stays
        # keep light and dark: a light orange becomes a light blue (not the dark blue a negative gives); white
        # stays white
        self.assertEqual(await box.run("#FFC080"), "#003F7F")
        self.assertEqual(await box.run("#FFC080", keep_light=True), "#80BFFF")
        self.assertEqual(await box.run("white", keep_light=True), "#FFFFFF")
