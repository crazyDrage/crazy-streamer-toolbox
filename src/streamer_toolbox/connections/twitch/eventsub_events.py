"""The EventSub subscriptions the toolbox makes and how each Twitch event becomes a toolbox event (its data is
what a flow's Start box gives). Keep EVENT_FIELDS (core/events/event_fields.py) in step with to_event()."""
from typing import Any

from streamer_toolbox.core.events.chat_command import chat_command
from streamer_toolbox.core.events.event_fields import CHAT_ROLES as ROLES

REDEMPTION = "channel.channel_points_custom_reward_redemption.add"
CHAT_MESSAGE = "channel.chat.message"
CHAT_DELETED = "channel.chat.message_delete"  # a moderator removed one message
CHAT_USER_CLEARED = "channel.chat.clear_user_messages"  # a ban or timeout: all of one chatter's messages go
CHAT_CLEARED = "channel.chat.clear"  # the whole chat was cleared
BITS_USED = "channel.bits.use"  # a cheer, a Power-up or a combo; only the Power-ups become an event here
SUSPICIOUS_MESSAGE = "channel.suspicious_user.message"  # someone Twitch or a mod flagged wrote in chat
# why Twitch flags a chatter, the heaviest first: `reason` is the first of these that the message names
SUSPICIOUS_REASONS = ("ban_evader", "banned_in_shared_channel", "manually_added")
_SUSPICIOUS_STATUS = {"active_monitoring": "monitored", "restricted": "restricted"}
# a shared chat (a collab, his 12-01): the channel joined or started one, the channels in it changed, it left
SHARED_CHAT = {"channel.shared_chat.begin": "twitch.shared_chat_start",
               "channel.shared_chat.update": "twitch.shared_chat_change",
               "channel.shared_chat.end": "twitch.shared_chat_end"}
POWER_UPS = ("message_effect", "celebration", "gigantify_an_emote", "combo")  # combo: a Bits combo (his 12-27)
_BADGE_ROLES = {"broadcaster": "broadcaster", "moderator": "mod", "lead_moderator": "mod", "vip": "vip",
                "subscriber": "sub", "founder": "sub"}


def subscriptions(user_id: str) -> list[tuple[str, str, dict[str, str]]]:
    """(type, version, condition) of every subscription. Some fail for some channels (e.g. subs and cheers
    before affiliate); those are skipped, the others still work."""
    me = {"broadcaster_user_id": user_id}
    reader = {**me, "user_id": user_id}
    return [(REDEMPTION, "1", me), (CHAT_MESSAGE, "1", reader), (CHAT_DELETED, "1", reader),
            (CHAT_USER_CLEARED, "1", reader), (CHAT_CLEARED, "1", reader),
            ("channel.follow", "2", {**me, "moderator_user_id": user_id}),
            ("channel.subscribe", "1", me), ("channel.subscription.gift", "1", me),
            ("channel.subscription.message", "1", me), ("channel.cheer", "1", me),
            ("channel.raid", "1", {"to_broadcaster_user_id": user_id}),
            ("stream.online", "1", me), ("stream.offline", "1", me), ("channel.ad_break.begin", "1", me),
            (BITS_USED, "1", me), (SUSPICIOUS_MESSAGE, "1", {**me, "moderator_user_id": user_id}),
            *((kind, "1", me) for kind in SHARED_CHAT)]


def to_event(kind: str, e: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """A Twitch notification as (toolbox event, data); None for one the toolbox leaves out."""
    user = {"user": e.get("user_name") or "", "user_login": e.get("user_login") or "",
            "user_id": e.get("user_id") or ""}
    nobody = {"user": "", "user_login": "", "user_id": ""}  # an anonymous gift or cheer
    if kind == REDEMPTION:
        reward = e.get("reward", {})
        return "twitch.redeem", {
            "reward": reward.get("title", ""), "reward_id": reward.get("id", ""), "cost": reward.get("cost", 0),
            **user, "input": e.get("user_input", ""), "redemption_id": e.get("id", "")}
    if kind == CHAT_MESSAGE:
        # shared chat in a collab (his 12-01): the other channels' messages come too, with where they were
        # written. A trigger leaves them out unless it says so (FlowTrigger: the "shared" key)
        source = e.get("source_broadcaster_user_id")
        shared = bool(source) and source != e.get("broadcaster_user_id")
        badges = (e.get("source_badges") if shared else None) or e.get("badges") or []  # their role over there
        written = (e.get("message") or {}).get("text", "")
        text = written.strip()
        command, args = chat_command(text)
        return "twitch.chat", {
            "message": text, "command": command, "args": args,
            "user": e.get("chatter_user_name", ""), "user_login": e.get("chatter_user_login", ""),
            "message_id": e.get("message_id", ""), "role": role(badges),
            # Twitch's badge lists as it sent them (his 12-07: "as raw as possible"), [{"set_id", "id", "info"}]:
            # every badge, also the ones role leaves out (a bot can be mod and VIP). source_badges = their badges
            # in the channel a shared chat message was written in (Twitch: null outside shared chat -> [])
            "badges": _raw_list(e.get("badges")), "source_badges": _raw_list(e.get("source_badges")),
            "user_id": e.get("chatter_user_id", ""), "color": e.get("color", ""),
            "emotes": emotes(e.get("message") or {}, len(written) - len(written.lstrip())),
            "channel": (e.get("source_broadcaster_user_name") if shared else e.get("broadcaster_user_name")) or "",
            "channel_login": (e.get("source_broadcaster_user_login") if shared
                              else e.get("broadcaster_user_login")) or "",
            "channel_id": (source if shared else e.get("broadcaster_user_id")) or "",
            "shared": shared}
    if kind == CHAT_DELETED:
        return "twitch.chat_deleted", {"user": e.get("target_user_name", ""),
                                       "user_login": e.get("target_user_login", ""),
                                       "user_id": e.get("target_user_id", ""), "message_id": e.get("message_id", "")}
    if kind == CHAT_USER_CLEARED:
        return "twitch.chat_deleted", {"user": e.get("target_user_name", ""),
                                       "user_login": e.get("target_user_login", ""),
                                       "user_id": e.get("target_user_id", ""), "message_id": ""}
    if kind == CHAT_CLEARED:
        return "twitch.chat_deleted", {"user": "", "user_login": "", "user_id": "", "message_id": ""}
    if kind == "channel.follow":
        return "twitch.follow", {**user, "followed_at": e.get("followed_at") or ""}
    if kind == "channel.subscribe":
        return "twitch.sub", {**user, "tier": _tier(e), "gift": bool(e.get("is_gift"))}
    if kind == "channel.subscription.message":
        return "twitch.resub", {**user, "tier": _tier(e), "months": e.get("cumulative_months", 0),
                                "message": (e.get("message") or {}).get("text", "")}
    if kind == "channel.subscription.gift":
        anonymous = bool(e.get("is_anonymous"))
        return "twitch.gift", {**(nobody if anonymous else user),
                               "amount": e.get("total", 0), "tier": _tier(e), "anonymous": anonymous}
    if kind == "channel.cheer":
        anonymous = bool(e.get("is_anonymous"))
        return "twitch.cheer", {**(nobody if anonymous else user),
                                "bits": e.get("bits", 0), "message": e.get("message", ""), "anonymous": anonymous}
    if kind == "channel.raid":
        return "twitch.raid", {"user": e.get("from_broadcaster_user_name", ""),
                               "user_login": e.get("from_broadcaster_user_login", ""),
                               "user_id": e.get("from_broadcaster_user_id", ""), "viewers": e.get("viewers", 0)}
    if kind == "stream.online":
        return "twitch.online", {"type": e.get("type", "live")}
    if kind == "stream.offline":
        return "twitch.offline", {}
    if kind == "channel.ad_break.begin":
        return "twitch.ad_break", {"seconds": e.get("duration_seconds", 0), "automatic": bool(e.get("is_automatic"))}
    if kind in SHARED_CHAT:
        return SHARED_CHAT[kind], shared_chat(e, kind != "channel.shared_chat.end")
    if kind == BITS_USED:
        if e.get("type") not in ("power_up", "combo"):  # a cheer comes as channel.cheer too: Cheer (bits) has it
            return None
        power = e.get("power_up") or {}
        kind_of = "combo" if e.get("type") == "combo" else power.get("type") or ""
        return "twitch.power_up", {**user, "bits": e.get("bits", 0), "kind": kind_of,
                                   "message": (e.get("message") or {}).get("text") or "",
                                   "emote": (power.get("emote") or {}).get("name") or ""}
    if kind == SUSPICIOUS_MESSAGE:
        reasons = [str(reason) for reason in e.get("types") or []]
        message = e.get("message") or {}
        return "twitch.suspicious_user", {
            **user, "message": message.get("text") or "", "message_id": message.get("message_id") or "",
            "reason": next((reason for reason in SUSPICIOUS_REASONS if reason in reasons), "".join(reasons[:1])),
            "reasons": reasons, "ban_evader": e.get("ban_evasion_evaluation") or "unknown",
            "status": _SUSPICIOUS_STATUS.get(e.get("low_trust_status") or "", "none")}
    return None


def shared_chat(e: dict[str, Any], active: bool) -> dict[str, Any]:
    """A shared chat event as the box Shared chat gives it (SharedChatLookup): the other channels in it (not this
    one), the host; at the end none and active false."""
    me = e.get("broadcaster_user_id")
    others = [p for p in e.get("participants") or [] if isinstance(p, dict) and p.get("broadcaster_user_id") != me]
    return {"active": active,
            "channels": [str(p.get("broadcaster_user_name") or p.get("broadcaster_user_login") or "") for p in others]
            if active else [],
            "channel_logins": [str(p.get("broadcaster_user_login") or "") for p in others] if active else [],
            "host": str(e.get("host_broadcaster_user_name") or "") if active else "",
            "host_login": str(e.get("host_broadcaster_user_login") or "") if active else "",
            "session_id": str(e.get("session_id") or "")}


def emotes(message: dict[str, Any], cut: int = 0) -> list[dict[str, Any]]:
    """The Twitch emotes in a chat message: [{"name", "id", "start", "end"}], start and end = where the emote's
    name sits in the text (end is its last letter). Twitch sends the message in fragments (text, emote,
    mention, ...) that make up the text in order. cut: how many letters the toolbox trimmed off the front."""
    found, at = [], 0
    for fragment in message.get("fragments") or []:
        if not isinstance(fragment, dict):
            continue
        name = str(fragment.get("text") or "")
        emote = fragment.get("emote") if isinstance(fragment.get("emote"), dict) else None
        if fragment.get("type") == "emote" and emote and emote.get("id") and at >= cut:
            found.append({"name": name, "id": str(emote["id"]), "start": at - cut, "end": at - cut + len(name) - 1})
        at += len(name)
    return found


def _raw_list(value: Any) -> list[Any]:
    return list(value) if isinstance(value, list) else []


def role(badges: list[dict[str, Any]]) -> str:
    """The highest of broadcaster / mod / vip / sub a chatter's badges show, else viewer."""
    found = [_BADGE_ROLES[b.get("set_id", "")] for b in badges if b.get("set_id") in _BADGE_ROLES]
    return max(found, key=ROLES.index, default="viewer")


def _tier(e: dict[str, Any]) -> int:
    """Twitch sends "1000" / "2000" / "3000"; flows get 1 / 2 / 3."""
    try:
        return int(str(e.get("tier", "1000"))) // 1000
    except ValueError:
        return 1
