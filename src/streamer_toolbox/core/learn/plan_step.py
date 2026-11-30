from dataclasses import dataclass


@dataclass(frozen=True)
class PlanStep:
    """One step of a practice as it is kept (PracticePlan): its title, what to do (Markdown), a tip shown under
    its checklist (empty: none) and its parts, the keys of what it builds (FlowParts: "box|n1", "set|n1|highest",
    "wire|start|out|n1|", ...)."""

    title: str
    text: str = ""
    parts: tuple[str, ...] = ()
    hint: str = ""

    def to_data(self) -> dict:
        data = {"title": self.title, "text": self.text, "parts": list(self.parts)}
        if self.hint:
            data["hint"] = self.hint
        return data

    @classmethod
    def from_data(cls, data: dict) -> "PlanStep":
        return cls(str(data.get("title", "")), str(data.get("text", "")),
                   tuple(str(p) for p in data.get("parts", [])), str(data.get("hint", "")))
