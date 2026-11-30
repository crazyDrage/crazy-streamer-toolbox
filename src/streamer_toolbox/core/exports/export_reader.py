import re
import tomllib
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

from streamer_toolbox.core.exports.toolbox_export import FORMAT_KEY, ToolboxExport
from streamer_toolbox.core.flows.flow_pack import FlowPack
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.upgrades.settings_version import VERSION_KEY

ACCEPTS = ".toolbox,.zip,.json,.txt,.toml"  # what the import windows' file pickers offer
JSON_START = re.compile(r"\s*(```[a-z]*\s*)?\{")  # pasted JSON, perhaps in a chat's ```json fence or after a line


class ExportReader:
    """Whatever he picks or pastes, as one ToolboxExport (his round 98: import from a file or the clipboard):
    a .toolbox file (a zip), its text form (JSON, pasted from a chat), or an older flow export, one flow (.toml)
    or a folder of flows (.flows.toml). The older ones keep their settings version, so their flows are
    upgraded on import like any export's."""

    @staticmethod
    def file(content: bytes, file_name: str = "") -> ToolboxExport:
        if zipfile.is_zipfile(BytesIO(content)):
            return ToolboxExport.from_bytes(content)
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError(f"{file_name or 'this file'} is not a toolbox export") from None
        return ExportReader.text(text, file_name)

    @staticmethod
    def text(text: str, file_name: str = "") -> ToolboxExport:
        if not text.strip():
            raise ValueError("there is nothing to import (the text is empty)")
        if JSON_START.match(text) or f'"{FORMAT_KEY}"' in text:  # a TOML flow file never starts with {
            return ToolboxExport.from_text(text)
        try:
            data = tomllib.loads(text)
        except ValueError:
            raise ValueError(f"{file_name or 'this'} is not a toolbox export (neither JSON nor a flow file)") \
                from None
        return _flows(data, file_name)


def _flows(data: dict[str, Any], file_name: str) -> ToolboxExport:
    """An older flow export as an export with flow parts."""
    try:
        if FlowPack.is_pack(data):
            pack = FlowPack.from_data(data)
            flows, version, title = pack.flows, pack.settings_version, pack.folder or "Flows"
        else:
            if "nodes" not in data and "steps" not in data:
                raise ValueError("it has no boxes")
            label = str(data.get("label") or Path(file_name).stem or "Imported flow")
            key = re.sub(r"[^a-z0-9_]+", "_", Path(file_name).stem.lower().removesuffix(".flows")).strip("_")
            flow = FlowStore.parse(key or "imported_flow", {**data, "label": label})
            flows, version, title = (flow,), int(data.get(VERSION_KEY, 0)), label
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f"{file_name or 'this'} is not a flow file: {e}") from None
    entries = [{"kind": "flow", "key": f.name, "title": f.label, "data": {"name": f.name, **FlowStore.to_data(f)},
                "files": {}} for f in flows]
    return ToolboxExport(title, entries, {}, version, "?")
