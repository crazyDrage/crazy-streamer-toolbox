import asyncio
from typing import TYPE_CHECKING

from streamer_toolbox.connections.vtube_studio.vts_animation_player import LONGEST_MOVE, SETTLE
from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.connections.vts_connection import VtsConnection


class MoveModelNumbers(Box):
    name = "move_model"
    label = "Move model"
    help = "Moves the model to exact values (an empty one stays as it is, e.g. only x = only sideways), or with " \
           "\"from where it is\" on by that much from where it is now (x -0.2 = a bit to the left; empty = 0)"
    group = "Model position"
    labels = {"wait_until_done": "Wait until it's done"}
    hints = {"seconds": "VTube Studio takes 2 seconds at most for one move",
             "from_where_it_is": "On: the numbers are added to where the model is now",
             "wait_until_done": "On: the next boxes run when the move is over. Off: they run as soon as it starts"}

    def __init__(self, vts: "VtsConnection") -> None:
        self._vts = vts

    async def run(self, x: float | None = None, y: float | None = None, rotation: float | None = None,
                  size: float | None = None, seconds: float = 1.0, from_where_it_is: bool = False,
                  wait_until_done: bool = False) -> None:
        """One box for both ways (his round 60, A); Move model by stays for flows that have it. VTS answers when
        the move starts, not when it ends, so wait_until_done (his 12-21) waits the move's time here."""
        if to_bool(from_where_it_is):
            await self._vts.move_by(x or 0.0, y or 0.0, rotation or 0.0, size or 0.0, seconds)
        else:
            await self._vts.move_some(x, y, rotation, size, seconds)
        if to_bool(wait_until_done):
            await asyncio.sleep(min(max(float(seconds), 0.0), LONGEST_MOVE) + SETTLE)
