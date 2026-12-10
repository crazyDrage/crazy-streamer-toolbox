from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.deck.boxes.button_values import button_ids, value_names
from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.interfaces.box import Box


class SetButtonValue(Box):
    """Writes one of a Live button's "Values it sends" (his 12-09: "a flow that has a `Values it sends` empty, the
    flow checks for that, and fill it out the first time it runs"). Only a field its box has (a flow's inputs): a
    value the box doesn't know would make every press fail."""

    name = "set_button_value"
    label = "Set button value"
    help = "Sets one of a Live button's \"Values it sends\": every press of it sends this from now on. Wire " \
           "Start · Manual's `id` into Button to set the button that started the flow"
    group = "Live"
    typed = ("value",)
    labels = {"button": "Button", "name": "Name", "value": "Value"}
    follows = {"name": "button"}  # the Name list: the fields of what the button runs
    hints = {"button": "The button's ID (in its window); Start · Manual's `id` is the one that was pressed",
             "name": "One of the fields of what the button runs (a flow's inputs)"}

    def __init__(self, store: DeckStore, actions: ActionRegistry) -> None:
        self._store = store
        self._actions = actions

        async def buttons() -> dict[str, str]:
            return button_ids(self._store)

        async def names(button: str = "") -> list[str]:
            return value_names(self._store, self._actions, button)

        self.options = {"button": buttons, "name": names}

    async def run(self, button: str, name: str, value: Any = "") -> dict[str, Any]:
        """The button's values it sends, now."""
        button, name = str(button or "").strip(), str(name or "").strip()
        found = self._store.load().button(button)
        if found is None:
            raise KeyError(f"the Live deck has no button with the ID {button!r}")
        fields = value_names(self._store, self._actions, button)
        if name not in fields:
            raise ValueError(f"button {button!r} sends no {name!r}; it has: {', '.join(fields) or 'nothing'}")
        return dict(self._store.set_value(button, name, value).params)
