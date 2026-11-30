import base64
import binascii
import io
import json
import zipfile
from dataclasses import dataclass, field
from typing import Any

from streamer_toolbox.core.app_version import APP_VERSION
from streamer_toolbox.core.upgrades.settings_version import SETTINGS_VERSION, VERSION_KEY

FORMAT_KEY = "toolbox_export"  # in manifest.json: this is an export, and the format's number
FORMAT = 1
MANIFEST = "manifest.json"
ENDING = ".toolbox"
MOST_BYTES = 2 * 1024 ** 3  # an export that unpacks to more is refused (a broken or harmful file)
FILE_DATA = "file_data"  # in the text form: place in the zip → the file as base64
# his round 98 ("Sounds good"): files go into the copied text while it stays under this, else "use the file"
TEXT_LIMIT = 1_000_000


@dataclass
class ToolboxExport:
    """A `.toolbox` file (his round 86: one file with everything connected): a zip with manifest.json and the
    files that came along. The manifest has the format's number, the settings version and the toolbox version
    it was made with, its title and description, and one entry per part: {kind, key, title, data, files}.
    `data` is what the toolbox keeps for that part (an alert's to_dict, a flow's file, ...); `files` maps a file
    the data names (a picture's path as it was on the PC that made it, a widget's own file) to its place in the
    zip.

    The text form (his round 98: "File and clipboard (JSON) ... share it over chat"): the same manifest as one
    line of JSON, its files inside as base64 (FILE_DATA). Both carry settings_version and app_version (his "Just
    in case something needs to be converted": ExportImporter upgrades older flows, refuses newer exports).

    Never inside: tokens, keys, accounts (they are in secrets/, which no part reads)."""

    title: str
    entries: list[dict[str, Any]] = field(default_factory=list)
    files: dict[str, bytes] = field(default_factory=dict)
    settings_version: int = SETTINGS_VERSION
    app_version: str = APP_VERSION
    description: str = ""  # what it is, shown on import and on the Templates page (his round 98)

    def _manifest(self) -> dict[str, Any]:
        return {FORMAT_KEY: FORMAT, VERSION_KEY: self.settings_version, "app_version": self.app_version,
                "title": self.title, "description": self.description, "parts": self.entries}

    def to_text(self) -> str:
        """One line of JSON with the files inside, to copy and paste in a chat."""
        data = {name: base64.b64encode(content).decode("ascii") for name, content in self.files.items()}
        return json.dumps({**self._manifest(), FILE_DATA: data}, ensure_ascii=False, separators=(",", ":"))

    @classmethod
    def from_text(cls, text: str) -> "ToolboxExport":
        """The text form back. Text around it (a chat's ```json fences, a line before it) is left out."""
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end < start:
            raise ValueError("this is not a toolbox export (no JSON in it)")
        try:
            manifest = json.loads(text[start:end + 1])
        except ValueError as e:
            raise ValueError(f"this is not a toolbox export (its JSON is broken: {e})") from None
        if not isinstance(manifest, dict):
            raise ValueError("this is not a toolbox export")
        packed = manifest.get(FILE_DATA) or {}
        if not isinstance(packed, dict):
            raise ValueError("this export's files are broken")
        try:
            files = {str(name): base64.b64decode(str(content), validate=True) for name, content in packed.items()}
        except (binascii.Error, ValueError):
            raise ValueError("this export's files are broken (cut off when it was copied?)") from None
        if sum(len(content) for content in files.values()) > MOST_BYTES:
            raise ValueError("this export unpacks to more than 2 GB: refused")
        return cls._read(manifest, files)

    def to_bytes(self) -> bytes:
        manifest = self._manifest()
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(MANIFEST, json.dumps(manifest, indent=1, ensure_ascii=False))
            for name, content in self.files.items():
                archive.writestr(name, content)
        return out.getvalue()

    @classmethod
    def from_bytes(cls, content: bytes) -> "ToolboxExport":
        """ValueError with a reason he can read: not an export, made by a newer toolbox, broken."""
        try:
            archive = zipfile.ZipFile(io.BytesIO(content))
        except zipfile.BadZipFile:
            raise ValueError("this is not a toolbox export (not a zip file)") from None
        with archive:
            names = archive.namelist()
            if MANIFEST not in names:
                raise ValueError("this is not a toolbox export (it has no manifest.json)")
            if sum(info.file_size for info in archive.infolist()) > MOST_BYTES:
                raise ValueError("this export unpacks to more than 2 GB: refused")
            try:
                manifest = json.loads(archive.read(MANIFEST).decode("utf-8"))
            except ValueError as e:
                raise ValueError(f"this export's manifest.json is broken: {e}") from None
            if not isinstance(manifest, dict):
                raise ValueError("this is not a toolbox export")
            files = {name: archive.read(name) for name in names if name != MANIFEST and _safe(name)}
        return cls._read(manifest, files)

    @classmethod
    def _read(cls, manifest: dict[str, Any], files: dict[str, bytes]) -> "ToolboxExport":
        """The manifest checked, with the files its parts name (only those, only safe places)."""
        if FORMAT_KEY not in manifest:
            raise ValueError("this is not a toolbox export")
        if manifest[FORMAT_KEY] != FORMAT:
            raise ValueError(f"this export was made by a newer toolbox (format {manifest[FORMAT_KEY]!r}): "
                             "update this toolbox first")
        entries = [e for e in manifest.get("parts", []) if isinstance(e, dict) and e.get("kind") and e.get("key")]
        wanted = {place for e in entries for place in (e.get("files") or {}).values()}
        files = {name: content for name, content in files.items() if name in wanted and _safe(name)}
        try:
            version = int(manifest.get(VERSION_KEY, 0))
        except (TypeError, ValueError):
            raise ValueError("this export's settings version is broken") from None
        return cls(str(manifest.get("title") or "Import"), entries, files, version,
                   str(manifest.get("app_version") or "?"), str(manifest.get("description") or ""))

    def size(self) -> int:
        return sum(len(content) for content in self.files.values())


def _safe(name: str) -> bool:
    """A place inside the zip that can't lead out of a folder it is unpacked into."""
    parts = name.replace("\\", "/").split("/")
    return bool(name) and not name.startswith(("/", "\\")) and ".." not in parts and ":" not in parts[0]
