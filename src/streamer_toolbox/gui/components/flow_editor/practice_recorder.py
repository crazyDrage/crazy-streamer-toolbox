import logging
from collections.abc import Awaitable, Callable

from nicegui import ui

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.learn.flow_parts import FlowParts
from streamer_toolbox.core.learn.flow_rebuild import SAFE
from streamer_toolbox.core.learn.plan_step import PlanStep
from streamer_toolbox.core.learn.practice_book import PracticeBook
from streamer_toolbox.gui.components.sure_to_delete import sure_to_delete

log = logging.getLogger(__name__)
LOOK = 1.5  # seconds between two looks at the flow


class PracticeRecorder:
    """Recording a practice above the flow (his 11-29: "edit the flow, save the step, add more parts, save the
    step, ..."): what is new in the flow since the last step, ticked live; a title, a text and a tip for the
    step; Save as step. Finish makes the practice flow (it starts where the recording began) and opens it."""

    def __init__(self, book: PracticeBook, flow_name: str, read: Callable[[], Awaitable[Flow]],
                 save: Callable[[], Awaitable[bool]]) -> None:
        """read: the flow as it is in the editor now; save: saves it (False: it couldn't be)."""
        self._book = book
        self._flow_name = flow_name
        self._read = read
        self._save_flow = save
        self._new: list[str] = []
        self._texts: list[str] = []
        self._looking = False

    def build(self) -> None:
        with ui.expansion(value=True).classes("w-full tb-practice rounded-borders") \
                .props('dense header-class="text-negative"') as self._box:
            self._steps_saved()
            ui.label("New since the last step (what the learner builds in it):").classes("text-sm mt-1")
            self._new_parts()
            self._title = ui.input("Title of the step").props("dense outlined").classes("w-full")
            self._text = ui.textarea("What to do (Markdown; the parts are listed under it by themselves)") \
                .props("dense outlined autogrow").classes("w-full")
            self._hint = ui.input("Tip (optional, shown with a lightbulb)").props("dense outlined").classes("w-full")
            with ui.row().classes("items-center gap-2"):
                ui.button("Save as step", icon="add_task", on_click=self._save).props("no-caps unelevated")
                plan = self._book.recording(self._flow_name)
                safe = plan is not None and all(n.action.split(".")[0] in SAFE for n in plan.target.nodes)
                self._test_run = ui.checkbox("Test run as the last step", value=safe) \
                    .tooltip("Leave it off when the flow uses a program or your stream: the learner's Test run "
                             "would do it for real")
                ui.button("Finish", icon="flag", on_click=self._finish).props("no-caps outline") \
                    .tooltip("The practice is done: this flow is saved, the practice flow made and opened")
                ui.button("Stop recording", icon="close", on_click=self._stop).props("no-caps flat color=negative")
        self._head()
        ui.timer(LOOK, self._look)

    def _head(self) -> None:
        plan = self._book.recording(self._flow_name)
        count = len(plan.steps) if plan else 0
        self._box.props(f'icon=fiber_manual_record label="Recording a practice of this flow · {count} '
                        f'step{"" if count == 1 else "s"} saved"')

    @ui.refreshable_method
    def _steps_saved(self) -> None:
        plan = self._book.recording(self._flow_name)
        ui.label("Change the flow, then save what you did as a step; again for the next one. What the flow had "
                 "when the recording began is already there for the learner.").classes("text-xs opacity-70")
        for index, step in enumerate(plan.steps if plan else ()):
            ui.label(f"{index + 1}. {step.title} ({len(step.parts)} parts)").classes("text-sm")

    @ui.refreshable_method
    def _new_parts(self) -> None:
        if not self._texts:
            ui.label("Nothing yet: add a box, set a field or draw a wire.").classes("text-sm opacity-60")
        with ui.column().classes("gap-0"):
            for text in self._texts:
                with ui.row().classes("items-center no-wrap gap-1 text-sm"):
                    ui.icon("add_box").classes("text-base shrink-0 text-positive")
                    ui.markdown(text).classes("tb-practice-part")

    async def _look(self) -> None:
        if self._looking:
            return
        self._looking = True
        try:
            flow = await self._read()
        except Exception as e:  # the tab went away, or the canvas didn't answer in time: next look
            log.debug("recording %s: %s", self._flow_name, e)
            return
        finally:
            self._looking = False
        new = self._book.new_parts(flow)
        if new != self._new:
            parts = FlowParts(flow, self._book.names)
            self._new, self._texts = new, [parts.text(k) or k for k in new]
            self._new_parts.refresh()

    async def _save(self) -> None:
        flow = await self._read()
        if not self._book.new_parts(flow):
            ui.notify("Nothing new since the last step: change the flow first", type="warning")
            return
        title = self._title.value.strip() or f"Step {len(self._book.recording(self._flow_name).steps) + 1}"
        self._book.record_step(flow, PlanStep(title, self._text.value.strip(), (), self._hint.value.strip()))
        for field in (self._title, self._text, self._hint):
            field.value = ""
        self._new, self._texts = [], []
        self._new_parts.refresh()
        self._steps_saved.refresh()
        self._head()
        ui.notify(f"Saved step {title!r}", type="positive")

    async def _finish(self) -> None:
        flow = await self._read()
        if self._book.new_parts(flow):
            ui.notify("There are changes since the last step: save them as a step first (or take them out)",
                      type="warning")
            return
        if not await self._save_flow():  # the flow he built while recording is kept too
            return
        plan = self._book.recording(self._flow_name)
        name = self._book.finish_recording(flow, bool(self._test_run.value) and bool(plan and plan.target.nodes))
        ui.navigate.to(f"/flows/edit?flow={name}")

    async def _stop(self) -> None:
        if await sure_to_delete("Stop recording?", "The steps saved so far go. The flow stays as it is."):
            self._book.stop_recording(Flow(self._flow_name, ""))
            ui.navigate.to(f"/flows/edit?flow={self._flow_name}")
