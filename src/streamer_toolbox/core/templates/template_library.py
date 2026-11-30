import logging
import re
from pathlib import Path

from streamer_toolbox.core.exports.export_reader import ExportReader
from streamer_toolbox.core.exports.toolbox_export import ENDING, ToolboxExport
from streamer_toolbox.core.files.write_whole import write_whole
from streamer_toolbox.core.templates.template import Template

log = logging.getLogger(__name__)
SHIPPED = Path(__file__).parent / "shipped"  # the toolbox's own templates, in every download
OWN_ID = "own:"  # an own template's id starts with it; a shipped one's is its file name


class TemplateLibrary:
    """The templates of the Templates page (his round 98: "I can create flows, events, widgets and add the settings
    files. In templates will be a list of finished flows, which can be used from other users. Every template
    should have a Title, description, and a button to import the template"). His answer: the toolbox's own
    (shipped, they come with every update) and his own (Export → Save as template, in the settings folder's
    templates/). Each is a .toolbox file: a normal export, so its import is the normal import."""

    def __init__(self, own: Path, shipped: Path = SHIPPED) -> None:
        self._own = own
        self._shipped = shipped

    def all(self) -> list[Template]:
        """The shipped ones first, then his own; A-Z by title in each."""
        found = [self._read(path, shipped=True) for path in sorted(self._shipped.glob(f"*{ENDING}"))] + \
                [self._read(path, shipped=False) for path in sorted(self._own.glob(f"*{ENDING}"))]
        kept = [t for t in found if t is not None]
        return sorted(kept, key=lambda t: (not t.shipped, t.title.casefold()))

    def export(self, template_id: str) -> ToolboxExport:
        return ExportReader.file(self._path(template_id).read_bytes(), self._path(template_id).name)

    def save(self, export: ToolboxExport) -> Template:
        """An export as one of his own templates (a new file; one with the same title stays)."""
        self._own.mkdir(parents=True, exist_ok=True)
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", export.title).strip("._") or "template"
        path, number = self._own / f"{stem}{ENDING}", 2
        while path.exists():
            path, number = self._own / f"{stem}_{number}{ENDING}", number + 1
        write_whole(path, export.to_bytes())
        return self._read(path, shipped=False)

    def delete(self, template_id: str) -> None:
        """Only his own; a shipped one comes back with every update."""
        if not template_id.startswith(OWN_ID):
            raise ValueError("a template that comes with the toolbox can't be deleted")
        self._path(template_id).unlink(missing_ok=True)

    def _path(self, template_id: str) -> Path:
        own = template_id.startswith(OWN_ID)
        name = template_id.removeprefix(OWN_ID)
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name.startswith("."):
            raise ValueError(f"no template {template_id!r}")
        path = (self._own if own else self._shipped) / f"{name}{ENDING}"
        if not path.is_file():
            raise ValueError(f"no template {template_id!r}")
        return path

    @staticmethod
    def _read(path: Path, shipped: bool) -> Template | None:
        try:
            export = ToolboxExport.from_bytes(path.read_bytes())
        except (OSError, ValueError) as e:
            log.warning("template %s left out: %s", path.name, e)
            return None
        stem = path.name.removesuffix(ENDING)
        return Template(stem if shipped else OWN_ID + stem, export.title, export.description, shipped, path,
                        Template.count([str(e["kind"]) for e in export.entries]))
