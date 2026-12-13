from dataclasses import dataclass


@dataclass(frozen=True)
class FlowInput:
    """A value the flow asks for when it runs, used in steps as ${input.<name>}. Without a default it's required
    (the Live page asks for it; SAMMI or a redeem passes it).

    `kind` is a value kind's name (ValueKinds: "sound", "image", "video", "number", "yes_no", ...): its field on
    a Live button and on the flow's box in other flows gets that kind's picker (a soundboard button picks its
    sound file). Empty = text, as before."""

    name: str
    default: str | None = None
    description: str = ""
    kind: str = ""
