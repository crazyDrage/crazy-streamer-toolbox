import tomllib
from collections.abc import Collection
from dataclasses import replace
from pathlib import Path

from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_pack import FlowPack
from streamer_toolbox.core.widgets.widget_store import WidgetStore

SWITCHED_ON = "switched_on"  # in the file: the labels of the flows added switched on (his 12-01)
ABOUT = "about.txt"  # a shipped widget's one line for the window (not copied with it)


class DefaultFlows:
    """Ready-made flows put in by a button (his round 66: "a button on every connection with `Add default flows`";
    the Learn tab's "Add to my flows"). They come in switched off, so nothing happens on stream that he didn't
    switch on, in the folder the file names; only the labels the file lists in `switched_on` come in switched on
    (his 12-01: "enable it by default"). Pressing again brings back only the ones missing from that folder:
    one he deleted comes back, one he changed stays as it is. A connection's button shows them first and he
    picks which (round 76).

    A connection's ready-made widgets come the same way (his 12-01: "add the testing widget to the default flow
    for twitch"): a folder of widget folders (Connection.default_widgets), each copied into Overlay → Widgets
    under its own name; one there already is only replaced when he says so."""

    def __init__(self, library: FlowLibrary, deck: DeckStore | None = None,
                 widgets: WidgetStore | None = None) -> None:
        """deck: the Live deck, kept as it is before flows come in (they get no Live button by themselves).
        widgets: his widgets, where the ready-made ones go."""
        self._library = library
        self._deck = deck
        self._widgets = widgets

    def widgets_in(self, folder: Path | None) -> list[tuple[str, str]]:
        """(name, what it is) of each ready-made widget in the folder; none without his widgets."""
        if self._widgets is None or folder is None or not folder.is_dir():
            return []
        return [(name, (folder / name / ABOUT).read_text(encoding="utf-8").strip()
                 if (folder / name / ABOUT).is_file() else "") for name in WidgetStore(folder).names()]

    def widget_there(self, name: str) -> bool:
        return self._widgets is not None and self._widgets.get(name) is not None

    def add_widget(self, folder: Path, name: str) -> bool:
        """Copies the ready-made widget in (one of that name is replaced: what it gathered stays); whether there
        was one to copy."""
        widget = WidgetStore(folder).get(name)
        if self._widgets is None or widget is None:
            return False
        self._widgets.save(widget)
        return True

    def there(self, file: Path, folder: str = "") -> set[str]:
        """The labels of the file's flows that are in the folder already (casefolded)."""
        folder = folder or FlowPack.from_text(file.read_text(encoding="utf-8")).folder
        return {f.label.casefold() for f in self._library.all() if f.folder == folder}

    def add(self, file: Path, folder: str = "",
            only: Collection[str] | None = None) -> tuple[list[str], list[str]]:
        """Puts the file's flows into folder (default: the file's own); with only, just the flows with those
        labels. Gives the labels added and the labels that were there already."""
        text = file.read_text(encoding="utf-8")
        pack = FlowPack.from_text(text)
        on = {str(label).casefold() for label in tomllib.loads(text).get(SWITCHED_ON, [])}
        folder = folder or pack.folder
        have = self.there(file, folder)
        flows = pack.flows if only is None else tuple(f for f in pack.flows if f.label in only)
        missing = tuple(replace(f, enabled=f.label.casefold() in on, folder=folder) for f in flows
                        if f.label.casefold() not in have)
        if missing and self._deck is not None:
            self._deck.keep()
        added = self._library.import_pack(FlowPack(folder, missing), as_is=True) if missing else []
        return [f.label for f in added], [f.label for f in flows if f.label.casefold() in have]

    def update(self, file: Path, labels: Collection[str], folder: str = "") -> list[str]:
        """His yes to "update the existing flows" (11-14): the flows of the file with those labels replace the
        ones of the same label in the folder; each keeps its name and its on/off. Gives the labels updated."""
        pack = FlowPack.from_text(file.read_text(encoding="utf-8"))
        folder = folder or pack.folder
        wanted = {label.casefold() for label in labels}
        mine = {f.label.casefold(): f for f in self._library.all() if f.folder == folder}
        updated = []
        for flow in pack.flows:
            there = mine.get(flow.label.casefold())
            if there is None or flow.label.casefold() not in wanted:
                continue
            self._library.save(replace(flow, name=there.name, enabled=there.enabled, folder=folder), there.name)
            updated.append(flow.label)
        return updated

