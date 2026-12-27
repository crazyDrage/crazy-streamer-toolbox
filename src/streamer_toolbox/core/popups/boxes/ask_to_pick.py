from collections.abc import AsyncIterator
from typing import Any

from streamer_toolbox.core.data.box_value import to_list
from streamer_toolbox.core.popups.boxes.popup_box import PopupBox
from streamer_toolbox.core.popups.pick_answer import CANCELLED, NO_ANSWER, PICKED


class AskToPick(PopupBox):
    """His 12-21: "I need a popup for selecting an item in a list ... output is the item" (a viewer to shout out).
    An empty list is asked too: the popup says it is empty, so a pressed button never seems to do nothing."""

    name = "pick"
    label = "Ask to pick from list"
    help = "Shows a list on every open toolbox screen, with a search; tap a name, then Pick to confirm. The first pick goes on through 'picked' and " \
           "'item' is what was picked. 'cancelled' if Cancel was pressed, 'no_answer' if nobody answers in time or " \
           "no toolbox screen is open"
    group = "Popups"
    ports = (PICKED, CANCELLED, NO_ANSWER)
    outputs = {"item": ""}
    flow_only = True
    labels = {"items": "List", "question": "Title"}
    hints = {"items": "What can be picked, e.g. the names from Get chatters",
             "question": "What the popup says at the top, e.g. Shout out who?",
             "seconds": "How long the popup stays open"}

    async def run(self, items: Any, question: str = "Pick one",
                  seconds: float = 60) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        answer = await self._confirm.pick(str(question), to_list(items), float(seconds))

        async def go() -> AsyncIterator[tuple[str, dict[str, Any]]]:
            yield answer.way, {"item": answer.item if answer.picked else ""}

        return go()
