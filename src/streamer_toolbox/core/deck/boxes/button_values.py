"""The lists of Set / Get button value: the buttons by ID, and the fields of what a button runs."""
from streamer_toolbox.core.actions.action_description import required_and_optional_params
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.deck.deck_button import GO_TO_PAGE
from streamer_toolbox.core.deck.deck_store import DeckStore


def button_ids(store: DeckStore, pages_too: bool = False) -> dict[str, str]:
    """ID → "ID · label" of every button that runs a box (pages_too: also the ones that go to a page)."""
    return {b.id: f"{b.id} · {b.label}" for b in store.load().buttons() if pages_too or b.action != GO_TO_PAGE}


def value_names(store: DeckStore, actions: ActionRegistry, button_id: str) -> list[str]:
    """The fields of what the button runs (a flow's inputs); empty when the button isn't known yet."""
    button = store.load().button(str(button_id or "").strip()) if "${" not in str(button_id) else None
    if button is None or button.action not in actions:
        return []
    return [p["name"] for p in required_and_optional_params(actions.get(button.action))]
