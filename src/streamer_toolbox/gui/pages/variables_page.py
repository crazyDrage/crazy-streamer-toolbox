import json
from typing import Any
from urllib.parse import quote

from nicegui import ui

from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.variables.boxes.variable_box import NO_GROUP
from streamer_toolbox.core.variables.variable_store import VariableStore

NO_GROUP_SHOW = "_no_group"  # the ungrouped variables' part (NO_GROUP) in the side list's ?show=


class VariablesPage:
    """Every variable with its value: add, change, rename (the flows that use it are changed too), delete. Values
    update by themselves when a flow sets them. Variables in a group (his 12-07, Set variable's Group) fold under
    it; a group's variables can be deleted at once."""

    def __init__(self, variables: VariableStore, flows: FlowLibrary) -> None:
        self._variables = variables
        self._flows = flows
        self._open: set[str] = {NO_GROUP_SHOW}  # the parts he unfolded (stay so while the toolbox runs)

    def side_items(self) -> list[tuple[str, str, str]]:
        """The side list of the Variables area (his 12-07: "add the side tab (left) like in flows"): a row per
        group, "No group" last; each shows only that part. No row per variable: generated names can be hundreds."""
        groups = self._variables.groups
        names = self._variables.names()
        items = [(group, f"/variables?show={quote(group, safe='')}", "folder") for group in groups.names()
                 if any(groups.of(n) == group for n in names)]
        if any(not groups.of(n) for n in names):
            items.append((NO_GROUP, f"/variables?show={NO_GROUP_SHOW}", "folder_off"))
        return items

    def _fold(self, group: str, is_open: bool) -> None:
        (self._open.add if is_open else self._open.discard)(group)

    def _row(self, windows: ui.element, name: str, value: Any) -> None:
        with ui.card().classes("w-full p-3"):
            # wraps on a phone: name, value and the buttons each get a line of their own there
            with ui.row().classes("items-start gap-3 w-full"):
                with ui.column().classes("gap-0 min-w-[10rem] flex-1"):
                    ui.label(name).classes("font-semibold break-all")
                    called = self._variables.text_names.of(name)
                    if called:
                        ui.label(f"[{called}] in texts").classes("text-xs text-primary") \
                            .tooltip("Its name in texts: widgets and Build text show its value there")
                    ui.label(_type(value)).classes("text-xs opacity-60")
                ui.code(json.dumps(value, indent=1, ensure_ascii=False), language="json") \
                    .classes("flex-[2] min-w-[12rem] text-xs")
                with ui.row().classes("no-wrap gap-1"):
                    ui.button(icon="edit", on_click=lambda n=name, v=value: self._edit(windows, n, v)) \
                        .props("flat round dense").tooltip("Change")
                    ui.button(icon="drive_file_rename_outline", on_click=lambda n=name: self._rename(windows, n)) \
                        .props("flat round dense").tooltip("Rename")
                    ui.button(icon="drive_file_move", on_click=lambda n=name: self._move(windows, n)) \
                        .props("flat round dense").tooltip("Move to group")
                    # not content_copy: that is the value box's own "copy the text" button
                    ui.button(icon="control_point_duplicate", on_click=lambda n=name: self._duplicate(windows, n)) \
                        .props("flat round dense").tooltip("Duplicate")
                    ui.button(icon="delete", on_click=lambda n=name: self._delete(n)) \
                        .props("flat round dense").tooltip("Delete")

    async def _delete_group(self, windows: ui.element, group: str) -> None:
        names = self._variables.groups.members(group)
        with windows, ui.dialog() as dialog, ui.card().classes("w-[28rem] max-w-full gap-4"):
            ui.label(f"Delete the {len(names)} variables in {group}?").classes("text-lg font-semibold")
            ui.label(", ".join(names[:12]) + (f" and {len(names) - 12} more" if len(names) > 12 else "")) \
                .classes("text-sm break-all opacity-80")
            ui.label("Their values are gone after this. Flows that read them get their default.").classes("text-sm")
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("no-caps flat")
                ui.button("Delete all", icon="delete_sweep", on_click=lambda: dialog.submit(True)) \
                    .props("no-caps unelevated color=negative")
        sure = await dialog
        dialog.delete()
        if sure:
            for name in names:
                self._variables.delete(name)
            self._open.discard(group)
            ui.notify(f"{len(names)} variables of {group} deleted")

    def build(self) -> None:
        ui.label("Flows save values here (\"Save result in variable\" or the Set variable box) and read them back "
                 "in any box field (source: Variable). They're kept in a file, so they survive a restart.") \
            .classes("text-sm opacity-80")
        with ui.row().classes("items-center gap-2"):
            ui.button("New variable", icon="add", on_click=lambda: self._edit(windows, "", "")).props("no-caps unelevated")
            search = ui.input(placeholder="Search").props("dense clearable").classes("w-60")
        # windows are made in here, not in the table: it is drawn again whenever a variable changes (on stream
        # that can be every second), and a window made inside it would close (his 11-25)
        windows = ui.element("div")
        shown = {"values": None}
        part = ui.context.client.request.query_params.get("show", "")  # "" = every part

        @ui.refreshable
        def table() -> None:
            values = self._variables.all()
            groups = self._variables.groups
            shown["values"] = (values, {name: groups.of(name) for name in values})
            shown["names"] = self._variables.text_names.all()
            wanted = (search.value or "").casefold()
            rows = [(name, value) for name, value in values.items()
                    if wanted in name.casefold() or wanted in json.dumps(value).casefold()
                    or wanted and wanted in groups.of(name).casefold()
                    or wanted and wanted in self._variables.text_names.of(name).casefold()]
            if not rows:
                ui.label("No variables yet." if not values else "Nothing matches.").classes("opacity-70")
            with ui.column().classes("w-full gap-2"):
                # his 12-07: a group per kind of generated name, and the ones without a group in a part of their
                # own ("a drop down to hide ungrouped variables"); each folds and stays as he left it. The side
                # list (side_items) shows one part only
                loose = [(n, v) for n, v in rows if not groups.of(n)]
                if loose and part in ("", NO_GROUP_SHOW):
                    with ui.expansion(f"{NO_GROUP} ({len(loose)})", icon="folder_off",
                                      value=part == NO_GROUP_SHOW or NO_GROUP_SHOW in self._open,
                                      on_value_change=lambda e: self._fold(NO_GROUP_SHOW, e.value)) \
                            .classes("w-full").props("dense header-class=font-semibold"):
                        for name, value in loose:
                            self._row(windows, name, value)
                for group in groups.names():
                    inside = [(n, v) for n, v in rows if groups.of(n) == group]
                    if not inside or part not in ("", group):
                        continue
                    with ui.expansion(f"{group} ({len(inside)})", icon="folder",
                                      value=part == group or group in self._open,
                                      on_value_change=lambda e, g=group: self._fold(g, e.value)) \
                            .classes("w-full").props("dense header-class=font-semibold"):
                        ui.button(f"Delete all {len(groups.members(group))} in {group}", icon="delete_sweep",
                                  on_click=lambda g=group: self._delete_group(windows, g)) \
                            .props("no-caps flat dense color=negative")
                        for name, value in inside:
                            self._row(windows, name, value)

        table()
        search.on_value_change(table.refresh)

        def refresh_if_changed() -> None:
            values = self._variables.all()
            if shown["values"] != (values, {name: self._variables.groups.of(name) for name in values}) \
                    or shown.get("names") != self._variables.text_names.all():
                table.refresh()

        ui.timer(1.0, refresh_if_changed)

    async def _edit(self, windows: ui.element, name: str, value: Any) -> None:
        with windows, ui.dialog() as dialog, ui.card().classes("w-[32rem] max-w-full gap-3"):
            ui.label("Change variable" if name else "New variable").classes("text-lg font-semibold")
            name_input = ui.input("Name", value=name).classes("w-full").props("autofocus" if not name else "")
            group_input = ui.input("Group (empty = none)", value=self._variables.groups.of(name),
                                   autocomplete=self._variables.groups.names()).classes("w-full")
            text_name = ui.input("Name in texts (empty = none)", value=self._variables.text_names.of(name)) \
                .classes("w-full")
            ui.label("E.g. Sub points: a widget's text or Build text shows the value at [Sub points] or "
                     "{Sub points}. Each name belongs to one variable.").classes("text-xs opacity-60 -mt-2")
            text = value if isinstance(value, str) else json.dumps(value, indent=1, ensure_ascii=False)
            value_input = ui.textarea("Value", value=text).props("autogrow").classes("w-full font-mono")
            ui.label("Text, a number, true/false, or JSON like {\"x\": 0.5, \"y\": -1}").classes("text-xs opacity-60")
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("no-caps flat")
                ui.button("Save", icon="save", on_click=lambda: dialog.submit((name_input.value.strip(),
                                                                                 value_input.value,
                                                                                 group_input.value or "",
                                                                                 text_name.value or ""))) \
                    .props("no-caps unelevated")
        result = await dialog
        dialog.delete()
        if not result:
            return
        new_name, raw, group, called = result
        owner = self._variables.text_names.variable(called)
        if owner and owner not in (name, new_name):
            ui.notify(f"{owner} is already called {called!r} in texts: pick another name", type="warning")
            return
        if not name and new_name in self._variables.names():
            ui.notify(f"There already is a variable {new_name}: pick another name or change that one",
                      type="warning")
            return
        renamed = bool(name) and new_name != name
        try:
            if renamed:
                self._variables.rename(name, new_name)
            self._variables.set(new_name, _parse(raw))
        except Exception as e:
            ui.notify(f"Not saved: {e}", type="negative")
            return
        self._variables.groups.put(new_name, group)
        try:
            self._variables.text_names.put(new_name, called)
        except ValueError as e:
            ui.notify(f"Saved, but not its name in texts: {e}", type="warning")
        if renamed:
            self._tell_renamed(name, new_name)
            return
        ui.notify(f"{new_name} saved", type="positive")

    async def _rename(self, windows: ui.element, name: str) -> None:
        new_name = await self._ask(windows, f"Rename {name}", "New name", name,
                                   "The flows that use it are changed too.")
        if new_name is None or new_name == name:
            return
        try:
            self._variables.rename(name, new_name)
        except (KeyError, ValueError) as e:
            ui.notify(f"Not renamed: {e}", type="warning")
            return
        self._tell_renamed(name, new_name)

    async def _move(self, windows: ui.element, name: str) -> None:
        groups = self._variables.groups
        group = await self._ask(windows, f"Move {name} to a group", "Group (empty = No group)", groups.of(name),
                                "Pick a group or type a new one.", groups.names())
        if group is None:
            return
        group = "" if group == NO_GROUP else group
        if group == groups.of(name):
            return
        groups.put(name, group)
        ui.notify(f"{name} is now in {group or NO_GROUP}", type="positive")

    async def _duplicate(self, windows: ui.element, name: str) -> None:
        names = set(self._variables.names())
        free, n = f"{name}_copy", 2
        while free in names:
            free, n = f"{name}_copy_{n}", n + 1
        new_name = await self._ask(windows, f"Duplicate {name}", "Name of the copy", free,
                                   "Same value, same group. Flows keep using the first one.")
        if not new_name:
            return
        try:
            self._variables.copy(name, new_name)
        except (KeyError, ValueError) as e:
            ui.notify(f"Not copied: {e}", type="warning")
            return
        ui.notify(f"{new_name} made", type="positive")

    @staticmethod
    async def _ask(windows: ui.element, title: str, label: str, value: str, hint: str,
                   autocomplete: list[str] | None = None) -> str | None:
        """A small window with one field: what was typed (trimmed), or None for Cancel."""
        with windows, ui.dialog() as dialog, ui.card().classes("w-[28rem] max-w-full gap-3"):
            ui.label(title).classes("text-lg font-semibold break-all")
            field = ui.input(label, value=value, autocomplete=autocomplete).classes("w-full").props("autofocus")
            ui.label(hint).classes("text-xs opacity-60")
            field.on("keydown.enter", lambda: dialog.submit((field.value or "").strip()))
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("no-caps flat")
                ui.button("OK", icon="check", on_click=lambda: dialog.submit((field.value or "").strip())) \
                    .props("no-caps unelevated")
        answer = await dialog
        dialog.delete()
        return answer

    def _tell_renamed(self, old: str, new: str) -> None:
        changed = self._flows.rename_variable(old, new)
        ui.notify(f"Renamed to {new}" + (f"; changed in: {', '.join(changed)}" if changed else "; no flow used it"),
                  type="positive", multi_line=True)

    def _delete(self, name: str) -> None:
        self._variables.delete(name)
        ui.notify(f"{name} deleted")


def _parse(raw: str) -> Any:
    """JSON if it reads as JSON (numbers, true/false, objects), else the text itself."""
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return raw


def _type(value: Any) -> str:
    if isinstance(value, bool):
        return "true/false"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, dict):
        return "object: " + ", ".join(value)
    if isinstance(value, list):
        return f"list of {len(value)}"
    return "text"
