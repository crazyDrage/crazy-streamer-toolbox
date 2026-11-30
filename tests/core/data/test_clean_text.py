import unittest

from streamer_toolbox.core.data.boxes.clean_text import CleanText
from streamer_toolbox.core.variables.variable_store import NAME_CHARS


class TestCleanText(unittest.IsolatedAsyncioTestCase):
    """His 11-22: "{OBS_SCENE_NAME} - {VST_MODEL}" as a variable name, and more kinds of names."""

    async def test_a_variable_name_keeps_only_what_a_variable_name_takes(self) -> None:
        clean = CleanText()
        made = await clean.run("Main Scene - Füchsin Größe 2", "variable")
        self.assertEqual("Main_Scene_Fuechsin_Groesse_2", made)
        self.assertLessEqual(set(made), NAME_CHARS)
        self.assertEqual("Cafe_Kitsune", await clean.run("  Café · Kitsune!! ", "variable"))
        self.assertEqual("Main_Scene_Kitsune", await clean.run("Main Scene - Kitsune"))  # variable by default
        with self.assertRaisesRegex(ValueError, "nothing usable"):
            await clean.run(" - !! ", "variable")

    async def test_a_line_name_keeps_letters_of_every_language(self) -> None:
        self.assertEqual("Größe_Füchsin", await CleanText().run(" Größe - Füchsin ", "line"))

    async def test_a_windows_file_name(self) -> None:
        clean = CleanText()
        self.assertEqual("Scene_ Kitsune_ 2_3", await clean.run('Scene: Kitsune? 2/3', "file"))
        self.assertEqual("notes", await clean.run("notes. . ", "file"))
        self.assertEqual("_con.txt", await clean.run("con.txt", "file"))  # Windows refuses CON, NUL ... any case
        self.assertEqual("Größe - Füchsin", await clean.run("Größe - Füchsin", "file"))
        self.assertEqual(255, len(await clean.run("x" * 300, "file")))

    async def test_a_url_part_and_a_slug(self) -> None:
        clean = CleanText()
        self.assertEqual("Main%20Scene%20-%20Gr%C3%B6%C3%9Fe%2Fa%26b", await clean.run("Main Scene - Größe/a&b", "url"))
        self.assertEqual("main-scene-groesse-2", await clean.run("Main Scene -- Größe 2!", "slug"))
        with self.assertRaisesRegex(ValueError, "clean_for must be one of"):
            await clean.run("x", "sideways")


if __name__ == "__main__":
    unittest.main()
