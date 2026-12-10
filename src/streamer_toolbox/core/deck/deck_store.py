import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from streamer_toolbox.core.deck.deck import Deck
from streamer_toolbox.core.deck.deck_button import DeckButton
from streamer_toolbox.core.files.write_whole import write_whole
from streamer_toolbox.core.flows.flow import Flow

UNDO_STEPS = 50  # saves that can be undone (in memory, since the toolbox started)


class DeckStore:
    """The Live deck in one JSON file (config/live_deck.json), shared by every device. Until it's first saved,
    the deck is made from the flows (a button per flow).

    `version` goes up on every save and also when the file was changed outside the toolbox (by hand, by Hex, a
    copy from another PC): open Live pages check it every second and draw the deck again (his 11-24: "it has no
    auto update if a new button/page was added? we need that")."""

    def __init__(self, path: Path, flows: Callable[[], list[Flow]]) -> None:
        self._path = path
        self._flows = flows
        self._version = 0
        self._stamp = self._file_stamp()  # the file as the toolbox last wrote or saw it
        self._history: list[str] = []  # the file as it was before each save, newest last (undo)
        self._followed_cache: set[tuple[str, str]] | None = None
        self._followed_at = -1

    @property
    def version(self) -> int:
        """Goes up on every save and when the file changed outside the toolbox: open Live pages draw it again."""
        stamp = self._file_stamp()
        if stamp != self._stamp:
            self._stamp = stamp
            self._version += 1
        return self._version

    def _file_stamp(self) -> tuple[int, int] | None:
        try:
            info = self._path.stat()
        except OSError:
            return None
        return info.st_mtime_ns, info.st_size

    def _wrote(self) -> None:
        self._stamp = self._file_stamp()
        self._version += 1

    def followed(self) -> set[tuple[str, str]]:
        """(flow name, output) of every button with a state (DeckStates keeps those through a restart). Read
        again only after a save."""
        version = self.version
        if self._followed_at != version or self._followed_cache is None:
            self._followed_at = version
            self._followed_cache = {(b.action[5:], b.state) for page in self.load().pages for b in page.buttons
                                    if b.state and b.action.startswith("flow.")}
        return self._followed_cache

    @property
    def can_undo(self) -> bool:
        return bool(self._history)

    def undo(self) -> bool:
        """The deck as it was before the last save (any device's; his 11-18 pick 5). Kept since the toolbox
        started, the last UNDO_STEPS saves. False: nothing to undo."""
        if not self._history:
            return False
        write_whole(self._path, self._history.pop())
        self._wrote()
        return True

    def load(self) -> Deck:
        """The deck; each button with its ID (one the file doesn't have yet is given while it is read, the same each
        time; saving keeps it)."""
        deck = self._read() if self._path.is_file() else Deck.from_flows(self._flows())
        deck.give_ids()
        return deck

    def _read(self) -> Deck:
        return Deck.from_dict(json.loads(self._path.read_text(encoding="utf-8")))

    def keep(self) -> None:
        """Saves the deck as it is now when it was never saved, so flows that come in next (default flows, an
        import) don't get a button by themselves (his round 88: "Adding the default flows should not add the
        view in the live tab")."""
        if not self._path.is_file():
            self.save(self.load())

    def save(self, deck: Deck) -> None:
        """Writes the deck; a button without an ID (new, a copy) gets one first (Deck.give_ids)."""
        deck.give_ids()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if self._path.is_file():
            self._history = [*self._history, self._path.read_text(encoding="utf-8")][-UNDO_STEPS:]
        write_whole(self._path, json.dumps(deck.to_dict(), indent=2, ensure_ascii=False))
        self._wrote()

    def give_ids(self) -> int:
        """Settings version 13 (ButtonIdsUpgrade): every saved button gets an ID; how many got one. A deck never
        saved is left alone (its buttons get their IDs when it is first saved)."""
        if not self._path.is_file():
            return 0
        deck = self._read()
        given = deck.give_ids()
        if given:
            self.save(deck)
        return given

    def set_value(self, button_id: str, name: str, value: Any) -> DeckButton:
        """One of the button's "Values it sends" (Set button value); the button."""
        return self._change(button_id, lambda button: button.params.__setitem__(name, value))

    def set_label(self, button_id: str, label: str) -> DeckButton:
        """The text on the button (Set button label); the button."""
        return self._change(button_id, lambda button: setattr(button, "label", label))

    def _change(self, button_id: str, change: Callable[[DeckButton], None]) -> DeckButton:
        deck = self.load()
        button = deck.button(button_id)
        if button is None:
            raise KeyError(f"the Live deck has no button with the ID {button_id!r}")
        change(button)
        self.save(deck)
        return button
