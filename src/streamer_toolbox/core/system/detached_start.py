import subprocess
import sys
from pathlib import Path

DETACHED = 0x00000008   # DETACHED_PROCESS: no console of the toolbox's
NEW_GROUP = 0x00000200  # CREATE_NEW_PROCESS_GROUP: the toolbox's Ctrl+C doesn't reach it
BREAKAWAY = 0x01000000  # CREATE_BREAKAWAY_FROM_JOB: out of a job that would end it with the toolbox


def start_detached(program: Path) -> None:
    """Starts a program that lives on by itself: closing or restarting the toolbox doesn't end it (OBS must stay
    on air). It starts in its own folder, as from its shortcut: OBS finds its files only so."""
    options = {"cwd": program.parent, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
               "stderr": subprocess.DEVNULL, "close_fds": True}
    if sys.platform != "win32":
        subprocess.Popen([str(program)], start_new_session=True, **options)
        return
    try:
        subprocess.Popen([str(program)], creationflags=DETACHED | NEW_GROUP | BREAKAWAY, **options)
    except OSError:  # in a job that doesn't let anything out (the test window's, rare): a plain start
        subprocess.Popen([str(program)], creationflags=DETACHED | NEW_GROUP, **options)
