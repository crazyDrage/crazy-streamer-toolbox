"""An alert file from before round 104 as items. Then an alert had one text, picture and sound of its own and
"pieces" of its words stacked below (or above) the picture or placed on it (x / y in percent of the picture).
Now everything is an item (AlertItem) and a placed one sits on the canvas, so a piece on the picture gets the
canvas spot it had: the picture's box is worked out like the overlay drew it (its file's own size, the alert's
picture height and place), and the picture itself becomes a free item there."""
from pathlib import Path
from typing import Any

from streamer_toolbox.core.alerts.alert_input import AlertInput
from streamer_toolbox.core.alerts.alert_item import AlertItem
from streamer_toolbox.core.files.file_types import VIDEO_TYPES

WIDE, HIGH = 1920.0, 1080.0
PADDING = HIGH * 0.05  # the overlay's space at the top and bottom of the screen
MOST_WIDE = WIDE * 0.8  # a picture was at most 80 % of the screen wide
OLD_HEIGHT = 45.0  # the old picture height that meant "its own size, at most this high"
GAP = 12.0  # between the picture and the words
OLD_PIECES = {"text": "", "name": "{user}", "amount": "{amount}", "message": "{message}", "picture": ""}


def old_items(inputs: tuple[AlertInput, ...], data: dict[str, Any]) -> tuple[AlertItem, ...]:
    look = data.get("look") or {}
    text = str(data.get("text", ""))
    size = _number(look.get("text_size"), 44.0)
    # a piece that said nothing (only spaces) showed nothing: it isn't kept
    pieces = [p for p in _old_pieces(inputs, data)
              if p["kind"] == "picture" or (str(p.get("text") or "") or OLD_PIECES[p["kind"]] or text).strip()]
    image = str(data.get("image", "")).strip()
    sound = str(data.get("sound", "")).strip()
    over = [p for p in pieces if p.get("on_picture") and image]
    stack = [_item(p, text, size) for p in pieces if p not in over]
    items: list[AlertItem] = []
    if sound:
        items.append(AlertItem("sound", file=sound))
    if not image:
        return (*items, *stack)
    kind = _kind(image)
    if not over:
        picture = AlertItem(kind, file=image)
        if _number(look.get("picture_height"), OLD_HEIGHT) != OLD_HEIGHT:
            picture = AlertItem(kind, file=image, size=round(_picture_box(image, look)[1], 1))
        above = look.get("text_place") == "above"
        return (*items, *stack, picture) if above else (*items, picture, *stack)
    # pieces on the picture: the picture is placed where it was, and so is each piece
    width, height = _picture_box(image, look)
    stack_height = sum((i.size or size) * 1.3 + 6 if i.kind == "text" else (i.size or 150) + 6 for i in stack)
    middle_x, top = _picture_top_left(look, height, stack_height)
    left = middle_x - width / 2
    items.append(AlertItem(kind, file=image, free=True, x=_percent(middle_x, WIDE), y=_percent(top, HIGH),
                           size=round(height, 1)))
    items.extend(stack)
    for piece in over:
        spot_x = left + _number(piece.get("x"), 50) / 100 * width
        spot_y = top + _number(piece.get("y"), 50) / 100 * height
        item = _item(piece, text, size)
        items.append(AlertItem.from_dict({**item.to_dict(), "free": True, "x": _percent(spot_x, WIDE),
                                          "y": _percent(spot_y, HIGH),
                                          "width": round(_number(piece.get("width"), 0) * width / WIDE, 1)}))
    return tuple(items)


def _item(piece: dict[str, Any], text: str, size: float) -> AlertItem:
    """A piece that stays in the list: a text item with what it said, a picture piece a picture / video item."""
    kind = str(piece["kind"])
    if kind == "picture":
        file = str(piece.get("file", ""))
        return AlertItem(_kind(file), file=file, size=_number(piece.get("size"), 0), align=_align(piece))
    words = str(piece.get("text") or "") or OLD_PIECES[kind] or text
    own = _number(piece.get("size"), 0)
    if not own and kind == "message":
        own = float(round(size * 0.6))  # the message was smaller than the rest
    return AlertItem("text", text=words, size=own, color=str(piece.get("color", "")), align=_align(piece),
                     lines=int(_number(piece.get("lines"), 0)))


def _old_pieces(inputs: tuple[AlertInput, ...], data: dict[str, Any]) -> list[dict[str, Any]]:
    """Its "pieces" list as it is. Older files had "parts": one entry per kind with a "shown" switch, and a kind
    that wasn't in it had its default (the text line and the message shown). Files from before there were
    pieces: "with_message": false = no message piece; a look with text_place "over" = the text line sits on the
    picture at its text_x / text_y."""
    if "pieces" in data:
        return [p for p in data["pieces"] if isinstance(p, dict) and p.get("kind") in OLD_PIECES]
    old = {p["key"]: p for p in data.get("parts", []) if isinstance(p, dict) and p.get("key") in OLD_PIECES}
    look = data.get("look") or {}
    has_message = any(i.name == "message" for i in inputs)
    if "message" not in old and data.get("with_message") is False:
        old["message"] = {"shown": False}
    if "text" not in old and look.get("text_place") == "over":
        old["text"] = {"on_picture": True, "x": look.get("text_x", 50), "y": look.get("text_y", 50)}
    usual = {"text", "message"} if has_message else {"text"}
    fits = {"amount": any(i.amount for i in inputs), "message": has_message}
    return [{**old.get(kind, {}), "kind": kind} for kind in OLD_PIECES
            if old.get(kind, {}).get("shown", kind in usual) and fits.get(kind, True)]


def _picture_box(image: str, look: dict[str, Any]) -> tuple[float, float]:
    """How wide and high the overlay drew the picture, in canvas pixels."""
    own = _own_size(image)
    aspect = own[0] / own[1] if own else 16 / 9
    set_height = _number(look.get("picture_height"), OLD_HEIGHT)
    if set_height != OLD_HEIGHT:  # exactly that high, unless the screen's width holds it
        height = min(set_height / 100 * HIGH, MOST_WIDE / aspect)
    else:  # its own size, at most 45 % high and 80 % wide
        height = min(own[1] if own else HIGH * OLD_HEIGHT / 100, HIGH * OLD_HEIGHT / 100, MOST_WIDE / aspect)
    return height * aspect, height


def _picture_top_left(look: dict[str, Any], height: float, stack: float) -> tuple[float, float]:
    """The middle of the picture's top edge: where the whole alert (picture and the words stacked with it) sat."""
    whole = height + (stack + GAP if stack else 0)
    above = look.get("text_place") == "above" and stack
    place = look.get("place", "top")
    if place == "free":
        x = _number(look.get("screen_x"), 50) / 100 * WIDE
        top = _number(look.get("screen_y"), 50) / 100 * HIGH - whole / 2
    else:
        x = WIDE / 2
        top = PADDING if place not in ("center", "bottom") else \
            (HIGH - whole) / 2 if place == "center" else HIGH - PADDING - whole
    return x, top + (whole - height if above else 0)


def _own_size(image: str) -> tuple[int, int] | None:
    try:
        from PIL import Image
        with Image.open(Path(image.strip('"'))) as picture:
            return picture.size
    except Exception:  # no Pillow, a video, a file that isn't there: guessed
        return None


def _kind(file: str) -> str:
    ending = Path(file.strip('"')).suffix.casefold()
    return "video" if ending in VIDEO_TYPES and ending != ".gif" else "picture"


def _align(piece: dict[str, Any]) -> str:
    return str(piece.get("align") or "center")


def _percent(value: float, whole: float) -> float:
    return round(value / whole * 100, 2)


def _number(value: Any, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback
