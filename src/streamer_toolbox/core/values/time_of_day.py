import re
from typing import Any

TIME = re.compile(r"(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?")


def parse_time_of_day(value: Any) -> tuple[int, int, int]:
    """A time of day as (hour, minute, second): "20:00", "8:05", "20:00:30" (also with dots, 20.00). ValueError
    with words for anything else (his 12-24: the input kind Time)."""
    text = str(value if value is not None else "").strip()
    found = TIME.fullmatch(text)
    if not found:
        raise ValueError(f"{text!r} is not a time of day like 20:00" if text else "which time? (it is empty)")
    hour, minute, second = int(found[1]), int(found[2]), int(found[3] or 0)
    if hour > 23 or minute > 59 or second > 59:
        raise ValueError(f"{text!r} is not a time of day like 20:00")
    return hour, minute, second


def time_of_day_text(value: Any) -> str:
    """The time as the Time kind keeps it: 20:00, or 20:00:30 with seconds."""
    hour, minute, second = parse_time_of_day(value)
    return f"{hour:02d}:{minute:02d}" + (f":{second:02d}" if second else "")
