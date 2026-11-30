import logging
from collections.abc import Awaitable, Callable

from nicegui import ui

from streamer_toolbox.core.learn.practice import Practice
from streamer_toolbox.core.learn.practice_state import PracticeState

log = logging.getLogger(__name__)
LOOK = 1.5  # seconds between two looks at the flow


class PracticeGuide:
    """The steps of a practice above the flow (his 11-29: "a tutorial where people can try around and find out,
    in a guided way"): done ones ticked, the first one not done open with what to do and, when a usual mistake is
    found, what is wrong. It looks at the flow as it is in the editor every LOOK seconds (`read`), so a step
    ticks itself off while it gets built, saved or not."""

    def __init__(self, practice: Practice, read: Callable[[], Awaitable[PracticeState]],
                 again: Callable[[], Awaitable[None]] | None = None,
                 edit: Callable[[], None] | None = None) -> None:
        """again: Start over (the practice flow made empty again); edit: Edit steps (a practice made from a
        flow); None: no such button."""
        self._practice = practice
        self._steps = practice.steps()
        self._read = read
        self._again = again
        self._edit = edit
        self._state: PracticeState | None = None
        self._picked: int | None = None  # a step he clicked to look at (None: the first one not done)
        self._done = [False] * len(self._steps)
        self._wrong = ""
        self._parts: list[tuple[str, bool]] = []
        self._looking = False

    def build(self) -> None:
        with ui.expansion(value=True).classes("w-full tb-practice rounded-borders") \
                .props('dense header-class="text-primary"') as self._box:
            self._view()
        self._title()
        ui.timer(LOOK, self._look)

    async def _look(self) -> None:
        if self._looking:  # a slow canvas: don't stack looks
            return
        self._looking = True
        try:
            state = await self._read()
        except Exception as e:  # the tab went away, or the canvas didn't answer in time: next look
            log.debug("practice %s: %s", self._practice.name, e)
            return
        finally:
            self._looking = False
        self._state = state
        done = [step.done(state) for step in self._steps]
        step = self._current(done)
        wrong = self._steps[step].wrong(state) if step is not None else ""
        parts = self._steps[step].parts(state) if step is not None else []
        if (done, wrong, parts) != (self._done, self._wrong, self._parts):
            self._done, self._wrong, self._parts = done, wrong, parts
            self._title()
            self._view.refresh()
        elif self._picked is not None:  # the step looked at: its ticks follow too
            self._view.refresh()

    @staticmethod
    def _current(done: list[bool]) -> int | None:
        return next((i for i, d in enumerate(done) if not d), None)

    def _title(self) -> None:
        count = sum(self._done)
        self._box.props(f'icon=school label="Practice: {self._practice.title} · {count} of {len(self._steps)} '
                        f'done"')

    @ui.refreshable_method
    def _view(self) -> None:
        """One small mark per step (title on hover; a click shows that step), then the step in full: the canvas
        stays in sight."""
        current = self._current(self._done)
        shown = self._picked if self._picked is not None else current
        with ui.row().classes("items-center gap-1 w-full"):
            for index, (step, done) in enumerate(zip(self._steps, self._done)):
                icon, look = (("check_circle", "text-positive") if done else
                              ("radio_button_checked", "text-primary") if index == current else
                              ("radio_button_unchecked", "opacity-40"))
                ring = " rounded-full ring-2 ring-primary" if index == self._picked else ""
                ui.icon(icon).classes(f"text-xl cursor-pointer {look}{ring}") \
                    .tooltip(f"{index + 1}. {step.title}").on("click", lambda i=index: self._pick(i))
            ui.space()
            if self._edit is not None:
                ui.button("Edit steps", icon="edit", on_click=self._edit).props("flat dense no-caps size=sm") \
                    .tooltip("Change the steps: their texts, which parts they have, their order")
            if self._again is not None:
                ui.button("Start over", icon="restart_alt", on_click=self._again).props("flat dense no-caps size=sm") \
                    .tooltip("Makes the practice flow new again")
        if shown is None:
            ui.markdown(self._practice.done).classes("text-sm")
            return
        step = self._steps[shown]
        with ui.row().classes("items-center gap-2"):
            ui.label(f"Step {shown + 1}: {step.title}").classes("font-semibold")
            if self._picked is not None and self._picked != current:
                ui.button("Back to the open step", icon="undo", on_click=lambda: self._pick(None)) \
                    .props("flat dense no-caps size=sm")
        if step.text:
            ui.markdown(step.text).classes("text-sm")
        parts = self._parts if shown == current else (step.parts(self._state) if self._state else [])
        with ui.column().classes("gap-0"):
            for text, done in parts:  # the step's to-do list (a practice made from a flow)
                with ui.row().classes("items-center no-wrap gap-1 text-sm"):
                    ui.icon("check_box" if done else "check_box_outline_blank") \
                        .classes(f"text-base shrink-0 {'text-positive' if done else 'opacity-60'}")
                    ui.markdown(text).classes("tb-practice-part")
        if self._wrong and shown == current:
            with ui.row().classes("items-start no-wrap gap-1 text-warning text-sm"):
                ui.icon("lightbulb").classes("text-base shrink-0 mt-[2px]")
                ui.label(self._wrong)

    def _pick(self, index: int | None) -> None:
        self._picked = None if index == self._current(self._done) else index
        self._view.refresh()
