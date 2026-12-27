import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.interfaces.point_bank import PointBank
from streamer_toolbox.core.points.point_rules import PointRules
from streamer_toolbox.core.points.point_store import PointStore

log = logging.getLogger(__name__)
TABLE = "points"
CHAT = ("twitch.chat", "youtube.chat", "rumble.chat")
FOLLOW = ("twitch.follow", "rumble.follow")
SUB = ("twitch.sub", "twitch.resub", "rumble.sub", "youtube.member")
RAID = ("twitch.raid",)
CHEER = ("twitch.cheer",)
ONLINE = ("twitch.online", "youtube.online", "rumble.online")
OFFLINE = ("twitch.offline", "youtube.offline", "rumble.offline")
Say = Callable[[str, str], Awaitable[None]]  # (platform, text): writes in that platform's chat
Viewers = Callable[[], Awaitable[list[tuple[str, str]]]]  # who is in the Twitch chat right now: (login, user_id)
Live = Callable[[], Awaitable[bool]]  # whether the Twitch stream is on


class PointEarner:
    """Gives out points by the rules (PointRules): listens to the events (EventBus → handle) for chatters, the
    bonuses and the points command, and pays the chatters every few minutes (run, a task). Every platform's
    chat counts; a viewer's points are per platform.

    Time points go to those who wrote since the last payout, and (rule `lurkers`) to everyone Twitch lists
    as being in chat: `viewers` gives them, which needs a Twitch permission; while that isn't there
    `lurkers_note` says what to do and only those who wrote are paid. Other platforms have no such list.
    "Only while live": for the writers it follows the online / offline events (a toolbox started in the middle
    of a stream hasn't seen "online", so a platform that never said "offline" counts as live); for the lurkers
    Twitch is asked (`live`), because people sit in an offline chat for days.

    Every event's user_id goes along, so the store keeps a renamed viewer's points (his 11-24); the history
    says why ("time", "follow", "sub", "raid", "cheer")."""

    def __init__(self, store: PointStore, rules: PointRules, writer: ConfigTableWriter | None = None,
                 say: Say | None = None, clock: Callable[[], float] = time.monotonic,
                 viewers: Viewers | None = None, live: Live | None = None,
                 bank: Callable[[], PointBank] | None = None, own: Callable[[], str] = lambda: "") -> None:
        self._own = own  # the streamer's Twitch login
        self._bank = bank  # where the points live now, for the command's answer (None: the store)
        self._viewers = viewers
        self._live = live
        self.lurkers_note = ""  # why the lurkers weren't paid last time ("" = they were, or it's switched off)
        self._store = store
        self.rules = rules
        self._writer = writer
        self._say = say
        self._clock = clock
        self._wrote: dict[str, dict[str, str]] = {}  # platform → login → user_id of who wrote since the last payout
        self._off: set[str] = set()  # platforms that said "offline" (and not "online" since)
        self._last_message: dict[tuple[str, str], float] = {}  # (platform, login) → when a message last paid

    def set_rules(self, rules: PointRules) -> None:
        self.rules = rules
        if self._writer is not None:
            self._writer.save(TABLE, rules.to_dict())

    async def handle(self, kind: str, data: dict[str, Any]) -> None:
        rules = self.rules
        if not rules.enabled or data.get("shared") is True:  # shared chat: the other channel's viewers
            return
        platform = str(data.get("platform") or kind.partition(".")[0])
        user = str(data.get("user_login") or data.get("user") or "").strip()
        user_id = str(data.get("user_id") or "").strip()
        if kind in ONLINE:
            self._off.discard(platform)
        elif kind in OFFLINE:
            self._off.add(platform)
        elif kind in CHAT and user:
            if not (rules.only_live and platform in self._off) and self._earns(user):
                wrote = self._wrote.setdefault(platform, {})
                wrote[user] = user_id or wrote.get(user, "")
                self._pay_message(platform, user, user_id)
            if rules.command and str(data.get("command") or "") == rules.command.casefold():
                await self._answer(platform, str(data.get("user") or user), user, user_id)
        elif user and rules.source == "toolbox" and self._earns(user):  # in Mix It Up, it gives the bonuses
            bonus = (rules.on_follow if kind in FOLLOW else rules.on_sub if kind in SUB else
                     rules.on_raid if kind in RAID else
                     rules.per_100_bits * _whole(data.get("bits")) // 100 if kind in CHEER else 0)
            if bonus:
                self._store.add(user, bonus, platform, user_id, kind.partition(".")[2])

    async def pay(self) -> int:
        """One payout: the time points to everyone who wrote since the last one, and to the lurkers. How many
        viewers got them."""
        wrote, self._wrote = self._wrote, {}
        if not self.rules.enabled or not self.rules.per_time or self.rules.source != "toolbox":
            return 0
        self.lurkers_note = ""
        if self.rules.lurkers and self._viewers is not None and "twitch" not in self._off:
            try:
                if not self.rules.only_live or self._live is None or await self._live():
                    listed = wrote.setdefault("twitch", {})
                    for login, user_id in await self._viewers():
                        if login and self._earns(login):
                            listed[login] = listed.get(login) or user_id
            except Exception as e:  # the permission is missing, Twitch isn't connected
                self.lurkers_note = str(e) or type(e).__name__
        paid = 0
        for platform, users in wrote.items():
            if self.rules.only_live and platform in self._off:
                continue
            self._store.add_many(sorted(users.items()), self.rules.per_time, platform, "time")
            paid += len(users)
        return paid

    def _pay_message(self, platform: str, user: str, user_id: str) -> None:
        """The points for one chat message, unless this viewer's last paid message is under `message_seconds`
        ago."""
        rules = self.rules
        if not rules.per_message or rules.source != "toolbox":
            return
        now, key = self._clock(), (platform, user.casefold())
        last = self._last_message.get(key)
        if last is not None and now - last < rules.message_seconds:
            return
        self._last_message[key] = now
        self._store.add(user, rules.per_message, platform, user_id, "message")

    def _earns(self, user: str) -> bool:
        """Not a name on the "never" list, and not the streamer unless he switched that on."""
        name = user.casefold()
        if name in self.rules.left_out():
            return False
        return self.rules.streamer_earns or name != str(self._own() or "").casefold()

    async def run(self) -> None:
        """Pays every `minutes` until cancelled (the rules may change while it runs)."""
        while True:
            await asyncio.sleep(self.rules.minutes * 60)
            try:
                await self.pay()
            except Exception:
                log.exception("points: a payout failed")

    async def _answer(self, platform: str, name: str, user: str, user_id: str = "") -> None:
        if self._say is None:
            return
        try:
            if self._bank:
                points = await self._bank().get(user, platform, user_id)
            else:
                points = self._store.get(user, platform, user_id)
        except Exception as e:  # Mix It Up is closed, or doesn't know the viewer
            log.info("points: %s's points could not be read (%s)", user, e)
            return
        text = self.rules.answer.replace("{user}", name).replace("{name}", self.rules.name) \
            .replace("{points}", str(points))
        try:
            await self._say(platform, text)
        except Exception as e:  # not connected, no permission to write: the stream goes on
            log.info("points: the answer was not written in %s chat (%s)", platform, e)


def _whole(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
