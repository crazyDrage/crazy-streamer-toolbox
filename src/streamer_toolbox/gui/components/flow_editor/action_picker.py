from collections.abc import Awaitable, Callable

from nicegui import app, ui

from streamer_toolbox.core.actions.action_registry import PLUGINS, SERVICES, ActionRegistry
from streamer_toolbox.core.actions.box_filter_store import BoxFilterStore
from streamer_toolbox.core.actions.registered_action import RegisteredAction
from streamer_toolbox.core.testing.test_inventory import OWN_FLOWS
from streamer_toolbox.core.testing.test_view import TestView
from streamer_toolbox.gui.components.flow_editor.action_catalog import ActionCatalog
from streamer_toolbox.gui.components.flow_editor.fold_group import FoldGroup
from streamer_toolbox.gui.components.not_tested_mark import NotTestedMark

SwitchedOff = Callable[[], dict[str, str]]  # box category → name, for the connections and plugins that are off
More = Callable[[str], Awaitable[None]]  # adds the box picked while the window stays open


class ActionPicker:
    """The Add box window: a search on top, the categories on the left (on a phone: on top) with how many
    boxes each has, in three groups that open and close like the Flows page's folders (Utils, Services, Plugins;
    his round 63; which are closed is kept), and on the right the chosen category's boxes by sub group, each with
    its one line of help. Searching lists the matching boxes of every category; Enter takes the first one. With
    Keep open (his 12-12, where adding goes on: the flow editor) each box picked is added at once and the window
    stays. Show narrows all of it to one filter (the basic ones, and his own from Settings); the one picked stays
    for the next time. The boxes
    of programs that are switched off under Connections, and of plugins switched off under Plugins, are left
    out, with one line to show them anyway. So are the boxes his checks hide (TestView, Settings → What you
    see), with a line of their own. flow_only = False: without the boxes that only work inside a flow (the
    Live deck's buttons pick what they run here too, his round 63)."""

    def __init__(self, actions: ActionRegistry, exclude: str = "", filters: BoxFilterStore | None = None,
                 switched_off: SwitchedOff | None = None, view: TestView | None = None,
                 flow_only: bool = True, shown: frozenset[str] = frozenset()) -> None:
        self._actions = actions
        self._shown = shown  # boxes shown whatever Settings → What you see hides (a practice's boxes)
        self._flow_only = flow_only
        self._exclude = exclude  # the flow being edited, so it can't call itself
        self._filters = filters
        self._view = view
        self._show_unchecked = False
        has_boxes = {a.category for a in actions.all(include_flow_only=flow_only)}
        # category → the program's name (a connection without boxes, like Keyboard, isn't named)
        self._off = {c: name for c, name in (switched_off() if switched_off else {}).items() if c in has_boxes}
        self._show_off = False
        self._search = ""
        self._more: More | None = None
        self._use_filter(app.storage.general.get(FILTER_KEY, "") if filters else "")

    def _use_filter(self, name: str) -> None:
        box_filter = self._filters.get(name) if self._filters and name else None  # a deleted one: all boxes
        self._filter = box_filter.name if box_filter else ""
        hide = () if self._show_off else tuple(self._off)
        everything = ActionCatalog(self._actions, self._exclude, box_filter, hide, flow_only=self._flow_only)
        self._catalog = everything if self._view is None or self._show_unchecked else ActionCatalog(
            self._actions, self._exclude, box_filter, hide,
            lambda action: action.name in self._shown or self._view.shows_box(action), self._flow_only)
        self._unchecked = everything.count() - self._catalog.count()  # how many his checks hide
        self._category = next(iter(self._catalog.categories()), ("", "", 0))[0]

    async def pick(self, title: str = "Add a box", more: More | None = None) -> str | None:
        """Opens the window; the chosen action's name, or None. more: adds a box at once; given, the window has
        a Keep open switch, and while it is on each box picked goes to `more` and the window stays (None when it
        is closed then)."""
        self._more = more
        # on the page itself: adding a box redraws the part of the page the window was opened from (Keep open)
        with ui.context.client.layout, ui.dialog() as dialog, \
                ui.card().classes("w-[60rem] max-w-full h-[85vh] gap-2 p-3"):
            self._dialog = dialog
            with ui.row().classes("items-center w-full no-wrap gap-2"):
                ui.label(title).classes("text-lg font-semibold")
                if more is not None:
                    ui.switch("Keep open", value=app.storage.general.get(KEEP_OPEN, False),
                              on_change=lambda e: app.storage.general.update({KEEP_OPEN: bool(e.value)})) \
                        .props("dense").classes("shrink-0") \
                        .tooltip("Each box you pick is added and the window stays open for the next one")
                search = self._search_input = ui.input(placeholder="Search, e.g. scene, volume, hotkey, rats") \
                    .props("autofocus clearable dense outlined debounce=150").classes("flex-1")
                if self._filters:
                    shown = {"": ALL_BOXES} | {f.name: f.name for f in self._filters.all()}
                    ui.select(shown, value=self._filter, label="Show", on_change=lambda e: self._show(e.value)) \
                        .props("dense outlined options-dense").classes("w-44 shrink-0") \
                        .tooltip("Only the boxes of one filter. Make your own in Settings → Box filters")
                ui.button(icon="close", on_click=lambda: dialog.submit(None)).props("flat round dense")
            with ui.element("div").classes("flex flex-col sm:flex-row w-full flex-1 min-h-0 gap-3"):
                with ui.element("div").classes("flex flex-col flex-nowrap gap-1 overflow-auto shrink-0 max-h-[35vh] "
                                               "sm:w-52 sm:max-h-full pb-1 sm:pb-0 sm:pr-2 sm:border-r "
                                               "border-gray-500/30"):
                    self._categories()
                # max-h-full: the list scrolls inside the window (a q-scrollarea stayed short here)
                with ui.element("div").classes("flex-1 min-h-0 min-w-0 max-h-full overflow-y-auto"):
                    self._boxes()

            def searched(e) -> None:
                self._search = e.value or ""
                self._categories.refresh()
                self._boxes.refresh()

            search.on_value_change(searched)
            search.on("keydown.enter", self._take_first)
        result = await dialog
        dialog.delete()
        return result

    @ui.refreshable_method
    def _categories(self) -> None:
        counts = {title: len(items) for title, items in self._catalog.search(self._search)} if self._search \
            else None
        closed = app.storage.general.get(CLOSED_SECTIONS, [])
        for section, categories in self._catalog.sections():
            total = sum(count if counts is None else counts.get(title, 0) for _, title, count in categories)
            # open while searching, so every hit's category shows; else as he left it
            with ui.expansion(value=counts is not None or section not in closed,
                              on_value_change=lambda e, s=section: self._remember(s, e.value)) \
                    .props("dense switch-toggle-side").classes("w-full shrink-0") as fold:
                with fold.add_slot("header"), ui.row().classes("items-center no-wrap w-full gap-2"):
                    ui.icon(SECTION_ICONS.get(section, "build")).classes("text-primary text-xl")
                    ui.label(section).classes("font-semibold flex-1")
                    ui.label(str(total)).classes("text-xs opacity-60")
                for category, category_title, count in categories:
                    self._category_button(category, category_title,
                                          count if counts is None else counts.get(category_title, 0),
                                          counts is None and category == self._category, counts is not None)
        if self._off:
            names = ", ".join(self._off.values())
            with ui.column().classes("gap-0 pt-2 px-1 shrink-0"):
                ui.label(f"Switched off: {names}").classes("text-xs opacity-60")
                ui.button("Hide them" if self._show_off else "Show them anyway", on_click=self._toggle_off) \
                    .props("flat dense no-caps size=sm").classes("self-start")
        if self._unchecked or self._show_unchecked:
            with ui.column().classes("gap-0 pt-2 px-1 shrink-0"):
                ui.label("Shown anyway: what Settings → What you see hides" if self._show_unchecked else
                         f"{self._unchecked} boxes hidden: {self._view.why()}. Change it in Settings → What "
                         "you see").classes("text-xs opacity-60")
                ui.button("Hide them" if self._show_unchecked else "Show them anyway",
                          on_click=self._toggle_unchecked).props("flat dense no-caps size=sm").classes("self-start")

    def _category_button(self, category: str, title: str, shown: int, chosen: bool, searching: bool) -> None:
        # the chosen one is marked like the side list's page: a full colour block was read as a title (round 51)
        button = ui.button(on_click=lambda: self._choose(category)).props("no-caps dense flat") \
            .classes("shrink-0 justify-start w-full" + (" tb-chosen" if chosen else "")
                     + (" opacity-40" if searching and not shown else ""))
        with button, ui.row().classes("no-wrap items-center w-full gap-2 pl-6"):
            ui.label(title).classes("text-left flex-1 whitespace-nowrap")
            ui.label(str(shown)).classes("text-xs opacity-60")

    def _remember(self, section: str, opened: bool) -> None:
        if self._search:  # a search opens them all; that isn't how he left them
            return
        names = [n for n in app.storage.general.get(CLOSED_SECTIONS, []) if n != section]
        app.storage.general[CLOSED_SECTIONS] = names if opened else names + [section]

    @ui.refreshable_method
    def _boxes(self) -> None:
        if self._search:
            found = self._catalog.search(self._search)
            if not found:
                where = f" in {self._filter!r}. Show: {ALL_BOXES} looks everywhere" if self._filter else "."
                ui.label(f"No box matches {self._search!r}{where}").classes("opacity-70 p-2")
            for category_title, actions in found:
                with FoldGroup(category_title, len(actions)).body:
                    for action in actions:
                        self._box(action, group=True)
            return
        for group, actions in self._catalog.groups(self._category):
            # a category without sub groups is one plain list; a sub group has a heading that folds it
            with FoldGroup(group, len(actions)).body if group else ui.column().classes("w-full gap-0"):
                for action in actions:
                    self._box(action)

    def _box(self, action: RegisteredAction, group: bool = False) -> None:
        with ui.element("div").classes("w-full rounded px-2 py-1 cursor-pointer hover:bg-gray-500/15") \
                .on("click", lambda name=action.name: self._chosen(name)):
            with ui.row().classes("no-wrap items-baseline gap-2"):
                ui.label(action.title).classes("font-medium")
                if not action.is_tested and action.category != OWN_FLOWS:
                    NotTestedMark.build()
                if group and action.group:
                    ui.label(action.group).classes("text-xs opacity-50")
            ui.label(action.description or action.name).classes("text-xs opacity-70")

    def _toggle_off(self) -> None:
        self._show_off = not self._show_off
        self._use_filter(self._filter)
        self._categories.refresh()
        self._boxes.refresh()

    def _toggle_unchecked(self) -> None:
        self._show_unchecked = not self._show_unchecked
        self._use_filter(self._filter)
        self._categories.refresh()
        self._boxes.refresh()

    def _show(self, name: str) -> None:
        app.storage.general[FILTER_KEY] = name or ""
        self._use_filter(name or "")
        self._categories.refresh()
        self._boxes.refresh()

    def _choose(self, category: str) -> None:
        self._category = category
        if self._search:  # a category click while searching: show that category (emptying the search refreshes)
            self._search_input.set_value("")
            return
        self._categories.refresh()
        self._boxes.refresh()

    async def _take_first(self) -> None:
        found = self._catalog.search(self._search)
        if found:
            await self._chosen(found[0][1][0].name)

    async def _chosen(self, name: str) -> None:
        if self._more is None or not app.storage.general.get(KEEP_OPEN, False):
            self._dialog.submit(name)
            return
        await self._more(name)
        ui.notify(f"Added {self._actions.get(name).title}", type="positive", timeout=1200)


ALL_BOXES = "All boxes"
FILTER_KEY = "box_filter"  # app.storage.general: the filter last picked in the Add box window
KEEP_OPEN = "add_box_keep_open"  # app.storage.general: the Add box window stays open after adding (his 12-12)
CLOSED_SECTIONS = "add_box_closed_sections"  # app.storage.general: the groups he closed in the Add box window
SECTION_ICONS = {SERVICES: "hub", PLUGINS: "extension"}  # Utils: build
