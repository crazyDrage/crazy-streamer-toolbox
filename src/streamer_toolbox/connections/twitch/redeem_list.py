import json
import logging
import time
import uuid
from dataclasses import asdict, fields, replace
from pathlib import Path
from typing import Any

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem
from streamer_toolbox.connections.twitch.twitch_reward import TwitchReward
from streamer_toolbox.core.files.write_whole import write_whole

log = logging.getLogger(__name__)
REWARD_FIELDS = {f.name for f in fields(TwitchReward)}


class RedeemList:
    """The toolbox's own redeem list, kept in `path` (config/connections/twitch/redeems.json; None = in memory
    only). It only keeps and looks up: talking to Twitch is TwitchRedeems' work.

    Two kinds of id: a redeem's own (LocalRedeem.id, what flows keep) and the one Twitch gives it right now
    (reward.id). stable_id / twitch_id turn one into the other; an id the list doesn't know stays as it is."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path
        self._items: dict[str, LocalRedeem] = self._read()

    def all(self) -> list[LocalRedeem]:
        return list(self._items.values())

    def get(self, redeem_id: str) -> LocalRedeem | None:
        return self._items.get(redeem_id)

    def groups(self) -> list[str]:
        return sorted({r.group for r in self._items.values() if r.group}, key=str.casefold)

    def in_group(self, group: str) -> list[LocalRedeem]:
        return [r for r in self._items.values() if r.group.casefold() == group.strip().casefold()]

    def put(self, redeem: LocalRedeem) -> None:
        """Adds it or replaces the one with its id."""
        self._items[redeem.id] = redeem
        self._save()

    def remove(self, redeem_id: str) -> None:
        if self._items.pop(redeem_id, None) is not None:
            self._save()

    @staticmethod
    def new_id() -> str:
        """For a redeem made in the toolbox before it was ever on Twitch."""
        return f"local-{uuid.uuid4().hex[:12]}"

    def stable_id(self, twitch_id: str) -> str:
        """The redeem's own id for the id Twitch has now (a redeem event's reward_id)."""
        found = next((r for r in self._items.values() if r.reward.id == twitch_id), None)
        return found.id if found else twitch_id

    def twitch_id(self, any_id: str) -> str:
        """The id Twitch has now for a redeem's own id ("" = not on Twitch). An id Twitch has now, or one the list
        doesn't know, stays as it is."""
        found = self._items.get(any_id)
        return found.reward.id if found else any_id

    def sync(self, rewards: list[TwitchReward]) -> None:
        """Takes in what Twitch has now: a known reward gets Twitch's settings (Twitch is right while it is on
        there), a new one is added, and one that is gone from Twitch (deleted on the dashboard) stays in the list
        with its settings, as not on Twitch."""
        on_twitch = {r.id: r for r in rewards}
        known = set()
        items = {}
        for item in self._items.values():
            if item.reward.id in on_twitch:
                known.add(item.reward.id)
                item = replace(item, reward=on_twitch[item.reward.id])
            elif item.reward.id:
                item = replace(item, reward=replace(item.reward, id=""))
            items[item.id] = item
        for reward in rewards:
            if reward.id not in known:
                items[reward.id] = LocalRedeem(reward.id, reward)
        if items != self._items:
            self._items = items
            self._save()

    def _save(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        data = {"redeems": [{"id": r.id, "group": r.group, "reward": asdict(r.reward)} for r in self._items.values()]}
        write_whole(self._path, json.dumps(data, ensure_ascii=False, indent=1))

    def _read(self) -> dict[str, LocalRedeem]:
        """A file that can't be read is put aside (redeems.broken-<time>.json), never written over: it may hold
        hundreds of redeems."""
        if self._path is None or not self._path.is_file():
            return {}
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            return {item["id"]: _redeem(item) for item in saved.get("redeems", [])}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            aside = self._path.with_name(f"{self._path.stem}.broken-{time.strftime('%Y%m%d_%H%M%S')}.json")
            log.warning("redeem list %s not readable (%s): put aside as %s", self._path, e, aside.name)
            self._path.replace(aside)
            return {}


def _redeem(item: dict[str, Any]) -> LocalRedeem:
    reward = TwitchReward(**{k: v for k, v in item["reward"].items() if k in REWARD_FIELDS})
    return LocalRedeem(str(item["id"]), reward, str(item.get("group", "")))
