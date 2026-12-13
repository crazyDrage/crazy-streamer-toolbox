import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from streamer_toolbox.core.variables.variable_store import VariableStore

GROUP = "twitch_variables"
STARTED = "twitch_stream_started"  # when the stream went online: "this stream" counts from there
MONTH = "twitch_month"  # the month the month counts are of ("2026-12"): another one starts them at 0
# (variable, its name in texts, first value): the values a widget's text showed as {session.twitch....} before
# (his 12-11: "the items in the list need to be converted into Variables"), names as the widget editor had them
VALUES = (
    ("twitch_latest_follower", "Latest follower", ""),
    ("twitch_latest_subscriber", "Latest subscriber", ""),
    ("twitch_latest_sub_months", "Latest sub's months", 0),
    ("twitch_latest_cheerer", "Latest cheerer", ""),
    ("twitch_latest_cheer_bits", "Latest cheer's bits", 0),
    ("twitch_latest_raider", "Latest raider", ""),
    ("twitch_latest_raid_viewers", "Latest raid's viewers", 0),
    ("twitch_followers_stream", "Followers this stream", 0),
    ("twitch_subs_stream", "Subs this stream", 0),
    ("twitch_bits_stream", "Bits this stream", 0),
    ("twitch_raids_stream", "Raids this stream", 0),
    ("twitch_followers_month", "Followers this month", 0),
    ("twitch_subs_month", "Subs this month", 0),
    ("twitch_bits_month", "Bits this month", 0),
    ("twitch_followers_total", "Followers in all", 0),
    ("twitch_subs_total", "Subs in all", 0),
    ("twitch_sub_points", "Sub points", 0),
    ("twitch_top_cheerer_stream", "Top cheerer this stream", ""),
    ("twitch_top_cheerer_stream_bits", "Top cheerer's bits this stream", 0),
)
# his 12-11 answer 2: "a separate variable to list the events": [{"user", "amount", "at"}], this month and the
# stream that runs (older entries go: the totals come from Twitch, a month's count from this list)
LISTS = (("twitch_follows", "Follows"), ("twitch_subs", "Subs"), ("twitch_cheers", "Cheers"),
         ("twitch_raids", "Raids"))
# a Twitch event → (its list, the value that is its amount)
HEARD = {"twitch.follow": ("twitch_follows", ""), "twitch.sub": ("twitch_subs", ""),
         "twitch.resub": ("twitch_subs", "months"), "twitch.cheer": ("twitch_cheers", "bits"),
         "twitch.raid": ("twitch_raids", "viewers")}


class TwitchVariables:
    """The Twitch values widgets show, as variables in the group twitch_variables (his 12-11): made the first time
    Twitch connects, filled with what Twitch tells then; the connection keeps them up to date from its events
    (heard) and corrects them with what Twitch tells at each update (correct; his "the toolbox should correct
    wrong values on connect"). Each has its name in texts ([Latest follower]). Only the main account's events
    count. Raids and "this stream" are the toolbox's own count: Twitch keeps no history of them."""

    def __init__(self, store: VariableStore, clock: Callable[[], float] = time.time) -> None:
        self._store = store
        self._clock = clock

    @staticmethod
    def names() -> list[str]:
        return [name for name, _, _ in VALUES] + [name for name, _ in LISTS] + [STARTED, MONTH]

    def existing(self) -> list[str]:
        """Those of its variables there are already (before they're made: the tab's warning)."""
        have = self._store.all()
        return [name for name in self.names() if name in have]

    def make(self, facts: dict[str, Any]) -> list[str]:
        """Makes every one that isn't there yet, in the group, with its name in texts (when no other variable has
        it); facts: what Twitch told now (correct()'s keys). Gives the ones that were there already: they keep
        their value."""
        kept = self.existing()
        firsts = {**{name: first for name, _, first in VALUES}, **{name: [] for name, _ in LISTS},
                  STARTED: self._now(), MONTH: self._now()[:7]}
        for name, first in firsts.items():
            if name not in kept:
                self._store.set(name, first)
            self._store.groups.put(name, GROUP)
        for name, called in (*((n, c) for n, c, _ in VALUES), *LISTS, (STARTED, "Stream started"),
                             (MONTH, "Twitch month")):
            if not self._store.text_names.variable(called):
                self._store.text_names.put(name, called)
        self.correct(facts)
        return kept

    def heard(self, kind: str, data: dict[str, Any]) -> None:
        """A Twitch event of the main account."""
        if kind == "twitch.online":
            self._store.set(STARTED, self._now())
            self._counts()
            return
        if kind not in HEARD:
            return
        self._new_month()  # before this event's entry: it is added below, once
        listed, key = HEARD[kind]
        user = str(data.get("user") or "")
        amount = int(data.get(key) or 0) if key else 1
        entries = [*self._list(listed), {"user": user, "amount": amount, "at": self._now()}]
        self._store.set(listed, self._recent(entries))
        if kind == "twitch.follow":
            self._set("twitch_latest_follower", user)
            self._add("twitch_followers_total", 1)
        elif kind in ("twitch.sub", "twitch.resub"):
            self._set("twitch_latest_subscriber", user)
            self._set("twitch_latest_sub_months", amount if kind == "twitch.resub" else 1)
        elif kind == "twitch.cheer":
            self._set("twitch_latest_cheerer", user or "Anonymous")
            self._set("twitch_latest_cheer_bits", amount)
            self._add("twitch_bits_month", amount)  # added up: Twitch's value may hold cheers the list hasn't
        elif kind == "twitch.raid":
            self._set("twitch_latest_raider", user)
            self._set("twitch_latest_raid_viewers", amount)
        self._counts()

    def correct(self, facts: dict[str, Any]) -> None:
        """What Twitch told: followers_total, latest_follower, subs_total, sub_points, bits_month (only when
        Twitch's leaderboard had every cheerer of the month). A key that's missing changes nothing."""
        self._new_month()
        for key, name in (("followers_total", "twitch_followers_total"), ("latest_follower", "twitch_latest_follower"),
                          ("subs_total", "twitch_subs_total"), ("sub_points", "twitch_sub_points"),
                          ("bits_month", "twitch_bits_month")):
            if key in facts:
                self._set(name, facts[key])
        self._counts()

    def _new_month(self) -> None:
        """A new month: Bits this month starts at 0 (the others are counted from the lists anyway)."""
        if self._store.get(MONTH) != self._now()[:7]:
            self._set(MONTH, self._now()[:7])
            self._set("twitch_bits_month", _total([e for e in self._list("twitch_cheers")
                                                   if str(e.get("at", ""))[:7] == self._now()[:7]], "amount"))

    def _counts(self) -> None:
        """Works out the counts of this month and this stream from the lists."""
        month = self._now()[:7]
        started = str(self._store.get(STARTED) or "")
        for listed, stream, this_month, by in (
                ("twitch_follows", "twitch_followers_stream", "twitch_followers_month", "count"),
                ("twitch_subs", "twitch_subs_stream", "twitch_subs_month", "count"),
                ("twitch_cheers", "twitch_bits_stream", "", "amount"),
                ("twitch_raids", "twitch_raids_stream", "", "count")):
            entries = self._list(listed)
            in_stream = [e for e in entries if str(e.get("at", "")) >= started]
            self._set(stream, _total(in_stream, by))
            if this_month:
                self._set(this_month, _total([e for e in entries if str(e.get("at", ""))[:7] == month], by))
        top: dict[str, int] = {}
        for entry in self._list("twitch_cheers"):
            if str(entry.get("at", "")) >= started:
                top[entry.get("user") or "Anonymous"] = top.get(entry.get("user") or "Anonymous", 0) + \
                    int(entry.get("amount") or 0)
        name, bits = max(top.items(), key=lambda kv: kv[1]) if top else ("", 0)
        self._set("twitch_top_cheerer_stream", name)
        self._set("twitch_top_cheerer_stream_bits", bits)

    def _recent(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        month = self._now()[:7]
        started = str(self._store.get(STARTED) or "")
        return [e for e in entries if str(e.get("at", ""))[:7] == month or str(e.get("at", "")) >= started]

    def _list(self, name: str) -> list[dict[str, Any]]:
        value = self._store.get(name)
        return [e for e in value if isinstance(e, dict)] if isinstance(value, list) else []

    def _set(self, name: str, value: Any) -> None:
        if self._store.get(name) != value:  # a variable change updates widgets: only real changes
            self._store.set(name, value)

    def _add(self, name: str, amount: int) -> None:
        try:
            self._set(name, int(self._store.get(name) or 0) + amount)
        except (TypeError, ValueError):
            self._set(name, amount)

    def _now(self) -> str:
        return datetime.fromtimestamp(self._clock()).isoformat(timespec="seconds")


def _total(entries: list[dict[str, Any]], by: str) -> int:
    return len(entries) if by == "count" else sum(int(e.get("amount") or 0) for e in entries)
