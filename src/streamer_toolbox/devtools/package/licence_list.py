import json
import re
from email import message_from_bytes
from email.message import Message
from pathlib import Path

FILE = "THIRD-PARTY-LICENSES.txt"
LICENCE_FILE = re.compile(r"(licen[cs]e|copying|notice)", re.I)
NEEDED = ("LICENSE", "NOTICE", "licenses/GPL-3.0.txt", "licenses/web-libraries.txt", "licenses/rust-libraries.txt",
          "licenses/other-libraries.txt", "licenses/python-incorporated.rst", "licenses/covers.json",
          "src/streamer_toolbox/gui/static/drawflow/LICENSE", "src/streamer_toolbox/gui/static/fonts/OFL.txt")
LINUX_NEEDED = "licenses/linux-python/LICENSE.cpython.txt"
# libraries whose package has no licence file: their text is in one of ours (devtools.licences OTHERS), found there
# by their name
TEXT_ELSEWHERE = {"proxy_tools": "licenses/other-libraries.txt"}
INTRO = """Third-party software in this download

The toolbox itself: LICENSE (Apache License 2.0) and NOTICE, next to this file.
Everything else in the download is the work of other people, under their own licences:

  python/                 Python: its LICENSE.txt (Windows: python/LICENSE.txt, Linux: python/lib/python*/LICENSE.txt)
                          and licenses/python-incorporated.rst; on Linux also licenses/linux-python/
  the libraries below     each one's licence files are in its .dist-info folder, at the path listed
  licenses/web-libraries.txt     the web libraries inside NiceGUI
  licenses/rust-libraries.txt    the Rust libraries compiled into cryptography, orjson, pydantic_core, watchfiles
  licenses/other-libraries.txt   jQuery, zlib, LibYAML, libuv, miniaudio's parts, OpenSSL, Material Icons, Roboto,
                                 the MinGW-w64 runtime in the Windows start program
  licenses/GPL-3.0.txt           the GNU GPL, which the GNU LGPL builds on
  src/streamer_toolbox/gui/static/drawflow/LICENSE   Drawflow (MIT)
  src/streamer_toolbox/gui/static/fonts/OFL.txt      IBM Plex (SIL Open Font License 1.1)

LGPL libraries (pynput, pystray, on Linux also python-xlib): they are not changed and stay separate Python files
in the libraries' folder, so you can replace them with your own version of the same library. Their source is the
.py files themselves and the addresses below.
MPL libraries (bidict, certifi, orjson, DOMPurify is MPL or Apache): their source is at the addresses below.
"""


class LicenceList:
    """THIRD-PARTY-LICENSES.txt at the top of a download (his 11-23: "make sure the licence files are all in the
    build"): every library with its version, licence, where its licence files are and where its source is. The
    build stops when a library has no licence file or a text from licenses/ is missing, so a new library can't
    slip in without one."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def write(self, site: Path | None) -> Path:
        problems = [f"{path} is missing" for path in self._needed() if not (self._folder / path).is_file()]
        infos = sorted(site.glob("*.dist-info"), key=lambda d: d.name.casefold()) if site else []
        if not infos:
            problems.append(f"no libraries found in {site}")
        rows, versions = [], {}
        for info in infos:
            metadata = message_from_bytes((info / "METADATA").read_bytes())
            name, version = str(metadata["Name"]), str(metadata["Version"])
            versions[_key(name)] = version
            files = sorted(f.relative_to(self._folder).as_posix() for f in info.rglob("*")
                           if f.is_file() and LICENCE_FILE.search(f.name))
            elsewhere = TEXT_ELSEWHERE.get(_key(name))
            if not files and elsewhere and (self._folder / elsewhere).is_file() \
                    and f"\n{name} {version} " in (self._folder / elsewhere).read_text(encoding="utf-8"):
                files = [elsewhere]
            if not files:
                problems.append(f"{name} {version} has no licence file")
            rows.append(f"{name} {version}\n  licence: {_licence(metadata)}\n  source:  {_source(metadata)}\n"
                        + "".join(f"  text:    {file}\n" for file in files))
        problems += self._outdated(versions)
        if problems:
            raise ValueError("licences: " + "; ".join(problems))
        target = self._folder / FILE
        target.write_text(INTRO + f"\n{len(rows)} Python libraries:\n\n" + "\n".join(rows), encoding="utf-8",
                          newline="\n")
        return target

    def _needed(self) -> tuple[str, ...]:
        return NEEDED + (LINUX_NEEDED,) if (self._folder / "python" / "bin").is_dir() else NEEDED

    def _outdated(self, versions: dict[str, str]) -> list[str]:
        """licenses/ was made for certain versions. A pinned library that moved stops the build; one that came
        along with another may move by itself, so that one only gets a warning in the build's output."""
        covers = self._folder / "licenses" / "covers.json"
        if not covers.is_file():
            return []
        pinned = {_key(name): version for name, version in re.findall(
            r"^([A-Za-z0-9._-]+)==([^\s#]+)", (self._folder / "requirements.txt").read_text(encoding="utf-8"), re.M)}
        problems = []
        for name, made_for in json.loads(covers.read_text(encoding="utf-8")).items():
            now = versions.get(_key(name))
            if now is None or now == made_for:
                continue
            what = f"licenses/ was made for {name} {made_for}, this build has {now}: run devtools.licences again"
            if _key(name) in pinned:
                problems.append(what)
            else:
                print("WARNING " + what)
        return problems


def _key(name: str) -> str:
    return re.sub(r"[-_.]+", "_", name).casefold()


def _licence(metadata: Message) -> str:
    said = metadata.get("License-Expression") or (metadata.get("License") or "").split("\n")[0].strip()
    if said and len(said) <= 60:
        return said
    kinds = [c.split("::")[-1].strip() for c in metadata.get_all("Classifier", []) if c.startswith("License")]
    return "; ".join(kinds) or "see its licence file"


def _source(metadata: Message) -> str:
    urls = {}
    for line in metadata.get_all("Project-URL", []):
        label, _, url = line.partition(",")
        urls[label.strip().casefold().replace("-", "").replace(" ", "")] = url.strip()
    for label in ("source", "sourcecode", "repository", "github", "code", "homepage"):
        if label in urls:
            return urls[label]
    return metadata.get("Home-page") or f"https://pypi.org/project/{metadata['Name']}/"
