import json
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.devtools.package.licence_list import FILE, LINUX_NEEDED, NEEDED, LicenceList


class TestLicenceList(unittest.TestCase):
    """His 11-23: "make sure the licence files are all in the build"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)
        for path in NEEDED:
            (self.folder / path).parent.mkdir(parents=True, exist_ok=True)
            (self.folder / path).write_text("text", encoding="utf-8")
        (self.folder / "licenses" / "covers.json").write_text(json.dumps({"nicegui": "3.0.0", "orjson": "1.0.0"}),
                                                              encoding="utf-8")
        (self.folder / "requirements.txt").write_text("nicegui==3.0.0   # the GUI\n", encoding="utf-8")
        self.site = self.folder / "python" / "Lib" / "site-packages"
        self._library("nicegui", "3.0.0", "MIT")
        self._library("pynput", "1.8.2", "LGPLv3", file="COPYING.LGPL")

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _library(self, name: str, version: str, licence: str, file: str = "LICENSE") -> None:
        info = self.site / f"{name}-{version}.dist-info"
        (info / "licenses").mkdir(parents=True, exist_ok=True)
        (info / "METADATA").write_text(f"Name: {name}\nVersion: {version}\nLicense: {licence}\n"
                                       f"Project-URL: Source, https://example.invalid/{name}\n", encoding="utf-8")
        if file:
            (info / "licenses" / file).write_text("text", encoding="utf-8")

    def test_every_library_with_its_licence_text_and_source(self) -> None:
        text = LicenceList(self.folder).write(self.site).read_text(encoding="utf-8")
        self.assertEqual(self.folder / FILE, LicenceList(self.folder).write(self.site))
        self.assertIn("2 Python libraries", text)
        self.assertIn("pynput 1.8.2\n  licence: LGPLv3\n  source:  https://example.invalid/pynput\n  text:    "
                      "python/Lib/site-packages/pynput-1.8.2.dist-info/licenses/COPYING.LGPL", text)

    def test_a_library_without_a_licence_file_stops_the_build(self) -> None:
        self._library("nolicence", "1.0.0", "MIT", file="")
        with self.assertRaisesRegex(ValueError, "nolicence 1.0.0 has no licence file"):
            LicenceList(self.folder).write(self.site)
        self.assertFalse((self.folder / FILE).exists())

    def test_a_library_whose_text_is_in_ours(self) -> None:
        """proxy_tools (pywebview's, 12-13) has no licence file: its repository's text is in other-libraries.txt."""
        self._library("proxy_tools", "0.1.0", "MIT", file="")
        with self.assertRaisesRegex(ValueError, "proxy_tools 0.1.0 has no licence file"):  # not there yet
            LicenceList(self.folder).write(self.site)
        (self.folder / "licenses" / "other-libraries.txt").write_text(
            "====\nproxy_tools 0.1.0 (brought by pywebview) (BSD)\n====\nCopyright ...", encoding="utf-8")
        text = LicenceList(self.folder).write(self.site).read_text(encoding="utf-8")
        self.assertIn("proxy_tools 0.1.0\n  licence: MIT\n  source:  https://example.invalid/proxy_tools\n"
                      "  text:    licenses/other-libraries.txt", text)

    def test_a_missing_text_or_no_libraries_stops_it(self) -> None:
        with self.assertRaisesRegex(ValueError, "no libraries found"):
            LicenceList(self.folder).write(None)
        (self.folder / "licenses" / "GPL-3.0.txt").unlink()
        with self.assertRaisesRegex(ValueError, "licenses/GPL-3.0.txt is missing"):
            LicenceList(self.folder).write(self.site)

    def test_the_linux_python_needs_its_own_texts(self) -> None:
        (self.folder / "python" / "bin").mkdir()
        with self.assertRaisesRegex(ValueError, "linux-python"):
            LicenceList(self.folder).write(self.site)
        (self.folder / LINUX_NEEDED).parent.mkdir()
        (self.folder / LINUX_NEEDED).write_text("text", encoding="utf-8")
        LicenceList(self.folder).write(self.site)

    def test_a_pinned_library_that_moved_stops_it_another_one_only_warns(self) -> None:
        self._library("orjson", "1.0.0", "MIT")
        LicenceList(self.folder).write(self.site)
        (self.site / "orjson-1.0.0.dist-info").rename(self.site / "orjson-2.0.0.dist-info")
        self._library("orjson", "2.0.0", "MIT")
        LicenceList(self.folder).write(self.site)  # came along with another one: a warning in the output
        (self.site / "nicegui-3.0.0.dist-info").rename(self.site / "nicegui-3.1.0.dist-info")
        self._library("nicegui", "3.1.0", "MIT")
        with self.assertRaisesRegex(ValueError, "made for nicegui 3.0.0, this build has 3.1.0"):
            LicenceList(self.folder).write(self.site)


if __name__ == "__main__":
    unittest.main()
