from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.deck.boxes.button_values import button_ids, value_names
from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.interfaces.box import Box


class GetButtonValue(Box):
    """Reads one of a Live button's "Values it sends" (his 12-09); a flow checks with it whether a value is set
    yet, and fills it in with Set button value."""

    name = "get_button_value"
    label = "Get button value"
    help = "Gives one of a Live button's \"Values it sends\" as it is now; Default when it sends nothing for it. " \
           "It needs no run wire. Wire Start · Manual's `id` into Button to read the button that started " \
           "the flow"
    group = "Live"
    data_only = True
    typed = ("default",)
    labels = {"button": "Button", "name": "Name", "default": "Default"}
    follows = {"name": "button"}
    hints = {"button": "The button's ID (in its window); Start · Manual's `id` is the one that was pressed",
             "name": "One of the fields of what the button runs (a flow's inputs)",
             "default": "Given when the button sends nothing (or nothing yet) for Name"}

    def __init__(self, store: DeckStore, actions: ActionRegistry) -> None:
        self._store = store
        self._actions = actions

        async def buttons() -> dict[str, str]:
            return button_ids(self._store)

        async def names(button: str = "") -> list[str]:
            return value_names(self._store, self._actions, button)

        self.options = {"button": buttons, "name": names}

    async def run(self, button: str, name: str, default: Any = "") -> Any:
        button, name = str(button or "").strip(), str(name or "").strip()
        found = self._store.load().button(button)
        if found is None:
            raise KeyError(f"the Live deck has no button with the ID {button!r}")
        return found.params.get(name, default)
