import ctypes
import sys

from streamer_toolbox.core.app_name import APP_NAME

QUESTION = ("The toolbox window was closed.\n\n"
            "Keep the toolbox running in the background?\n"
            "Flows, alerts, overlays, SAMMI and the Live page on your phone keep working. Open the window again "
            "from the toolbox icon next to the clock.\n\n"
            "Yes: keep it running\n"
            "No: stop the toolbox")
YES = 6  # IDYES
MB_YESNO, MB_ICONQUESTION, MB_TOPMOST, MB_SETFOREGROUND = 0x4, 0x20, 0x40000, 0x10000


def ask_keep_running() -> bool:
    """Windows' own question box, on top of everything: True for Yes (keep running). Only on Windows; anywhere
    else there is no question (False: it stops)."""
    if sys.platform != "win32":
        return False
    return ctypes.windll.user32.MessageBoxW(None, QUESTION, APP_NAME,
                                            MB_YESNO | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND) == YES
