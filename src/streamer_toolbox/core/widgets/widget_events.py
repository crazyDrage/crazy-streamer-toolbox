"""Toolbox events in StreamElements' words: what a custom widget's code gets in onEventReceived as
obj.detail.listener and obj.detail.event. Keep in step with EVENT_FIELDS (what the toolbox events hold)."""
import re
import time
from html import escape
from typing import Any

SOMEONE = "Anonymous"  # StreamElements' name for a gifter / cheerer without one
# a chat role of the toolbox → Twitch's badge name
BADGES = {"sub": "subscriber", "vip": "vip", "mod": "moderator", "broadcaster": "broadcaster"}
TEST_CHAT = "Hello from the toolbox!"
COMMON = {"follow": "twitch.follow", "sub": "twitch.sub", "resub": "twitch.resub", "gift": "twitch.gift",
          "raid": "twitch.raid", "chat": "twitch.chat"}
EMOTE_URL = "https://static-cdn.jtvnw.net/emoticons/v2/{id}/default/dark/{size}"  # Twitch's own emote pictures
TWITCH_EMOTE = re.compile(r"static-cdn\.jtvnw\.net/emoticons/v2/([^/]+)/")  # an emote's id in its address

# Test buttons: listener → (its name in the tool, an example event)
TEST_EVENTS: dict[str, tuple[str, dict[str, Any]]] = {
    "follower-latest": ("Follow", {"type": "follower", "name": "TestViewer"}),
    "subscriber-latest": ("Sub", {"type": "subscriber", "name": "TestViewer", "amount": 3, "tier": "1000",
                                  "message": "three months!", "gifted": False}),
    "cheer-latest": ("Cheer", {"type": "cheer", "name": "TestViewer", "amount": 100, "message": "take my bits"}),
    "raid-latest": ("Raid", {"type": "raid", "name": "TestViewer", "amount": 42}),
    "tip-latest": ("Tip", {"type": "tip", "name": "TestViewer", "amount": 5, "message": "for snacks",
                           "userCurrency": "EUR"}),
    "message": ("Chat message", {}),  # filled by chat_message, so its time is now
}


def se_event(kind: str, data: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """(listener, event) for a toolbox event, None for one StreamElements has no word for (and shared chat: the
    other channel's messages, his 12-01; a flow can still send them to a widget)."""
    if data.get("shared") is True:
        return None
    if kind == "donation":  # Twitch's Bits come as twitch.cheer too (never both)
        return None if data.get("platform") == "twitch" else donation_event(data)
    if kind in COMMON:  # a common event from another platform, in the words of Twitch's (never both)
        if data.get("platform") == "twitch":
            return None
        kind = COMMON[kind]
    name = str(data.get("user") or SOMEONE)
    if kind == "twitch.follow":
        return "follower-latest", {"type": "follower", "name": name}
    if kind == "twitch.sub" and data.get("platform") == "youtube":  # a new member: StreamElements' YouTube word
        return "sponsor-latest", {"type": "sponsor", "name": name, "amount": 1, "tier": str(data.get("tier") or ""),
                                  "message": "", "gifted": bool(data.get("gift"))}
    if kind == "twitch.sub":
        return "subscriber-latest", {"type": "subscriber", "name": name, "amount": 1, "tier": _tier(data),
                                     "message": "", "gifted": bool(data.get("gift"))}
    if kind == "twitch.resub":
        return "subscriber-latest", {"type": "subscriber", "name": name, "amount": data.get("months", 1),
                                     "tier": _tier(data), "message": str(data.get("message") or ""), "gifted": False}
    if kind == "twitch.gift":  # the gifter's event: StreamElements calls the first one of a gift train bulkGifted
        return "subscriber-latest", {"type": "subscriber", "name": name, "sender": name,
                                     "amount": data.get("amount", 1), "tier": _tier(data), "message": "",
                                     "bulkGifted": True}
    if kind == "twitch.cheer":
        return "cheer-latest", {"type": "cheer", "name": name, "amount": data.get("bits", 0),
                                "message": str(data.get("message") or "")}
    if kind == "twitch.raid":
        return "raid-latest", {"type": "raid", "name": name, "amount": data.get("viewers", 0)}
    if kind == "tip":
        return "tip-latest", {"type": "tip", "name": name, "amount": data.get("amount", 0),
                              "message": str(data.get("message") or ""),
                              "userCurrency": str(data.get("currency") or "")}
    if kind == "twitch.chat":
        return "message", chat_message(name, str(data.get("user_login") or name).casefold(),
                                       str(data.get("message") or ""), str(data.get("message_id") or ""),
                                       str(data.get("role") or "viewer"), str(data.get("user_id") or ""),
                                       str(data.get("color") or ""),
                                       data.get("emotes") or dict_emotes(str(data.get("message") or ""),
                                                                         data.get("emoji_dict")),
                                       str(data.get("platform") or "twitch"))
    if kind == "twitch.chat_deleted":  # one message; or every message of a chatter; or (no user) the whole chat
        if data.get("message_id"):
            return "delete-message", {"msgId": str(data["message_id"])}
        return "delete-messages", {"userId": str(data.get("user_id") or "")}
    return None


def donation_event(data: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """A donation (his 12-27: one name for every platform) in StreamElements' words, which have none for it: Bits
    are a cheer, a YouTube Super Chat or Sticker a superchat, anything else a tip."""
    name = str(data.get("user") or SOMEONE)
    message = str(data.get("message") or "")
    currency = str(data.get("currency") or "")
    if data.get("platform") == "twitch" or currency.casefold() == "bits":
        return "cheer-latest", {"type": "cheer", "name": name, "amount": data.get("amount", 0), "message": message}
    kind = "superchat" if data.get("platform") == "youtube" else "tip"
    return f"{kind}-latest", {"type": kind, "name": name, "amount": data.get("amount", 0), "message": message,
                              "userCurrency": currency}


def chat_message(name: str, login: str, text: str, message_id: str = "", role: str = "viewer",
                 user_id: str = "", color: str = "", emotes: list[dict[str, Any]] | None = None,
                 service: str = "twitch") -> dict[str, Any]:
    """A chat message as StreamElements hands it to a widget: the fields chat widgets and helper libraries
    (se-tools) read, with Twitch's tags that say who it is (badges, mod, user-id), and its Twitch emotes
    (twitch.chat's `emotes`): in the tags the way Twitch's chat writes them ("id:start-end"), as a list with
    the pictures' addresses, and in renderedText as pictures."""
    badge = BADGES.get(role, "")
    emotes = [emote for emote in emotes or [] if isinstance(emote, dict) and emote.get("id")]
    places: dict[str, list[str]] = {}
    for emote in emotes:
        places.setdefault(str(emote["id"]), []).append(f"{emote['start']}-{emote['end']}")
    tags = {"badges": f"{badge}/1" if badge else "", "color": color, "display-name": name,
            "emotes": "/".join(f"{emote_id}:{','.join(spots)}" for emote_id, spots in places.items()),
            "id": message_id, "mod": "1" if role == "mod" else "0", "subscriber": "1" if role == "sub" else "0",
            "user-id": user_id, "room-id": "", "user-type": "mod" if role == "mod" else ""}
    badges = [{"type": badge, "version": "1", "url": "", "description": badge}] if badge else []
    listed = [{"type": "twitch", "name": str(emote.get("name") or ""), "id": str(emote["id"]), "gif": False,
               "urls": {size: emote["url"] for size in ("1", "2", "4")} if emote.get("url") else
               {"1": EMOTE_URL.format(id=emote["id"], size="1.0"),
                "2": EMOTE_URL.format(id=emote["id"], size="2.0"),
                "4": EMOTE_URL.format(id=emote["id"], size="3.0")},
               "start": emote["start"], "end": emote["end"]} for emote in emotes]
    return {"service": service, "renderedText": _rendered(text, listed),
            "data": {"time": int(time.time() * 1000), "tags": tags, "nick": login, "userId": user_id,
                     "displayName": name, "displayColor": color, "badges": badges, "channel": "", "text": text,
                     "isAction": False, "emotes": listed, "msgId": message_id}}


def dict_emotes(text: str, emoji: Any) -> list[dict[str, Any]]:
    """A chat event's emoji dictionary (emoji_dict, his 11-16) as Twitch's list of emotes: each whole word of
    the text that is in it, where it is, with its picture (`url`, maybe one kept on this PC) and Twitch's id
    when the address is Twitch's (else its name), for widgets that read StreamElements' emotes."""
    if not isinstance(emoji, dict) or not emoji:
        return []
    found = []
    for word in re.finditer(r"\S+", text):
        address = str(emoji.get(word.group()) or "").strip()
        if address:
            twitch = TWITCH_EMOTE.search(address)
            found.append({"name": word.group(), "id": twitch.group(1) if twitch else word.group(),
                          "start": word.start(), "end": word.end() - 1, "url": address})
    return found


def _rendered(text: str, emotes: list[dict[str, Any]]) -> str:
    """The message as HTML: the viewer's words escaped, each emote as its picture."""
    html, at = "", 0
    for emote in sorted(emotes, key=lambda one: one["start"]):
        if emote["start"] < at or emote["end"] >= len(text):
            continue
        urls = emote["urls"]
        html += escape(text[at:emote["start"]]) + (
            f'<img src="{urls["1"]}" srcset="{urls["1"]} 1x, {urls["2"]} 2x, {urls["4"]} 4x" '
            f'title="{escape(emote["name"])}" class="emote">')
        at = emote["end"] + 1
    return html + escape(text[at:])


def test_event(listener: str, text: str = "", channel: dict[str, str] | None = None) -> dict[str, Any]:
    """A Test button's event. A chat message with `text` is sent as the streamer (the channel's name and Twitch
    id), so a widget's chat commands that only the streamer may use can be tried; without text it's a viewer."""
    if listener == "message":
        if str(text).strip() and channel:
            name = channel.get("username") or "Streamer"
            return chat_message(name, name.casefold(), str(text).strip(), "test-message", "broadcaster",
                                channel.get("providerId", ""))
        return chat_message("TestViewer", "testviewer", str(text).strip() or TEST_CHAT, "test-message")
    return dict(TEST_EVENTS[listener][1])


def _tier(data: dict[str, Any]) -> str:
    """Flows have tier 1 / 2 / 3; StreamElements keeps Twitch's "1000" / "2000" / "3000"."""
    try:
        return str(int(data.get("tier", 1)) * 1000)
    except (TypeError, ValueError):
        return "1000"


# a widget input's type → the toolbox event whose StreamElements words it is sent in (se_event)
INPUT_EVENTS = {"chat": "twitch.chat", "chat_deleted": "twitch.chat_deleted", "follow": "twitch.follow",
                "sub": "twitch.sub", "resub": "twitch.resub", "gift": "twitch.gift", "donation": "donation",
                "raid": "twitch.raid", "tip": "tip", "community_gift": "twitch.gift"}


def input_listener(kind: str, values: dict[str, Any], names: tuple[str, ...]) -> str:
    """Which of the event type's StreamElements names (`names`, the first is the usual one) this one send is
    heard as: a chatter's messages all deleted at once is delete-messages, one message delete-message."""
    mapped = _mapped(kind, values)
    if mapped and kind == "donation":  # the word of where it came from (donation_event)
        return mapped[0]
    return mapped[0] if mapped and mapped[0] in names else (names[0] if names else kind)


def input_event(kind: str, values: dict[str, Any]) -> dict[str, Any]:
    """What a widget's code gets as obj.detail.event when a flow sends an event of that type (EventSender):
    StreamElements' words for its kind (a chat message with its platform as `service`), a custom input's
    fields as they are."""
    mapped = _mapped(kind, values)
    if not mapped:
        return dict(values)
    if kind == "community_gift":
        return {**mapped[1], "isCommunityGift": True}
    return mapped[1]


def _mapped(kind: str, values: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    if kind not in INPUT_EVENTS:
        return None
    if kind == "donation":  # a flow's send: from Twitch too
        return donation_event({key: value for key, value in values.items() if value not in (None, "")})
    return se_event(INPUT_EVENTS[kind], {key: value for key, value in values.items()  # a flow's send: shared or not
                                         if value not in (None, "") and key != "shared"})
