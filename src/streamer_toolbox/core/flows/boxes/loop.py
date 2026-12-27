import asyncio
from collections.abc import AsyncIterator

from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.flows.box_signals import NEXT, ON_ALREADY_RUNNING, ONE
from streamer_toolbox.core.interfaces.box import Box

SHORTEST_PAUSE = 0.05  # between rounds: a round of quick boxes can't take the toolbox over


class Loop(Box):
    name = "loop"
    label = "Loop until stopped"
    help = "Runs what's wired to 'each' again and again, one round after the other, until a wire reaches its " \
           "'stop' dot (e.g. the same button pressed again, through a flow input start / stop). Then 'stopped' " \
           "goes on. A second start while it loops does nothing, or runs a loop of its own alongside (Started again " \
           "while it loops). A wire into 'switch' stops it if it loops, else starts it (one button for on and off). Its orange dot 'round' counts the rounds: 1, 2, 3, ... A wire into 'next' starts the next round while this one goes on (after the pause)"
    group = "Repeat"
    ports = ("each", "stopped")
    flow_only = True
    entries = ("stop", "switch", NEXT)  # next: his 12-09, like For each's
    toggles = ("switch",)
    labels = {"pause": "Pause between rounds (s)", "if_already_looping": "Started again while it loops",
              "steady": "Steady beat (for timers)"}
    options = {"if_already_looping": fixed_choices(ON_ALREADY_RUNNING)}
    alongside = "if_already_looping"
    outputs = {"round": "number"}
    hints = {"rounds": "0 = until stopped; else stop after this many rounds",
             "pause": "Waits this long after each round. A stop ends the loop after the round that's running. The "
                      "flow must Run alongside (top of the page), so the stop can get in",
             "steady": "On: a round starts every Pause seconds, however long the round itself takes, so a timer "
                       "doesn't fall behind (1 s pause = exactly one round a second). Off: waits Pause after each "
                       "round ends, so the round's own time comes on top",
             "if_already_looping": "Only one: a start of the flow that reaches the Loop while it loops stops there "
                                   "(a timer that only gets longer). Another one alongside: each start loops on "
                                   "its own (each redeem throws its own items); a stop from a run stops its own "
                                   "loop, from a run without one every loop"}

    async def run(self, rounds: int = 0, pause: float = 0.0, if_already_looping: str = ONE,
                  steady: bool = False) -> AsyncIterator[str | tuple[str, dict[str, int]]]:
        """Hands the runner one round at a time until its stop or switch dot gets a wire (or the rounds are
        done). Steady (his 12-22: "how do you calculate the time between loops? ... will get out of sync"): the
        rounds keep to a beat of Pause seconds counted from the first round, so a round's own time doesn't add up;
        a round more than a whole beat late starts the beat again after it, instead of a rush of rounds to catch up."""
        rounds, pause = int(rounds or 0), max(float(pause or 0), SHORTEST_PAUSE)
        signals = self.signals()  # None on its own (Test box): then it only counts rounds
        clock = asyncio.get_running_loop().time

        async def go() -> AsyncIterator[str | tuple[str, dict[str, int]]]:
            done = 0
            beat = clock()  # when the next round is due, with steady
            while not (signals and signals.has("stop", "switch")):
                yield "each", {"round": done + 1}  # the round's number, its orange dot while the round runs
                done += 1
                if 0 < rounds <= done:
                    break
                wait = pause
                if steady:
                    beat += pause
                    wait = beat - clock()
                    if wait < -pause:  # more than a whole beat behind: the beat starts again from here
                        wait = SHORTEST_PAUSE
                        beat = clock() + wait
                    wait = max(wait, 0)  # a little late: the next round at once, the beat stays
                if signals:
                    await signals.wait_for(wait, "stop", "switch")
                else:
                    await asyncio.sleep(wait)
            yield "stopped"

        return go()
