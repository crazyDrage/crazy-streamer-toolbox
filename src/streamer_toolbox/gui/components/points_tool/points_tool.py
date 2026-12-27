from nicegui import ui

from streamer_toolbox.connections.mixitup.mixitup_point_bank import MixItUpPointBank
from streamer_toolbox.core.points.point_earner import PointEarner
from streamer_toolbox.core.points.point_rules import PointRules
from streamer_toolbox.core.points.point_store import PointStore

BONUSES = (("on_follow", "A follow"), ("on_sub", "A sub"), ("on_raid", "A raid"), ("per_100_bits", "Per 100 bits"))


class PointsTool:
    """Points on the Tools page: the toolbox's own currency per viewer. Top: how viewers earn (PointRules) with
    one Save. Below: every viewer with points, a search, and a row's number to change by hand."""

    def __init__(self, store: PointStore, earner: PointEarner, mixitup: MixItUpPointBank | None = None) -> None:
        self._store = store
        self._earner = earner
        self._mixitup = mixitup

    def build(self) -> None:
        rules = self._earner.rules
        numbers: dict[str, ui.number] = {}

        def number(key: str, width: str = "w-20") -> ui.number:
            numbers[key] = ui.number(value=getattr(rules, key), min=0, precision=0).props("dense").classes(width)
            return numbers[key]

        def part(title: str) -> None:
            ui.label(title).classes("text-base font-semibold mt-2")

        with ui.card().classes("w-full gap-2"):
            ui.label("How viewers earn").classes("text-lg font-semibold")
            ui.label("Flows use the Points boxes (Add, Spend, Get, Top).").classes("text-sm opacity-80")
            with ui.row().classes("gap-3 items-end w-full"):
                on = ui.switch("Give out points", value=rules.enabled)
                name = ui.input("What they are called", value=rules.name).props("dense").classes("w-40")
            with ui.row().classes("gap-3 items-end w-full"):
                source = ui.select({"toolbox": "The points live in the toolbox",
                                    "mixitup": "Use Mix It Up's points"}, value=rules.source,
                                   label="Where the points live").props("dense").classes("w-72")
                currency = ui.input("Mix It Up's currency (empty = its first one)", value=rules.mixitup_currency) \
                    .props("dense").classes("w-64")
                currency.bind_visibility_from(source, "value", lambda value: value == "mixitup")
                if self._mixitup is not None:
                    ui.button("Move the amounts over from Mix It Up", icon="move_down",
                              on_click=lambda: self._move_over(currency.value or "", rows)).props("no-caps outline") \
                        .tooltip("Copies every viewer's amount of the Mix It Up currency into the toolbox's own "
                                 "points. Mix It Up's numbers stay as they are")
            ui.label("With Mix It Up's points, Mix It Up keeps giving them out by its own rules, and the Points "
                     "boxes and the chat command read and change Mix It Up's numbers.").classes("text-xs opacity-60") \
                .bind_visibility_from(source, "value", lambda value: value == "mixitup")

            earning = ui.column().classes("w-full gap-2")
            earning.bind_visibility_from(source, "value", lambda value: value == "toolbox")
            with earning:
                part("For watching")
                with ui.row().classes("gap-2 items-center"):
                    ui.label("Every")
                    number("minutes")
                    ui.label("minutes, each viewer gets")
                    number("per_time")
                    ui.label().bind_text_from(name, "value", lambda value: value or "points")
                lurkers = ui.switch("Lurkers too: everyone in the Twitch chat, also who never writes",
                                    value=rules.lurkers).props("dense")
                ui.label("Off: only who wrote in chat since the last time. 0 = no points for watching.") \
                    .classes("text-xs opacity-60")
                note = ui.label().classes("text-xs text-warning")
                note.bind_text_from(self._earner, "lurkers_note",
                                    lambda text: f"Lurkers weren't paid last time: {text}" if text else "")

                part("For chatting")
                with ui.row().classes("gap-2 items-center"):
                    ui.label("Each chat message gives")
                    number("per_message")
                    ui.label().bind_text_from(name, "value", lambda value: value or "points")
                    ui.label("at most once every")
                    number("message_seconds")
                    ui.label("seconds per viewer")
                ui.label("0 = no points for messages. The wait stops spamming for points.") \
                    .classes("text-xs opacity-60")

                part("Bonuses")
                with ui.row().classes("gap-x-6 gap-y-2 items-center"):
                    for key, label in BONUSES:
                        with ui.row().classes("gap-2 items-center no-wrap"):
                            ui.label(label)
                            number(key)

                part("Who earns")
                only_live = ui.switch("Only while the stream is live", value=rules.only_live).props("dense")
                streamer = ui.switch("I earn points too", value=rules.streamer_earns).props("dense")
                never = ui.input("Never earn (bots; names separated by commas)", value=rules.never) \
                    .props("dense").classes("w-full")

            part("Chat command")
            with ui.row().classes("gap-3 items-end w-full"):
                command = ui.input("Tells a viewer their points (empty = none)",
                                   value=rules.command).props("dense").classes("w-72")
                answer = ui.input("The answer ({user}, {points}, {name})", value=rules.answer) \
                    .props("dense").classes("flex-1 min-w-[16rem]")

            def save() -> None:
                self._earner.set_rules(PointRules.from_dict({
                    "enabled": on.value, "name": name.value or "", "only_live": only_live.value,
                    "lurkers": lurkers.value, "source": source.value, "never": never.value or "",
                    "streamer_earns": streamer.value,
                    "mixitup_currency": (currency.value or "").strip(),
                    "command": (command.value or "").strip(), "answer": answer.value or "",
                    **{key: field.value or 0 for key, field in numbers.items()}}))
                ui.notify("Points settings saved", type="positive")

            ui.button("Save", icon="save", on_click=save).props("no-caps unelevated")
        with ui.card().classes("w-full gap-2"):
            with ui.row().classes("items-center w-full gap-3"):
                ui.label("Viewers").classes("text-lg font-semibold")
                search = ui.input(placeholder="search a name").props("dense clearable").classes("w-56")
                ui.space()
                ui.button("Add a viewer", icon="person_add", on_click=lambda: self._edit(rows, windows, "", "twitch", 0)) \
                    .props("no-caps outline")
            if self._store.problem:  # a damaged points file at the start (kept aside, never overwritten)
                ui.label(self._store.problem).classes("text-sm text-negative")

            @ui.refreshable
            def rows() -> None:
                wanted = (search.value or "").strip().casefold()
                viewers = [viewer for viewer in self._store.all() if wanted in viewer["user"].casefold()]
                if not viewers:
                    ui.label("Nobody has points yet." if not wanted else "No viewer with that name.") \
                        .classes("opacity-70")
                for viewer in viewers[:200]:
                    with ui.row().classes("items-center no-wrap w-full gap-3"):
                        ui.label(viewer["user"]).classes("flex-1 font-medium")
                        ui.label(viewer["platform"]).classes("w-24 text-xs opacity-60")
                        ui.label(str(viewer["points"])).classes("w-24 text-right font-mono")
                        ui.button(icon="edit", on_click=lambda v=viewer: self._edit(
                            rows, windows, v["user"], v["platform"], v["points"], v["user_id"])) \
                            .props("flat round dense").tooltip("Change the number, see where the points came from")
                if len(viewers) > 200:
                    ui.label(f"…and {len(viewers) - 200} more: search to find them.").classes("text-xs opacity-60")

            # the pencil's window is made in here, not in a row: the rows are drawn again every 10 s, and a
            # window made inside one would close (his 11-25)
            windows = ui.element("div")
            rows()
            search.on_value_change(rows.refresh)
            ui.timer(10.0, rows.refresh)  # payouts change the numbers without a click here

    async def _move_over(self, currency: str, rows: ui.refreshable) -> None:
        """Mix It Up's amounts into the toolbox's own points, after he said yes."""
        rules = self._earner.rules
        try:
            self._earner.rules = PointRules.from_dict({**rules.to_dict(), "mixitup_currency": currency.strip()})
            viewers = await self._mixitup.viewers()
        except Exception as e:
            ui.notify(f"Mix It Up's points could not be read: {str(e).strip(chr(39) + chr(34))}", type="negative",
                      multi_line=True)
            return
        finally:
            self._earner.rules = rules
        if not viewers:
            ui.notify("Nobody has any of that currency in Mix It Up.", type="info")
            return
        with ui.dialog() as dialog, ui.card().classes("w-[28rem] gap-3"):
            ui.label(f"Move {len(viewers)} viewers' amounts over?").classes("text-lg font-semibold")
            ui.label(f"Each of them gets the amount they have in Mix It Up ({sum(v['points'] for v in viewers)} in "
                     "all) as their points in the toolbox. A viewer who already has points here: the Mix It Up "
                     "amount replaces them. Mix It Up itself isn't changed.").classes("text-sm opacity-80")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("flat no-caps")
                ui.button("Move over", on_click=lambda: dialog.submit(True)).props("unelevated no-caps")
        sure = await dialog
        dialog.delete()
        if not sure:
            return
        for viewer in viewers:
            self._store.set(viewer["user"], viewer["points"], viewer["platform"], viewer.get("user_id", ""),
                            "from Mix It Up")
        rows.refresh()
        ui.notify(f"{len(viewers)} viewers' amounts are in the toolbox now", type="positive")

    async def _edit(self, rows: ui.refreshable, windows: ui.element, user: str, platform: str, points: int,
                    user_id: str = "") -> None:
        with windows, ui.dialog() as dialog, ui.card().classes("w-[28rem] gap-3"):
            ui.label(f"Points of {user}" if user else "Add a viewer").classes("text-lg font-semibold")
            name = ui.input("Name", value=user).props("dense" + (" readonly" if user else "")).classes("w-full")
            where = ui.select(["twitch", "youtube", "rumble"], value=platform, label="Platform") \
                .props("dense" + (" readonly" if user else "")).classes("w-full")
            amount = ui.number("Points", value=points, min=0, precision=0).props("dense").classes("w-full")
            if user:
                self._history(platform, user, user_id)
            with ui.row().classes("w-full justify-end"):
                if user:
                    ui.button("Remove", on_click=lambda: dialog.submit("remove")).props("flat no-caps color=negative")
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
                ui.button("Save", on_click=lambda: dialog.submit("save")).props("unelevated no-caps")
        chosen = await dialog
        dialog.delete()
        who = (name.value or "").strip()
        if chosen == "remove":
            self._store.remove(user, platform, user_id, "removed by hand")
        elif chosen == "save" and who:
            self._store.set(who, int(amount.value or 0), where.value, user_id if user else "", "by hand")
        rows.refresh()

    def _history(self, platform: str, user: str, user_id: str) -> None:
        """The viewer's last changes, newest first: when, how many, why, and the number after it."""
        changes = self._store.history.of(platform, user, user_id)
        ui.label("Last changes" if changes else "No changes written down yet.").classes("text-sm font-medium")
        with ui.column().classes("w-full gap-0 max-h-56 overflow-auto"):
            for change in changes:
                with ui.row().classes("w-full no-wrap gap-3 text-xs"):
                    ui.label(str(change.get("at", "")).replace("T", " ")[:16]).classes("w-28 opacity-60")
                    ui.label(f"{int(change.get('change', 0)):+d}").classes("w-14 text-right font-mono")
                    ui.label(str(change.get("why") or "")).classes("flex-1")
                    ui.label(f"= {change.get('points', '')}").classes("w-16 text-right font-mono opacity-60")
