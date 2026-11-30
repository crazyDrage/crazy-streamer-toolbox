from dataclasses import replace

from nicegui import ui

from streamer_toolbox.core.learn.plan_step import PlanStep
from streamer_toolbox.core.learn.practice_book import PracticeBook


class PracticeStepEditor:
    """Edit a practice's steps by hand (his 11-29: "go to a step and edit parts"): each step's title, text and
    tip; its parts moved to the step before or after, or taken out (then the learner doesn't have to do them);
    steps moved, added, deleted (their parts go to the step before). Parts no step has are listed at the end,
    to put into the last step. Save keeps the plan; the practice shows the new steps when the page opens again."""

    def __init__(self, book: PracticeBook, name: str) -> None:
        self._book = book
        self._name = name

    def open(self) -> None:
        plan = self._book.plan(self._name)
        parts = self._book.parts(self._name)
        if plan is None or parts is None:
            ui.notify("This practice can't be edited here", type="warning")
            return
        self._plan = plan
        self._texts = {key: parts.text(key) for key in parts.keys()}
        self._steps = [{"title": s.title, "text": s.text, "hint": s.hint,
                        "parts": [k for k in s.parts if self._texts.get(k)]} for s in plan.steps]
        self._test_run = plan.test_run
        with ui.dialog() as self._dialog, ui.card().classes("w-[760px] max-w-[95vw] gap-2"):
            ui.label(f"Steps of the practice {plan.target.label!r}").classes("text-lg font-semibold")
            ui.label("Move a part with the arrows to the step before or after, or take it out. Save, and the "
                     "practice shows the new steps.").classes("text-xs opacity-70")
            with ui.scroll_area().classes("w-full h-[65vh]"):
                self._view()
            with ui.row().classes("items-center gap-2 w-full"):
                ui.checkbox("Test run as a step at the end", value=self._test_run,
                            on_change=lambda e: setattr(self, "_test_run", e.value)) \
                    .tooltip("Leave it off when the flow uses a program or your stream: the learner's Test run "
                             "would do it for real")
                ui.space()
                ui.button("Cancel", on_click=self._dialog.close).props("flat no-caps")
                ui.button("Save", icon="save", on_click=self._save).props("unelevated no-caps")
        self._dialog.open()

    @ui.refreshable_method
    def _view(self) -> None:
        steps = self._steps
        for index, step in enumerate(steps):
            with ui.card().classes("w-full gap-1").props("flat bordered"):
                with ui.row().classes("items-center no-wrap gap-1 w-full"):
                    ui.label(f"{index + 1}.").classes("font-semibold")
                    ui.input("Title", value=step["title"], on_change=lambda e, s=step: s.__setitem__("title", e.value)) \
                        .props("dense").classes("flex-1")
                    self._icon("arrow_upward", "Move the step up", index > 0, lambda i=index: self._swap(i - 1))
                    self._icon("arrow_downward", "Move the step down", index < len(steps) - 1,
                               lambda i=index: self._swap(i))
                    self._icon("add", "A new empty step after this one", True, lambda i=index: self._add(i + 1))
                    self._icon("delete", "Delete the step (its parts go to the step before)", True,
                               lambda i=index: self._delete(i))
                ui.textarea("What to do (Markdown)", value=step["text"],
                            on_change=lambda e, s=step: s.__setitem__("text", e.value)) \
                    .props("dense autogrow").classes("w-full")
                ui.input("Tip (optional)", value=step["hint"], on_change=lambda e, s=step: s.__setitem__("hint", e.value)) \
                    .props("dense").classes("w-full")
                if not step["parts"]:
                    ui.label("No parts: the step is done as soon as the one before is (a step that only explains).") \
                        .classes("text-xs opacity-60")
                for key in step["parts"]:
                    with ui.row().classes("items-center no-wrap gap-1 w-full text-sm"):
                        ui.markdown(self._texts[key]).classes("tb-practice-part flex-1")
                        self._icon("arrow_upward", "To the step before", index > 0,
                                   lambda k=key, i=index: self._move(k, i, i - 1))
                        self._icon("arrow_downward", "To the step after", index < len(steps) - 1,
                                   lambda k=key, i=index: self._move(k, i, i + 1))
                        self._icon("close", "Take it out: the learner doesn't have to do it", True,
                                   lambda k=key, i=index: self._move(k, i, None))
        if not steps:
            ui.button("Add a step", icon="add", on_click=lambda: self._add(0)).props("flat no-caps")
        unused = [k for k in self._texts if not any(k in s["parts"] for s in steps)]
        if unused:
            ui.label("In the flow, but in no step:").classes("text-sm font-semibold mt-2")
            for key in unused:
                with ui.row().classes("items-center no-wrap gap-1 w-full text-sm"):
                    ui.markdown(self._texts[key]).classes("tb-practice-part flex-1 opacity-70")
                    self._icon("playlist_add", "Into the last step", bool(steps), lambda k=key: self._move(k, None, -1))

    @staticmethod
    def _icon(icon: str, tip: str, enabled: bool, action) -> None:
        button = ui.button(icon=icon, on_click=action).props("flat round dense size=sm").tooltip(tip)
        if not enabled:
            button.disable()

    def _move(self, key: str, source: int | None, target: int | None) -> None:
        if source is not None:
            self._steps[source]["parts"].remove(key)
        if target is not None:
            self._steps[target]["parts"].append(key)
        self._view.refresh()

    def _swap(self, index: int) -> None:
        self._steps[index], self._steps[index + 1] = self._steps[index + 1], self._steps[index]
        self._view.refresh()

    def _add(self, index: int) -> None:
        self._steps.insert(index, {"title": "New step", "text": "", "hint": "", "parts": []})
        self._view.refresh()

    def _delete(self, index: int) -> None:
        gone = self._steps.pop(index)
        if self._steps:
            self._steps[max(index - 1, 0)]["parts"] += gone["parts"]
        self._view.refresh()

    def _save(self) -> None:
        steps = tuple(PlanStep(s["title"].strip() or f"Step {i + 1}", s["text"].strip(), tuple(s["parts"]),
                               s["hint"].strip()) for i, s in enumerate(self._steps))
        self._book.save_plan(self._name, replace(self._plan, steps=steps, test_run=bool(self._test_run)))
        self._dialog.close()
        ui.navigate.to(f"/flows/edit?flow={self._name}")
