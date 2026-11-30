import io
import json
import tarfile
import tempfile
import unittest
import urllib.error
from pathlib import Path

from streamer_toolbox.devtools.licences.third_party_texts import ThirdPartyTexts


def archive(files: dict[str, str]) -> bytes:
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as packed:
        for name, text in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(text.encode())
            packed.addfile(info, io.BytesIO(text.encode()))
    return data.getvalue()


class TestThirdPartyTexts(unittest.TestCase):
    """His 11-23: "make sure the licence files are all in the build"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.root = Path(self._dir.name)
        self.site = self.root / "site"
        lock = self.site / "nicegui" / "elements" / "x" / "package-lock.json"
        lock.parent.mkdir(parents=True)
        lock.write_text(json.dumps({"packages": {
            "": {"version": "1.0.0"},
            "node_modules/shipped": {"version": "1.2.3", "license": "MIT"},
            "node_modules/tool": {"version": "9.9.9", "license": "GPL-3.0", "dev": True}}}), encoding="utf-8")
        bom = self.site / "a-1.dist-info" / "sboms" / "a.cyclonedx.json"
        bom.parent.mkdir(parents=True)
        bom.write_text(json.dumps({"components": [
            {"name": "crate", "version": "0.1.0", "purl": "pkg:cargo/crate@0.1.0",
             "bom-ref": "registry+https://github.com/rust-lang/crates.io-index#crate@0.1.0",
             "licenses": [{"expression": "MIT OR Apache-2.0"}]},
            {"name": "own", "version": "1.0.0", "purl": "pkg:cargo/own@1.0.0", "bom-ref": "path+file:///own"}]}),
            encoding="utf-8")
        self.pages: dict[str, bytes] = {}
        self.texts = ThirdPartyTexts([self.site], self.root / "out", self._get)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _get(self, url: str) -> bytes:
        if url not in self.pages:
            raise urllib.error.HTTPError(url, 403, "too big", None, None)
        return self.pages[url]

    def test_what_nicegui_ships_without_its_build_tools(self) -> None:
        web = self.texts.web()
        self.assertEqual("MIT", web[("shipped", "1.2.3")])
        self.assertNotIn(("tool", "9.9.9"), web)
        self.assertEqual("(MPL-2.0 OR Apache-2.0)", web[("dompurify", "3.4.13")])

    def test_only_crates_from_crates_io(self) -> None:
        self.assertEqual({("crate", "0.1.0"): "MIT OR Apache-2.0"}, self.texts.rust())

    def test_a_package_too_big_for_jsdelivr_comes_from_npm(self) -> None:
        self.pages["https://registry.npmjs.org/@a/big/-/big-1.0.0.tgz"] = archive(
            {"package/LICENSE": "the text", "package/sub/LICENSE": "not this", "package/index.js": "code"})
        self.assertEqual({"LICENSE": "the text"}, self.texts.npm_texts("@a/big", "1.0.0"))

    def test_the_same_text_once_and_one_without_gets_the_standard_text_and_its_maker(self) -> None:
        self.pages["https://cdn.jsdelivr.net/npm/none@1.0.0/package.json"] = json.dumps(
            {"licenses": [{"type": "ISC"}], "author": {"name": "Someone"}}).encode()
        self.pages["https://raw.githubusercontent.com/spdx/license-list-data/main/text/ISC.txt"] = b"ISC standard"
        files = {"one": {"LICENSE": "same"}, "two": {"LICENSE.md": "same"}, "none": {}}
        without = self.texts.write("x.txt", "Title", {("one", "1.0.0"): "MIT", ("two", "2.0.0"): "MIT",
                                                      ("none", "1.0.0"): "see its package"},
                                   lambda name, version: files[name], self.texts.npm_facts)
        self.assertEqual(["none 1.0.0 (ISC) by Someone"], without)
        text = (self.root / "out" / "x.txt").read_text(encoding="utf-8")
        self.assertEqual(1, text.count("\nsame\n"))
        self.assertIn("one 1.0.0 (MIT)\ntwo 2.0.0 (MIT)", text)
        self.assertIn("ISC standard", text)


if __name__ == "__main__":
    unittest.main()
