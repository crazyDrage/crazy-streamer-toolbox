from streamer_toolbox.core.deck.boxes.button_values import button_ids
from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.interfaces.box import Box


class GetButtonLabel(Box):
    """Reads the text on a Live button as it is now (his 12-13: "we need a box to the a button label, too"), the
    other half of Set button label: a flow can check what a button says before it changes it."""

    name = "get_button_label"
    label = "Get button text"
    help = "Gives the text on a Live button as it is now. It needs no run wire. Wire Start · Manual's `id` into " \
           "Button to read the button that started the flow"
    group = "Live"
    data_only = True
    labels = {"button": "Button"}
    hints = {"button": "The button's ID (in its window); Start · Manual's `id` is the one that was pressed"}

    def __init__(self, store: DeckStore) -> None:
        self._store = store

        async def buttons() -> dict[str, str]:
            return button_ids(self._store, pages_too=True)

        self.options = {"button": buttons}

    async def run(self, button: str) -> str:
        button = str(button or "").strip()
        found = self._store.load().button(button)
        if found is None:
            raise KeyError(f"the Live deck has no button with the ID {button!r}")
        return found.label
