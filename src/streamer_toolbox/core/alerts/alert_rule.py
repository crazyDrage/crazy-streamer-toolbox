from dataclasses import dataclass, replace
from typing import Any

from streamer_toolbox.core.alerts import alert_starters
from streamer_toolbox.core.alerts.alert import Alert
from streamer_toolbox.core.alerts.alert_input import AlertInput
from streamer_toolbox.core.alerts.alert_item import KINDS, AlertItem
from streamer_toolbox.core.alerts.alert_look import AlertLook
from streamer_toolbox.core.alerts.alert_variation import AlertVariation
from streamer_toolbox.core.alerts.old_alert_items import old_items

SOMEONE = "Someone"  # an anonymous gifter / cheerer has no name
MESSAGE_SIZE = 26.0  # a message item starts smaller than the alert's text


@dataclass(frozen=True)
class AlertRule:
    """One alert of the Alerts tool (his round 65: his own list, not a fixed one). `id` stays when he renames it
    ("Only to: alert <id>" on a Send box), `name` is what he calls it, `inputs` what it gets each time it
    plays (AlertInput: user, amount, message, a picture, ...; its words use them as {user}). It plays when its
    event is sent (the flows in the folder Events).

    On / off, how long, how loud, the smallest amount that still gets an alert, its look (AlertLook),
    variations (a different text / picture / sound from a bigger amount on) and `items` (his round 104): what
    it shows and plays, text, picture / gif, video and sound (AlertItem), in their order.

    `event`: the event type it plays on (Overlay → Events, his round 78). Its inputs are that event's values
    (EventUsers keeps them in step); what stays the alert's own is each input's example and which is the amount."""

    id: str
    name: str = ""
    inputs: tuple[AlertInput, ...] = ()
    on: bool = False
    items: tuple[AlertItem, ...] = ()
    seconds: float = 5.0
    volume: float = 1.0
    minimum: int = 0
    look: AlertLook = AlertLook()
    variations: tuple[AlertVariation, ...] = ()  # bigger alerts from an amount on, see variation_for
    event: str = ""

    @classmethod
    def starter(cls, event: str, id_: str = "") -> "AlertRule":
        """One of the alerts the toolbox starts with ("follow", "resub", ...: alert_starters), off."""
        name, text, _, _ = alert_starters.STARTERS[event]
        inputs = alert_starters.inputs(event)
        return cls(id_ or event, name, inputs, items=default_items(inputs, text), event=event)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AlertRule":
        inputs = tuple(AlertInput.from_dict(i) for i in data.get("inputs", []) if isinstance(i, dict))
        items = tuple(AlertItem.from_dict(i) for i in data["items"] if isinstance(i, dict) and i.get("kind") in KINDS) \
            if isinstance(data.get("items"), list) else old_items(inputs, data)
        return cls(str(data["id"]), str(data.get("name", "")), inputs, bool(data.get("on", False)), items,
                   float(data.get("seconds", 5.0)), float(data.get("volume", 1.0)), int(data.get("minimum", 0)),
                   AlertLook.from_dict(data.get("look")),
                   tuple(AlertVariation.from_dict(v) for v in data.get("variations", [])),
                   str(data.get("event", "")))

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "inputs": [i.to_dict() for i in self.inputs], "on": self.on,
                "items": [i.to_dict() for i in self.items], "seconds": self.seconds, "volume": self.volume,
                "minimum": self.minimum, "look": self.look.to_dict(),
                "variations": [v.to_dict() for v in self.variations], "event": self.event}

    @property
    def title(self) -> str:
        return self.name or self.id

    @property
    def text(self) -> str:
        """What its first text item says ("" if it has none)."""
        return next((i.text for i in self.items if i.kind == "text"), "")

    @property
    def amount_input(self) -> str:
        """The name of the input that is its amount, "" if it has none."""
        return next((i.name for i in self.inputs if i.amount), "")

    @property
    def has_amount(self) -> bool:
        return bool(self.amount_input)

    @property
    def has_message(self) -> bool:
        return any(i.name == "message" for i in self.inputs)

    def input(self, name: str) -> AlertInput | None:
        return next((i for i in self.inputs if i.name == name), None)

    def examples(self) -> dict[str, Any]:
        """Its inputs' examples: what Test and the preview show."""
        return {i.name: i.value(i.example) for i in self.inputs}

    # ---- its inputs ----

    def with_inputs(self, inputs: tuple[AlertInput, ...]) -> "AlertRule":
        """With these inputs; at most one is the amount (the last one ticked wins)."""
        ticked = [i.name for i in inputs if i.amount]
        keep = ticked[-1] if ticked else ""
        return replace(self, inputs=tuple(replace(i, amount=i.name == keep) for i in inputs))

    def renamed_input(self, old: str, new: str) -> "AlertRule":
        """The input called old is called new, and {old} in its items and bigger alerts says {new}."""
        def swap(text: str) -> str:
            return text.replace("{" + old + "}", "{" + new + "}")
        return replace(self, inputs=tuple(replace(i, name=new) if i.name == old else i for i in self.inputs),
                       items=tuple(replace(i, text=swap(i.text), file=swap(i.file)) for i in self.items),
                       variations=tuple(replace(v, text=swap(v.text), image=swap(v.image), sound=swap(v.sound))
                                        for v in self.variations))

    # ---- its items ----

    def add_item(self, item: AlertItem) -> "AlertRule":
        """This alert with one more item, last in its list."""
        return replace(self, items=(*self.items, item))

    def with_item(self, index: int, item: AlertItem) -> "AlertRule":
        """This alert with the item at that place of its list set up like this."""
        return replace(self, items=(*self.items[:index], item, *self.items[index + 1:]))

    def without_item(self, index: int) -> "AlertRule":
        """This alert without the item at that place of its list."""
        return replace(self, items=(*self.items[:index], *self.items[index + 1:]))

    def moved_item(self, index: int, to: int) -> "AlertRule":
        """This alert with the item at index moved to place `to` (the others close up); out of range stays."""
        if not (0 <= index < len(self.items) and 0 <= to < len(self.items)) or index == to:
            return self
        items = list(self.items)
        items.insert(to, items.pop(index))
        return replace(self, items=tuple(items))

    # ---- playing it ----

    def wants(self, values: dict[str, Any]) -> bool:
        """On, and the amount (if it has one) is big enough."""
        return self.on and (not self.has_amount or _number(values.get(self.amount_input)) >= self.minimum)

    def variation_for(self, amount: Any) -> AlertVariation | None:
        """The variation with the highest "from" that the amount reaches, None if it reaches none."""
        reached = [v for v in self.variations if _number(amount) >= v.minimum]
        return max(reached, key=lambda v: v.minimum) if reached else None

    def alert_for(self, given: dict[str, Any]) -> Alert:
        """The alert with these values for its inputs ({user}, {amount}, ...; anything else given can be said
        too). An empty user is "Someone". {amount} is its amount input's value, whatever that is called. A bigger
        alert's text, picture and sound take the place of its first text, picture / video and sound item's (one
        is added if it has none)."""
        values = {k: v for k, v in given.items() if isinstance(v, (str, int, float))}
        for spec in self.inputs:
            values[spec.name] = spec.value(given.get(spec.name))
        if "user" in values and not str(values["user"]).strip():
            values["user"] = SOMEONE
        amount = values.get(self.amount_input, "") if self.has_amount else ""
        values.setdefault("amount", amount)
        values.setdefault("message", "")
        items = self._bigger(self.variation_for(amount)) if self.has_amount else self.items
        views = []
        first_text = ""
        for index, item in enumerate(items):
            if item.kind == "text":
                said = _fill(item.text, values)
                if said:
                    first_text = first_text or said
                    views.append(item.view(index, said, ""))
                continue
            file = _fill(item.file, values).strip('"') or self._given(item.kind, values)
            if file:
                views.append(item.view(index, "", file))
        return Alert(first_text, "", "", self.seconds, self.volume, (str(values.get("user", "")), str(amount)),
                     str(values.get("message", "")), self.look, tuple(views), self.id)

    def _bigger(self, bigger: AlertVariation | None) -> tuple[AlertItem, ...]:
        """Its items with a bigger alert's own text, picture and sound in place of the first ones."""
        items = list(self.items)
        if bigger is None:
            return tuple(items)
        for kinds, value, field, new in ((("text",), bigger.text, "text", AlertItem("text")),
                                         (("picture", "video"), bigger.image, "file", AlertItem("picture")),
                                         (("sound",), bigger.sound, "file", AlertItem("sound"))):
            if not value:
                continue
            place = next((n for n, item in enumerate(items) if item.kind in kinds), None)
            if place is None:
                items.insert(0, replace(new, **{field: value}))
            else:
                items[place] = replace(items[place], **{field: value})
        return tuple(items)

    def _given(self, kind: str, values: dict[str, Any]) -> str:
        """The file a picture / sound input got, for an item without a file of its own."""
        wanted = "sound" if kind == "sound" else "picture"
        return next((str(values[i.name]).strip().strip('"') for i in self.inputs
                     if i.kind == wanted and str(values.get(i.name) or "").strip()), "")


def _fill(template: str, values: dict[str, Any]) -> str:
    for key, value in values.items():
        template = template.replace("{" + key + "}", str(value))
    return template.strip()


def default_items(inputs: tuple[AlertInput, ...], text: str = "") -> tuple[AlertItem, ...]:
    """The items an alert starts with (his round 104): a picture, a sound and its text; their message too if it
    has a message input."""
    items = (AlertItem("picture"), AlertItem("sound"), AlertItem("text", text=text))
    if any(i.name == "message" for i in inputs):
        items = (*items, AlertItem("text", text="{message}", size=MESSAGE_SIZE))
    return items


def _number(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
