"""Makes the texts in licenses/ again, when a library changes (needs the internet):

    $env:PYTHONPATH = "src"; .venv\\Scripts\\python.exe -m streamer_toolbox.devtools.licences <site-packages> ...

Give the site-packages of a Windows build and the unpacked Linux wheels (their compiled parts can differ).
"""
import json
import re
import sys
import tarfile
import urllib.request
from email import message_from_bytes
from pathlib import Path

from streamer_toolbox.devtools.licences.third_party_texts import ThirdPartyTexts, fetch

REPO = Path(__file__).resolve().parents[3].parent
RAW = "https://raw.githubusercontent.com/"
COMPILED = ("cryptography", "orjson", "pydantic_core", "watchfiles")
PBS = "https://raw.githubusercontent.com/astral-sh/python-build-standalone/latest-release/latest-release.json"
PBS_FULL = r"cpython-3\.14\.\d+\+\d+-x86_64-unknown-linux-gnu-pgo\+lto-full\.tar\.zst"
# parts that sit inside something else and bring no licence text of their own
OTHERS = (
    ("jQuery 3.7.1 (the overlay's widgets)", "MIT", RAW + "jquery/jquery/3.7.1/LICENSE.txt"),
    ("zlib (zlib1.dll, for Tcl/Tk on Windows)", "Zlib", RAW + "madler/zlib/v1.3.1/LICENSE"),
    ("LibYAML 0.2.5 (inside PyYAML)", "MIT", RAW + "yaml/libyaml/0.2.5/License"),
    ("libuv (inside uvloop, Linux)", "MIT", RAW + "libuv/libuv/v1.x/LICENSE"),
    ("libuv, its extra parts", "see the text", RAW + "libuv/libuv/v1.x/LICENSE-extra"),
    ("miniaudio (inside the miniaudio library)", "Public domain or MIT-0", RAW + "mackron/miniaudio/master/LICENSE"),
    ("dr_flac, dr_mp3, dr_wav (inside the miniaudio library)", "Public domain or MIT-0",
     RAW + "mackron/dr_libs/master/LICENSE"),
    ("stb_vorbis (inside the miniaudio library)", "Public domain or MIT", RAW + "nothings/stb/master/LICENSE"),
    ("OpenSSL 4.0.3 (inside cryptography)", "Apache-2.0", RAW + "openssl/openssl/openssl-4.0.3/LICENSE.txt"),
    ("Material Icons, Material Symbols (fonts inside NiceGUI)", "Apache-2.0",
     RAW + "google/material-design-icons/master/LICENSE"),
    ("Roboto (font inside NiceGUI)", "OFL-1.1", "https://cdn.jsdelivr.net/npm/@fontsource/roboto@5.2.8/LICENSE"),
    ("MinGW-w64 runtime (inside crazy-streamer-toolbox.exe, the Windows start program)", "see the text",
     RAW + "mingw-w64/mingw-w64/master/COPYING.MinGW-w64-runtime/COPYING.MinGW-w64-runtime.txt"),
    # declares nothing and has no licence file; it is a fork of zaach/jsonlint, whose README gives the MIT License
    ("@mapbox/jsonlint-lines-primitives 2.0.2 (inside Plotly in NiceGUI): the project it is forked from", "MIT",
     RAW + "zaach/jsonlint/master/README.md"),
    ("proxy_tools 0.1.0 (brought by pywebview): its package has no licence file, its repository has this one",
     "BSD", RAW + "jtushman/proxy_tools/master/LICENSE.txt"),
)


def others(out: Path) -> None:
    parts = ["Parts inside other libraries that bring no licence text of their own.\n"]
    for what, licence, url in OTHERS:
        text = fetch(url).decode("utf-8", errors="replace").replace("\r\n", "\n").strip()
        parts.append(f"{'=' * 78}\n{what} ({licence})\nFrom: {url}\n{'=' * 78}\n\n{text}\n")
    (out / "other-libraries.txt").write_text("\n".join(parts), encoding="utf-8", newline="\n")


def linux_python(out: Path) -> str:
    """The licences of what python-build-standalone compiled into the Linux Python: only its "full" archive has
    them. Read as a stream, and left as soon as the licences folder is over."""
    release = json.loads(fetch(PBS))
    prefix = release["asset_url_prefix"]
    name = re.search(PBS_FULL, fetch(f"{prefix}/SHA256SUMS").decode()).group(0)
    folder = out / "linux-python"
    folder.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(f"{prefix}/{name.replace('+', '%2B')}", headers={"User-Agent": "licences"})
    count = 0
    with urllib.request.urlopen(request, timeout=300) as answer, tarfile.open(fileobj=answer, mode="r|zst") as packed:
        for member in packed:
            if member.name.startswith("python/licenses/") and member.isfile():
                data = packed.extractfile(member).read().replace(b"\r\n", b"\n")
                (folder / Path(member.name).name).write_bytes(data)
                count += 1
            elif count:
                break
    print(f"Linux Python: {count} licence files from {name}")
    return release["tag"]


def covers(sites: list[Path], tag: str) -> dict[str, str]:
    """Which versions these texts were made for: the build says so when a library has moved on."""
    found = {"python-build-standalone": tag}
    for site in sites:
        for info in site.glob("*.dist-info/METADATA"):
            metadata = message_from_bytes(info.read_bytes())
            key = str(metadata["Name"]).casefold().replace("-", "_")
            if key in ("nicegui", *COMPILED):
                found[key] = str(metadata["Version"])
    return found


if __name__ == "__main__":
    sites = [Path(path) for path in sys.argv[1:]]
    if not sites:
        sys.exit(__doc__)
    target = REPO / "licenses"
    texts = ThirdPartyTexts(sites, target)
    for file, title, packages, read, facts in (
            ("web-libraries.txt", "The web libraries inside NiceGUI.", texts.web(), texts.npm_texts, texts.npm_facts),
            ("rust-libraries.txt", "The Rust libraries compiled into cryptography, orjson, pydantic_core and "
                                   "watchfiles.", texts.rust(), texts.crate_texts, None)):
        without = texts.write(file, title, packages, read, facts)
        print(f"{file}: {len(packages)} packages, {len(without)} without a licence file of their own")
        for line in without:
            if "see its package" in line or "()" in line:
                print("    NO LICENCE KNOWN:", line)
    others(target)
    (target / "GPL-3.0.txt").write_bytes(fetch("https://www.gnu.org/licenses/gpl-3.0.txt").replace(b"\r\n", b"\n"))
    (target / "python-incorporated.rst").write_bytes(
        fetch(RAW + "python/cpython/v3.14.3/Doc/license.rst").replace(b"\r\n", b"\n"))
    made_for = covers(sites, linux_python(target))
    (target / "covers.json").write_text(json.dumps(made_for, indent=1, sort_keys=True) + "\n", encoding="utf-8",
                                        newline="\n")
    print("made for:", made_for)
