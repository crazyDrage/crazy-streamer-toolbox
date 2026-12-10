from streamer_toolbox.core.deck.boxes.button_values import button_ids
from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.interfaces.box import Box


class SetButtonLabel(Box):
    """Changes the text on a Live button (his 12-10: "We need a box for the button name to change, too"); every open
    Live page shows it at once, and it stays (saved in the deck)."""

    name = "set_button_label"
    label = "Set button label"
    help = "Changes the text on a Live button; every open Live page shows it at once, and it stays. Wire " \
           "Start · Manual's `id` into Button to change the button that started the flow"
    group = "Live"
    labels = {"button": "Button", "label": "Label"}
    hints = {"button": "The button's ID (in its window); Start · Manual's `id` is the one that was pressed",
             "label": "The new text on the button"}

    def __init__(self, store: DeckStore) -> None:
        self._store = store

        async def buttons() -> dict[str, str]:
            return button_ids(self._store, pages_too=True)

        self.options = {"button": buttons}

    async def run(self, button: str, label: str) -> str:
        """The button's label now."""
        label = str(label if label is not None else "").strip()
        if not label:
            raise ValueError("the label is empty: a button needs a text")
        return self._store.set_label(str(button or "").strip(), label).label
