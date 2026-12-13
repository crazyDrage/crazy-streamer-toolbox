from typing import Any


class ListWithValues(list):
    """A box's result that is a list and has more values besides (his 12-12: Remove at position gives the new list
    and the value it took out, "I don't want to create a seperate box for that"): ${box.n1} is the list, as it was,
    and ${box.n1.removed} one of the values (box_wire.field_of)."""

    def __init__(self, items: Any = (), values: dict[str, Any] | None = None) -> None:
        super().__init__(items)
        self.values = dict(values or {})
