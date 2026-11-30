import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.system.installed_programs import _file, _steam_games
from streamer_toolbox.core.system.program_finder import ProgramFinder


class TestProgramFinder(unittest.TestCase):
    """His 11-22: "An auto search would be nice ... Is there a way to find the open software?" The running
    programs first (their path is sure), then where Windows and Steam keep programs."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.root = Path(self._dir.name)
        self.running: list[Path] = []
        self.installed: list[Path] = []
        self.finder = ProgramFinder(lambda: self.running, lambda: self.installed)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _exe(self, relative: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
        return path

    def test_a_running_one_comes_first_then_installed_files_and_folders(self) -> None:
        obs = self._exe("Program Files/obs-studio/bin/64bit/obs64.exe")
        other = self._exe("elsewhere/obs64.exe")
        voicemod = self._exe("Voicemod V3/Voicemod.exe")
        self.installed = [self.root / "gone", voicemod, self.root / "Program Files"]
        self.assertEqual(obs, self.finder.find(["OBS64.EXE"]))  # three folders down, any case
        self.assertEqual(voicemod, self.finder.find(["VoicemodDesktop.exe", "Voicemod.exe"]))
        self.running = [Path("C:/Windows/explorer.exe"), other]
        self.assertEqual(other, self.finder.find(["obs64.exe"]))
        self.assertIsNone(self.finder.find(["SAMMI Core.exe"]))
        self.assertIsNone(self.finder.find([]))

    def test_not_deeper_than_three_folders(self) -> None:
        self._exe("games/a/b/c/d/deep.exe")
        self.installed = [self.root / "games"]
        self.assertIsNone(self.finder.find(["deep.exe"]))

    def test_running_is_told_by_the_file_name(self) -> None:
        self.running = [Path("D:/other copy/OBS64.exe")]
        self.assertTrue(self.finder.is_running(Path("C:/Program Files/obs-studio/bin/64bit/obs64.exe")))
        self.assertFalse(self.finder.is_running(Path("C:/x/Warudo.exe")))

    def test_windows_registry_texts_and_steam_libraries(self) -> None:
        self.assertEqual([Path("C:/x/obs64.exe")], _file('"C:/x/obs64.exe",0'))
        self.assertEqual([Path("C:/x/CrowdControl.exe")], _file("C:/x/CrowdControl.exe,0"))
        self.assertEqual([Path("C:/x/Uninstall Lumia Stream.exe")], _file('"C:/x/Uninstall Lumia Stream.exe" /S'))
        self.assertEqual([], _file("MsiExec.exe /X{1234}"))
        self.assertEqual([], _file("C:/x/uninstallerIcon.ico"))
        steam, library = self.root / "Steam", self.root / "Library"
        (steam / "steamapps" / "common" / "VTube Studio").mkdir(parents=True)
        (library / "steamapps" / "common" / "Warudo").mkdir(parents=True)
        (steam / "steamapps" / "libraryfolders.vdf").write_text(
            '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"' + str(steam).replace("\\", "\\\\") + '"\n\t}\n'
            '\t"1"\n\t{\n\t\t"path"\t\t"' + str(library).replace("\\", "\\\\") + '"\n\t}\n}\n', encoding="utf-8")
        self.assertEqual({"VTube Studio", "Warudo"}, {p.name for p in _steam_games(str(steam))})
        self.assertEqual([], _steam_games(""))


if __name__ == "__main__":
    unittest.main()
