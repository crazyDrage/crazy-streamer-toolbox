from collections.abc import Callable

from streamer_toolbox.core.upgrades.settings_upgrade import SettingsUpgrade


class ButtonIdsUpgrade(SettingsUpgrade):
    """Settings version 13 (2026-12-09, docs/SETTINGS_CHANGES.md), his "I need a variable on `Start · Manual` ...
    ID": every Live button gets an ID (button_1, ...), kept in live_deck.json, so a flow can find the button that
    started it (Start · Manual's `id`; Set / Get button value). `give_ids()` writes them (DeckStore.give_ids) and gives how many."""

    version = 13
    about = "Live button IDs"

    def __init__(self, give_ids: Callable[[], int]) -> None:
        self._give_ids = give_ids

    def run(self) -> list[str]:
        given = self._give_ids()
        return [f"{given} Live buttons got an ID"] if given else []
