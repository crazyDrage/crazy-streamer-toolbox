from typing import Any


def point_at(value: Any, old: str, new: str) -> Any:
    """`value` with every reference to box `old`'s result (${box.old}, ${box.old.key}) pointing at `new`."""
    if isinstance(value, str):
        return value.replace(f"${{box.{old}}}", f"${{box.{new}}}").replace(f"${{box.{old}.", f"${{box.{new}.")
    if isinstance(value, dict):
        return {key: point_at(item, old, new) for key, item in value.items()}
    if isinstance(value, list):
        return [point_at(item, old, new) for item in value]
    return value


def free_id(taken: set[str]) -> str:
    """A box id no box of the flow has."""
    number = 1
    while f"n{number}" in taken:
        number += 1
    return f"n{number}"
