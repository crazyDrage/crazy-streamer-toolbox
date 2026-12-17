from typing import Any

from streamer_toolbox.core.data.box_value import to_bool


def text_lines(text: Any, skip_empty: Any = True, trim: Any = True) -> list[str]:
    """The lines of a text (Windows, Mac and Linux line ends alike): each without the spaces around it when trim,
    without the empty ones when skip_empty (his 12-14: Split lines, Read lines)."""
    lines = str(text if text is not None else "").splitlines()
    if to_bool(trim):
        lines = [line.strip() for line in lines]
    return [line for line in lines if line.strip()] if to_bool(skip_empty) else lines
