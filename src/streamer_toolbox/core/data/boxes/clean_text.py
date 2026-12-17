import re
import unicodedata
from urllib.parse import quote

from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.interfaces.box import Box

KINDS = {"variable": "Variable name", "line": "Line name in a box", "file": "Windows file name",
         "url": "Part of a web address (URL)", "slug": "Web name (lower-case-with-dashes)"}
GERMAN = {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}
NOT_IN_FILE_NAMES = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WINDOWS_NAMES = {"CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(1, 10)), *(f"LPT{n}" for n in range(1, 10))}
FILE_NAME_LENGTH = 255


class CleanText(Box):
    """Text made safe for a name (his 11-22: "we need a box to format to clean text ... `variable name`, `windows
    file name`, `URL string`, and maybe more", for "{OBS_SCENE_NAME} - {VST_MODEL}" as a variable name).

    variable: a-z, A-Z, 0-9 and _ (VariableStore's rule); ä → ae, é → e; everything else, spaces too, becomes
    one _. line: the same but letters of every language stay (a box's line names, LINE_NAME). file: what Windows
    refuses (< > : " / \\ | ? * and control characters) becomes _, no dot or space at the end, no CON, NUL ...
    url: every character a web address can't carry as is becomes %xx (a space %20). slug: lower case a-z, 0-9,
    words joined with -."""

    name = "clean"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Make safe name"
    help = "Makes text usable as a variable name, a file name or part of a web address"
    group = "Text"
    options = {"clean_for": fixed_choices(KINDS)}
    flow_only = True

    async def run(self, text: str, clean_for: str = "variable") -> str:
        if clean_for not in KINDS:
            raise ValueError(f"clean_for must be one of {', '.join(KINDS)}, not {clean_for!r}")
        text = str(text)
        if clean_for == "url":
            return quote(text, safe="")
        if clean_for == "file":
            cleaned = _file_name(text)
        elif clean_for == "line":
            cleaned = _joined(re.sub(r"\W+", "_", text.strip()), "_")
        elif clean_for == "slug":
            cleaned = _joined(re.sub(r"[^a-z0-9]+", "-", _ascii(text).lower()), "-")
        else:
            cleaned = _joined(re.sub(r"[^A-Za-z0-9]+", "_", _ascii(text)), "_")
        if not cleaned:
            raise ValueError(f"nothing usable is left of {text!r} for a {KINDS[clean_for].lower()}")
        return cleaned


def _ascii(text: str) -> str:
    """ä → ae, ß → ss, é → e; a letter with no plain form (日) goes."""
    text = "".join(GERMAN.get(char, char) for char in text)
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def _joined(text: str, mark: str) -> str:
    """Runs of the joining mark become one, none at the start or end."""
    return re.sub(f"{re.escape(mark)}+", mark, text).strip(mark)


def _file_name(text: str) -> str:
    name = NOT_IN_FILE_NAMES.sub("_", text.strip())[:FILE_NAME_LENGTH].rstrip(". ")
    if name.split(".")[0].upper() in WINDOWS_NAMES:
        name = f"_{name}"
    return name
