from collections.abc import Coroutine
from dataclasses import replace
from typing import Any

from nicegui import app, ui

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem
from streamer_toolbox.connections.twitch.twitch_full import TwitchFull
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_trigger import FlowTrigger
from streamer_toolbox.core.flows.start_boxes import new_flow, with_trigger
from streamer_toolbox.core.interfaces.local_redeems import LocalRedeems
from streamer_toolbox.gui.components.twitch_tool.make_room_dialog import MakeRoomDialog
from streamer_toolbox.gui.components.twitch_tool.move_redeem_dialog import MoveRedeemDialog
from streamer_toolbox.gui.components.twitch_tool.redeem_dialog import RedeemDialog

REDEEM = "twitch.redeem"
FOLDER = "Redeems"  # where Make a flow puts new flows
ALL = ""
NO_GROUP = "__none__"
SORT = "redeems_table_sort"  # app.storage.general: {"sortBy", "descending"}
WAITING = "Redeems still waiting in the queue get their points back."

COLUMNS = [
    {"name": "title", "label": "Redeem", "field": "title", "sortable": True, "align": "left"},
    {"name": "cost", "label": "Cost", "field": "cost", "sortable": True, "align": "right"},
    {"name": "group", "label": "Group", "field": "group", "sortable": True, "align": "left"},
    {"name": "twitch", "label": "On Twitch", "field": "on_twitch", "sortable": True, "align": "center"},
    {"name": "state", "label": "State", "field": "state", "sortable": True, "align": "left"},
    {"name": "flows", "label": "Flows", "field": "flow_count", "sortable": True, "align": "left"},
    {"name": "made", "label": "Made by", "field": "made", "sortable": True, "align": "left"},
    {"name": "actions", "label": "", "field": "id", "align": "right"},
]

TITLE = r"""
<q-td :props="props">
  <div class="row items-center no-wrap" style="gap:8px">
    <div class="rounded-borders flex flex-center"
         :style="{background: props.row.color, width: '28px', height: '28px', minWidth: '28px'}">
      <img v-if="props.row.image" :src="props.row.image" style="width:22px;height:22px">
    </div>
    <div>
      <div class="text-weight-medium">{{ props.row.title }}</div>
      <div class="text-caption" style="opacity:.65">{{ props.row.details }}</div>
    </div>
  </div>
</q-td>"""
TWITCH = r"""
<q-td :props="props">
  <q-toggle dense :model-value="props.row.on_twitch" :disable="props.row.locked"
            @update:model-value="v => $parent.$emit('twitch', {id: props.row.id, on: v})"/>
  <q-tooltip v-if="props.row.locked">Made on Twitch's dashboard: Move it to the toolbox first</q-tooltip>
</q-td>"""
STATE = r"""
<q-td :props="props">
  <q-toggle v-if="props.row.can_pause" dense left-label label="paused" :model-value="props.row.paused"
            @update:model-value="v => $parent.$emit('pause', {id: props.row.id, paused: v})"/>
  <q-badge v-else-if="props.row.paused" color="warning" text-color="black" label="paused"/>
  <q-badge v-if="!props.row.enabled" color="grey" label="hidden" class="q-ml-xs"/>
</q-td>"""
FLOWS = r"""
<q-td :props="props">
  <q-chip v-for="f in props.row.flows" :key="f.name" dense outline clickable icon="account_tree"
          @click="$parent.$emit('open_flow', f.name)">{{ f.label }}</q-chip>
  <span v-if="!props.row.flows.length" style="opacity:.5">none</span>
</q-td>"""
ACTIONS = r"""
<q-td :props="props" auto-width>
  <div class="row no-wrap items-center">
    <q-btn flat dense round icon="add_link" @click="$parent.$emit('connect', props.row.id)">
      <q-tooltip>Connect a flow</q-tooltip></q-btn>
    <q-btn v-if="props.row.locked" flat dense no-caps icon="move_down" label="Move"
           @click="$parent.$emit('move', props.row.id)">
      <q-tooltip>Move it to the toolbox, so it can go off Twitch and on again</q-tooltip></q-btn>
    <q-btn flat dense round icon="edit" @click="$parent.$emit('edit', props.row.id)">
      <q-tooltip>Edit</q-tooltip></q-btn>
    <q-btn v-if="!props.row.locked" flat dense round icon="delete" color="negative"
           @click="$parent.$emit('forget', props.row.id)"><q-tooltip>Delete</q-tooltip></q-btn>
  </div>
</q-td>"""


class RedeemsTab:
    """The Twitch tool's Redeems tab (his 12-11): the toolbox's own redeem list as a table, any number of
    redeems, at most 50 on Twitch. On Twitch off = deleted on Twitch (asks first: waiting redeems get their
    points back), on = made there again; its flows stay connected (they keep the redeem's own id). Groups
    switch together. Twitch full: the Make room window. A dashboard reward can't be taken off by the toolbox
    (Twitch's rule): Move makes it the toolbox's.

    Every column sorts (the last sort is kept); search and the group pick on top."""

    def __init__(self, redeems: LocalRedeems, flows: FlowLibrary) -> None:
        self._redeems = redeems
        self._flows = flows
        self._group = ALL
        self._error = ""
        self._busy = False

    def build(self) -> None:
        with ui.row().classes("items-center w-full gap-2"):
            ui.button("New redeem", icon="add", on_click=lambda: self._edit(None)).props("unelevated no-caps")
            ui.button(icon="refresh", on_click=self._load).props("flat round").tooltip("Read Twitch again")
            search = ui.input(placeholder="Search").props("dense outlined clearable").classes("w-48")
            self._group_pick = ui.select({ALL: "All groups"}, value=ALL, label="Group",
                                         on_change=lambda e: self._pick_group(e.value)) \
                .props("dense outlined options-dense").classes("w-48")
            self._count = ui.label().classes("ml-auto font-semibold")
        self._group_bar()
        self._note = ui.label().classes("text-warning")
        sort = app.storage.general.get(SORT, {"sortBy": "title", "descending": False})
        self._table = ui.table(columns=COLUMNS, rows=[], row_key="id",
                               pagination={"rowsPerPage": 0, **sort}) \
            .props("flat bordered dense wrap-cells hide-bottom").classes("w-full")
        search.bind_value(self._table, "filter")
        for name, slot in (("title", TITLE), ("twitch", TWITCH), ("state", STATE), ("flows", FLOWS),
                           ("actions", ACTIONS)):
            self._table.add_slot(f"body-cell-{name}", slot)
        self._table.on("update:pagination", self._keep_sort)
        self._table.on("twitch", lambda e: self._switch(e.args["id"], e.args["on"]))
        self._table.on("pause", lambda e: self._pause(e.args["id"], e.args["paused"]))
        self._table.on("open_flow", lambda e: ui.navigate.to(f"/flows/edit?flow={e.args}"))
        self._table.on("connect", lambda e: self._connect(e.args))
        self._table.on("move", lambda e: self._move(e.args))
        self._table.on("edit", lambda e: self._edit(self._get(e.args)))
        self._table.on("forget", lambda e: self._forget(e.args))
        self._show()
        ui.timer(0.05, self._load, once=True)

    # ---- showing ----

    async def _load(self) -> None:
        try:
            await self._redeems.refresh()
            self._error = ""
        except Exception as e:  # not connected: the list as it was, changes on Twitch won't work
            self._error = f"Can't read Twitch: {e} (Connections → Twitch). This is your list as it was."
        self._show()

    def _show(self) -> None:
        redeems = self._redeems.all()
        groups = self._redeems.groups()
        self._group_pick.set_options({ALL: "All groups", NO_GROUP: "No group", **{g: g for g in groups}},
                                     value=self._group if self._group in (ALL, NO_GROUP, *groups) else ALL)
        on = sum(r.on_twitch for r in redeems)
        self._count.set_text(f"On Twitch: {on} / {self._redeems.limit} · in your list: {len(redeems)}")
        self._note.set_text(self._error)
        self._note.set_visibility(bool(self._error))
        self._table.rows = [self._row(r) for r in redeems if self._shown(r)]
        self._table.update()
        self._group_bar.refresh()

    def _shown(self, redeem: LocalRedeem) -> bool:
        if self._group == ALL:
            return True
        if self._group == NO_GROUP:
            return not redeem.group
        return redeem.group == self._group

    def _row(self, redeem: LocalRedeem) -> dict[str, Any]:
        r = redeem.reward
        mine = r.by_toolbox or not redeem.on_twitch  # off Twitch, the toolbox makes it when it goes on
        flows = self._flows_of(redeem)
        state = "3 hidden" if not r.enabled else "2 paused" if r.paused else "1 on"
        return {"id": redeem.id, "title": redeem.title, "cost": r.cost, "group": redeem.group,
                "on_twitch": redeem.on_twitch, "state": state, "paused": r.paused, "enabled": r.enabled,
                "can_pause": redeem.on_twitch and r.by_toolbox, "locked": redeem.on_twitch and not r.by_toolbox,
                "made": "toolbox" if mine else "dashboard", "color": r.color, "image": r.image,
                "details": _details(redeem), "flows": [{"name": f.name, "label": f.label} for f in flows],
                "flow_count": len(flows)}

    @ui.refreshable_method
    def _group_bar(self) -> None:
        if self._group in (ALL, NO_GROUP):
            return
        members = [r for r in self._redeems.all() if r.group == self._group]
        on = sum(r.on_twitch for r in members)
        with ui.row().classes("items-center gap-2"):
            ui.label(f"Group {self._group}: {on} of {len(members)} on Twitch").classes("text-sm")
            ui.button("Put the group on Twitch", icon="playlist_add",
                      on_click=lambda: self._put_on([r.id for r in members])).props("flat dense no-caps")
            ui.button("Take the group off Twitch", icon="playlist_remove",
                      on_click=lambda: self._take_group_off(members)).props("flat dense no-caps")

    def _pick_group(self, group: str | None) -> None:
        self._group = group or ALL
        self._show()

    def _keep_sort(self, e) -> None:
        args = e.args if isinstance(e.args, dict) else {}
        app.storage.general[SORT] = {"sortBy": args.get("sortBy") or "title",
                                     "descending": bool(args.get("descending"))}

    def _get(self, redeem_id: str) -> LocalRedeem | None:
        return next((r for r in self._redeems.all() if r.id == redeem_id), None)

    def _event(self, redeem: LocalRedeem) -> dict[str, str]:
        return {"reward": redeem.title, "reward_id": redeem.id}

    def _flows_of(self, redeem: LocalRedeem) -> list[Flow]:
        event = self._event(redeem)
        return [f for f in self._flows.all() if any(t.matches(REDEEM, event) for t in f.triggers)]

    # ---- on and off Twitch ----

    async def _switch(self, redeem_id: str, on: bool) -> None:
        if on:
            await self._put_on([redeem_id])
            return
        redeem = self._get(redeem_id)
        if redeem is not None and await self._queue_ok([redeem_id], redeem.title):
            await self._twitch_call(self._redeems.take_off([redeem_id]))
        self._show()

    async def _take_group_off(self, members: list[LocalRedeem]) -> None:
        on = [r.id for r in members if r.on_twitch]
        if on and await self._queue_ok(on, f"the group {self._group}"):
            await self._twitch_call(self._redeems.take_off(on))
        self._show()

    async def _queue_ok(self, redeem_ids: list[str], what: str) -> bool:
        """Asks only when redeems wait in the queue (his 12-11: "only a popup if the redeem has a queue, and not
        every time"): taken off, they get their points back. Twitch can't say: it asks too."""
        try:
            waiting = await self._redeems.waiting(redeem_ids)
        except Exception as e:
            return await _sure(f"Take {what} off Twitch?", f"Twitch didn't say if redeems are waiting ({e}). "
                               f"{WAITING}", "Take off")
        if not waiting:
            return True
        count = "50 or more redeems wait" if waiting >= 50 else "1 redeem waits" if waiting == 1 \
            else f"{waiting} redeems wait"
        return await _sure(f"Take {what} off Twitch?", f"{count} in the queue. Taken off Twitch, they get their "
                           "points back. It stays in your list, and its flows stay connected.", "Take off")

    async def _put_on(self, redeem_ids: list[str]) -> None:
        """Twitch full: the Make room window, then once more."""
        while True:
            try:
                await self._redeems.put_on(redeem_ids)
                break
            except TwitchFull as e:
                if not await MakeRoomDialog(self._redeems, e.wanted).open():
                    break
            except Exception as e:
                ui.notify(f"Twitch said no: {e}", type="negative", multi_line=True)
                break
        self._show()

    async def _twitch_call(self, call: Coroutine[Any, Any, Any]) -> None:
        """One Twitch change at a time (a second click while one runs is dropped)."""
        if self._busy:
            call.close()
            return
        self._busy = True
        try:
            await call
        except Exception as e:
            ui.notify(f"Twitch said no: {e}", type="negative", multi_line=True)
        finally:
            self._busy = False

    async def _pause(self, redeem_id: str, paused: bool) -> None:
        redeem = self._get(redeem_id)
        if redeem is not None:
            await self._twitch_call(self._redeems.save(replace(redeem, reward=replace(redeem.reward, paused=paused)),
                                                       on_twitch=False))
        self._show()

    async def _move(self, redeem_id: str) -> None:
        redeem = self._get(redeem_id)
        if redeem is not None:
            await MoveRedeemDialog(self._redeems, redeem).open()
        await self._load()

    # ---- editing ----

    async def _edit(self, redeem: LocalRedeem | None) -> None:
        answer = await RedeemDialog(redeem, self._redeems.groups()).open()
        if answer is None:
            return
        changed, on_twitch = answer
        try:
            await self._redeems.save(changed, on_twitch=False)
        except Exception as e:
            ui.notify(f"Twitch said no: {e}", type="negative", multi_line=True)
        if on_twitch:
            await self._put_on([changed.id])
        self._show()

    async def _forget(self, redeem_id: str) -> None:
        redeem = self._get(redeem_id)
        if redeem is None:
            return
        twitch = f"It's deleted on Twitch too. {WAITING} " if redeem.on_twitch else ""
        if await _sure(f"Delete {redeem.title}?", f"{twitch}It goes out of your list. Flows that start on it stay "
                       "(their trigger then never fires).", "Delete"):
            await self._twitch_call(self._redeems.forget(redeem_id))
        self._show()

    # ---- flows ----

    async def _connect(self, redeem_id: str) -> None:
        redeem = self._get(redeem_id)
        if redeem is None:
            return
        flows = {f.name: f.label for f in self._flows.all()}
        with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full gap-3"):
            ui.label(f"Start a flow when someone redeems {redeem.title}").classes("font-semibold")
            ui.button("Make a new flow for it", icon="add", on_click=lambda: dialog.submit("new")) \
                .props("unelevated no-caps").classes("w-full")
            ui.label("or add it to a flow that exists:").classes("text-sm opacity-70")
            pick = ui.select(flows, label="Flow", with_input=True).props("outlined dense").classes("w-full")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
                ui.button("Add", on_click=lambda: dialog.submit(pick.value)).props("unelevated no-caps")
        answer = await dialog
        dialog.delete()
        if answer == "new":
            self._make_flow(redeem)
        elif answer:
            self._add_to_flow(redeem, answer)

    def _add_to_flow(self, redeem: LocalRedeem, name: str) -> None:
        flow = self._flows.get(name)
        if flow is None:
            return
        trigger = FlowTrigger(REDEEM, self._event(redeem))
        if not any(t.kind == trigger.kind and t.match == trigger.match for t in flow.triggers):
            self._flows.save(with_trigger(flow, trigger))  # its own Start box, wired like the Manual one
        ui.notify(f"{flow.label} starts on {redeem.title} now", type="positive")
        self._show()

    def _make_flow(self, redeem: LocalRedeem) -> None:
        name = self._flows.free_name(redeem.title)
        self._flows.save(new_flow(name, redeem.title, triggers=(FlowTrigger(REDEEM, self._event(redeem)),),
                                  folder=FOLDER, description=f"Starts when someone redeems {redeem.title}"))
        ui.notify("New flow in the folder Redeems. If SAMMI also reacts to this reward, it runs twice: take it out "
                  "in SAMMI when the flow is ready.", type="info", multi_line=True, timeout=8000)
        ui.navigate.to(f"/flows/edit?flow={name}")


async def _sure(question: str, text: str, yes: str) -> bool:
    with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full gap-3"):
        ui.label(question).classes("font-semibold")
        ui.label(text).classes("text-sm opacity-80")
        with ui.row().classes("w-full justify-end"):
            ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("flat no-caps")
            ui.button(yes, on_click=lambda: dialog.submit(True)).props("unelevated no-caps color=negative")
    sure = await dialog
    dialog.delete()
    return bool(sure)


def _details(redeem: LocalRedeem) -> str:
    """"viewers type a text · cooldown 60 s · 2 per viewer" in one line."""
    reward = redeem.reward
    parts = []
    if reward.needs_text:
        parts.append("viewers type a text")
    if reward.cooldown:
        parts.append(f"cooldown {reward.cooldown} s")
    if reward.max_per_stream:
        parts.append(f"{reward.max_per_stream} per stream")
    if reward.max_per_user:
        parts.append(f"{reward.max_per_user} per viewer")
    if reward.skip_queue:
        parts.append("skips the queue (no refunds)")
    return " · ".join(parts)
