from collections.abc import Callable
from typing import Any

from streamer_toolbox.core.interfaces.point_bank import PointBank

# Stream Avatars' viewer id: the platform's own id, with a letter in front for every platform but Twitch
# (its docs, User.id: "twitch has no platform character: 70349853", "youtube example would be Y34UG49034MN")
PREFIXES = {"Y": "youtube", "T": "trovo"}
QUESTIONS = ("hello", "balance", "deposit", "withdraw", "set", "mass", "richest")


class StreamAvatarsBank:
    """Answers what Stream Avatars' Lua script asks (its "Bank Controller": getBalance, deposit, withdraw,
    fixedAdjustment, massDeposit, getRichest) from the toolbox's points, so a buy in Stream Avatars' shop
    spends the same points the toolbox gives out. `bank` gives where the points live right now (the toolbox's
    store, or Mix It Up's currency when the Points page says so).

    A viewer comes as {"id", "name", "platform"}: the script looks the name and platform up with getUserById;
    both are "" when Stream Avatars doesn't know the viewer any more, and the id alone finds them in the
    toolbox's store."""

    def __init__(self, bank: Callable[[], PointBank]) -> None:
        self._bank = bank

    async def answer(self, question: str, data: dict[str, Any]) -> dict[str, Any]:
        """ValueError for a question Stream Avatars doesn't ask."""
        if question == "hello":  # the script's check that the socket works
            return {"hello": True}
        bank = self._bank()
        if question == "richest":
            top = await bank.top(_whole(data.get("count"), 10))
            return {"richest": [{"displayName": entry["user"], "points": entry["points"]} for entry in top]}
        if question == "mass":
            viewers, amounts = _listed(data.get("viewers")), _listed(data.get("amounts"))
            for viewer, amount in zip(viewers, amounts):
                name, platform, user_id = _who(viewer)
                await bank.add(name, _whole(amount), platform, user_id)
            return {"count": min(len(viewers), len(amounts))}
        if question not in QUESTIONS:
            raise ValueError(f"Stream Avatars doesn't ask {question!r}")
        name, platform, user_id = _who(data.get("viewer"))
        amount = _whole(data.get("amount"))
        if question == "deposit":
            return {"balance": await bank.add(name, amount, platform, user_id)}
        if question == "set":
            return {"balance": await bank.set(name, max(0, amount), platform, user_id)}
        if question == "withdraw":
            ok = await bank.spend(name, amount, platform, user_id)
            return {"ok": ok, "balance": await bank.get(name, platform, user_id)}
        return {"balance": await bank.get(name, platform, user_id)}


def _who(viewer: Any) -> tuple[str, str, str]:
    """(name, platform, user_id) of the script's viewer."""
    viewer = viewer if isinstance(viewer, dict) else {"id": viewer}
    raw = str(viewer.get("id") or "").strip()
    platform = str(viewer.get("platform") or "").strip().casefold()
    user_id = raw
    if raw and not raw.isdigit() and raw[0] in PREFIXES:
        platform = platform or PREFIXES[raw[0]]
        user_id = raw[1:]
    return str(viewer.get("name") or "").strip(), platform or "twitch", user_id


def _listed(value: Any) -> list[Any]:
    """A Lua array as Stream Avatars' json.serialize may write it: a list, or an object with keys "1", "2", ..."""
    if isinstance(value, dict):
        return [value[key] for key in sorted(value, key=lambda key: _whole(key))]
    return list(value) if isinstance(value, list) else []


def _whole(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default
