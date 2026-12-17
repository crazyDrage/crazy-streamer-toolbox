import asyncio
from pathlib import Path

from streamer_toolbox.core.data.text_lines import text_lines
from streamer_toolbox.core.files.file_types import ANY_FILE
from streamer_toolbox.core.interfaces.box import Box


class ReadLinesFile(Box):
    """His 12-14: "a different box to read lines from file". Write text file's Add as a new line writes such
    files."""

    name = "read_lines"
    label = "Read lines"
    help = "Reads a text file as a list with one value per line, e.g. for For each or Random from list. Empty " \
           "lines are left out unless Skip empty lines is off"
    group = "Text files"
    flow_only = True
    files = {"path": ANY_FILE}
    labels = {"skip_empty": "Skip empty lines", "trim": "Trim spaces"}
    hints = {"trim": "takes the spaces off the start and end of each line"}

    async def run(self, path: str, skip_empty: bool = True, trim: bool = True) -> list[str]:
        # utf-8-sig: a file saved by Notepad may start with a BOM, which would stick to the first line
        text = await asyncio.to_thread(Path(str(path).strip()).read_text, encoding="utf-8-sig")
        return text_lines(text, skip_empty, trim)
