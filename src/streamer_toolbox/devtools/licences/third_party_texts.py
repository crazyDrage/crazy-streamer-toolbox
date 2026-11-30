import hashlib
import io
import json
import re
import tarfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LICENCE_FILE = re.compile(r"^(licen[cs]e|copying|notice|unlicense)([-._].*)?$", re.I)
STANDARD_ID = re.compile(r"[A-Za-z0-9.+]+(?:-[A-Za-z0-9.+]+)*")
STANDARD = "https://raw.githubusercontent.com/spdx/license-list-data/main/text/{id}.txt"
JSDELIVR_LIST = "https://data.jsdelivr.com/v1/packages/npm/{name}@{version}?structure=flat"
JSDELIVR_FILE = "https://cdn.jsdelivr.net/npm/{name}@{version}/{file}"
NPM_ARCHIVE = "https://registry.npmjs.org/{name}/-/{base}-{version}.tgz"
CRATE = "https://static.crates.io/crates/{name}/{name}-{version}.crate"
# NiceGUI's own static/ folder: in no lock file. The versions: its DEPENDENCIES.md (v3.17.1) and the files themselves
NICEGUI_STATIC = (("vue", "3.5.22", "MIT"), ("quasar", "2.18.5", "MIT"), ("socket.io-client", "4.8.1", "MIT"),
                  ("@tailwindcss/browser", "4.1.13", "MIT"), ("dompurify", "3.4.13", "(MPL-2.0 OR Apache-2.0)"),
                  ("sass", "1.94.0", "MIT"), ("immutable", "5.1.9", "MIT"), ("@unocss/runtime", "66.6.0", "MIT"),
                  ("@unocss/reset", "66.6.0", "MIT"))
NOT_AN_ID = {"AND", "OR", "WITH", "see", "its", "package", "SEE", "LICENSE", "IN", "LICENSE.txt"}


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "licence-collector"})
    with urllib.request.urlopen(request, timeout=120) as answer:
        return answer.read()


class ThirdPartyTexts:
    """Collects the licence texts the libraries' own packages leave out (his 11-23: "make sure the licence files
    are all in the build"): the web libraries inside NiceGUI (its package has their names in lock files, not
    their licences) and the Rust libraries compiled into cryptography, orjson, pydantic_core and watchfiles
    (their packages list them in an SBOM). Only for a maintainer, when a library changes: the result is kept in
    licenses/ and goes into every download."""

    def __init__(self, sites: Iterable[Path], out: Path, get: Callable[[str], bytes] = fetch) -> None:
        self._sites = list(sites)
        self._out = out
        self._get = get

    def web(self) -> dict[tuple[str, str], str]:
        """(name, version) → the licence it declares: everything NiceGUI ships, without its build tools."""
        found = {(name, version): licence for name, version, licence in NICEGUI_STATIC}
        for site in self._sites:
            for lock in sorted((site / "nicegui").rglob("package-lock.json")):
                packages = json.loads(lock.read_text(encoding="utf-8")).get("packages", {})
                for path, package in packages.items():
                    if path and not package.get("dev") and package.get("version"):
                        name = package.get("name") or path.rsplit("node_modules/", 1)[-1]
                        found[(name, package["version"])] = str(package.get("license") or "see its package")
        return found

    def rust(self) -> dict[tuple[str, str], str]:
        """(name, version) → its licence, from the SBOMs in the wheels; only crates from crates.io."""
        found: dict[tuple[str, str], str] = {}
        for site in self._sites:
            for bom in sorted(site.glob("*.dist-info/sboms/*cyclonedx.json")):
                for part in json.loads(bom.read_text(encoding="utf-8")).get("components", []):
                    if str(part.get("purl", "")).startswith("pkg:cargo/") and "crates.io" in str(part.get("bom-ref")):
                        ids = [entry.get("expression") or entry.get("license", {}).get("id") or
                               entry.get("license", {}).get("name") for entry in part.get("licenses", [])]
                        found[(part["name"], part["version"])] = " AND ".join(i for i in ids if i) or "see its package"
        return found

    def npm_texts(self, name: str, version: str) -> dict[str, str]:
        """Its licence files, by file name. jsDelivr lists them; a package too big for it comes from npm."""
        try:
            listed = json.loads(self._get(JSDELIVR_LIST.format(name=name, version=version)))["files"]
            files = [f["name"].lstrip("/") for f in listed if "/" not in f["name"].lstrip("/")
                     and LICENCE_FILE.match(f["name"].lstrip("/"))]
            return {f: _text(self._get(JSDELIVR_FILE.format(name=name, version=version,
                                                            file=urllib.parse.quote(f)))) for f in files}
        except urllib.error.HTTPError:
            url = NPM_ARCHIVE.format(name=name, base=name.rsplit("/", 1)[-1], version=version)
            return _from_archive(self._get(url))

    def npm_facts(self, name: str, version: str) -> tuple[str, str]:
        """For a package without a licence file: what its package.json declares (also the old `licenses` list)
        and who made it, so the copyright holder is named next to the standard text."""
        facts = json.loads(self._get(JSDELIVR_FILE.format(name=name, version=version, file="package.json")))
        declared = facts.get("license") or facts.get("licenses") or ""
        if isinstance(declared, dict):
            declared = declared.get("type", "")
        if isinstance(declared, list):
            declared = " OR ".join(d.get("type", "") if isinstance(d, dict) else str(d) for d in declared)
        author = facts.get("author") or ""
        if isinstance(author, dict):
            author = author.get("name", "")
        repository = facts.get("repository") or ""
        if isinstance(repository, dict):
            repository = repository.get("url", "")
        return str(declared), ", ".join(part for part in (f"by {author}" if author else "", str(repository)) if part)

    def crate_texts(self, name: str, version: str) -> dict[str, str]:
        return _from_archive(self._get(CRATE.format(name=name, version=version)))

    def write(self, file: str, title: str, packages: dict[tuple[str, str], str],
              texts: Callable[[str, str], dict[str, str]],
              facts: Callable[[str, str], tuple[str, str]] | None = None) -> list[str]:
        """One file: every package with its licence, the same text once. Gives those without a text of their own
        (they get the standard text of what they declare, with who made them when that is known)."""
        names = sorted(packages)
        with ThreadPoolExecutor(8) as pool:
            got = list(pool.map(lambda key: texts(*key), names))
        groups: dict[str, list[str]] = {}
        bodies: dict[str, str] = {}
        without: list[str] = []
        declared: set[str] = set()
        for (name, version), files in zip(names, got):
            licence, made_by = packages[(name, version)], ""
            if not files and facts is not None:
                said, made_by = facts(name, version)
                licence = said or licence
            line = f"{name} {version} ({licence})" + (f" {made_by}" if made_by else "")
            if not files:
                without.append(line)
                declared.update(_ids(licence))
                continue
            body = "\n\n".join(f"--- {f}\n{text.strip()}" for f, text in sorted(files.items()))
            key = hashlib.sha256(re.sub(r"--- .*\n", "", body).encode("utf-8")).hexdigest()
            bodies.setdefault(key, body)
            groups.setdefault(key, []).append(line)
        parts = [f"{title}\n{len(names)} packages. Made by: python -m streamer_toolbox.devtools.licences\n"]
        for key, lines in sorted(groups.items(), key=lambda item: item[1][0].casefold()):
            parts.append("=" * 78 + "\n" + "\n".join(lines) + "\n" + "=" * 78 + "\n\n" + bodies[key] + "\n")
        if without:
            parts.append("=" * 78 + "\nThese packages carry no licence file; each is under the licence it declares "
                         "(standard texts below):\n" + "\n".join(without) + "\n" + "=" * 78 + "\n")
            for licence in sorted(declared):
                parts.append(f"--- {licence}\n" + _text(self._get(STANDARD.format(id=licence))).strip() + "\n")
        self._out.mkdir(parents=True, exist_ok=True)
        (self._out / file).write_text("\n".join(parts), encoding="utf-8", newline="\n")
        return without


def _ids(declared: str) -> set[str]:
    """The licence ids in "(MIT OR Apache-2.0)"."""
    return {word for word in STANDARD_ID.findall(declared) if word not in NOT_AN_ID}


def _text(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def _from_archive(data: bytes) -> dict[str, str]:
    """The licence files in the top folder of a package archive (npm's and crates.io's are both .tar.gz)."""
    found: dict[str, str] = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as packed:
        for member in packed:
            parts = member.name.split("/")
            if member.isfile() and len(parts) == 2 and LICENCE_FILE.match(parts[1]):
                found[parts[1]] = _text(packed.extractfile(member).read())
    return found
