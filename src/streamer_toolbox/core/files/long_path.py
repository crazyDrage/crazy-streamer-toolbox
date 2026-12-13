import sys
from pathlib import Path


def long_path(path: Path) -> Path:
    """On Windows the path in its long form (\\\\?\\C:\\...), so files deeper than 260 characters can be written
    and read without Windows' "long paths" setting (off by default): an update unpacks the download inside the
    settings folder, and its deepest library files reach that. Elsewhere the path as it is."""
    if sys.platform != "win32":
        return path
    text = str(path.resolve())
    return Path(text if text.startswith("\\\\?\\") else "\\\\?\\" + text)
