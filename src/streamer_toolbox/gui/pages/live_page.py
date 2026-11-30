from collections.abc import Callable

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.deck.deck_images import DeckImages
from streamer_toolbox.core.deck.deck_pager import DeckPager
from streamer_toolbox.core.deck.deck_presses import DeckPresses
from streamer_toolbox.core.deck.deck_states import DeckStates
from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.gui.components.flow_editor.action_picker import ActionPicker
from streamer_toolbox.gui.components.live_deck.live_deck_view import LiveDeckView
from streamer_toolbox.gui.components.live_deck.live_exchange import LiveExchange
from streamer_toolbox.gui.services.activity_log import ActivityLog


class LivePage:
    """What he uses while streaming: the deck (pages of buttons he placed himself, like a SAMMI deck) and
    nothing else (his answer of 2026-10-14: "Recent" and the plugins' cards went; a plugin's cards are under
    Plugins → that plugin)."""

    def __init__(self, actions: ActionRegistry, activity: ActivityLog, deck: DeckStore, states: DeckStates,
                 pager: DeckPager, flows: FlowLibrary, images: DeckImages, picker: Callable[[], ActionPicker],
                 exchange: LiveExchange | None = None) -> None:
        self._exchange = exchange  # Export / Import of a page or a button (his round 98)
        self._actions = actions
        self._activity = activity
        self._deck = deck
        self._states = states
        self._pager = pager
        self._flows = flows
        self._images = images
        self._picker = picker  # the Add box window, for what a button runs
        self._presses = DeckPresses()  # one for every open Live page: a busy button is busy on all of them

    def build(self) -> None:
        LiveDeckView(self._deck, self._states, self._pager, self._actions, self._flows, self._activity,
                     self._images, self._picker, exchange=self._exchange, presses=self._presses).build()

    def side_items(self) -> list[tuple[str, str, str]]:
        """The side list of Live: its deck pages (his round 63: like the Flows tab, the pages on the left)."""
        return [(page.name, LiveDeckView.address(page.name), "grid_view") for page in self._deck.load().pages]

    def build_bare(self) -> None:
        """/live/buttons: the deck on its own, without the toolbox around it (his round 63; for a tablet)."""
        LiveDeckView(self._deck, self._states, self._pager, self._actions, self._flows, self._activity,
                     self._images, self._picker,
                     bare=True, presses=self._presses).build()
