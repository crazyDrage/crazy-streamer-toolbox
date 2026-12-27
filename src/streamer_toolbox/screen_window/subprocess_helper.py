import logging
import subprocess
import sys
import threading
import time
from pathlib import Path

from streamer_toolbox.core.interfaces.helper_process import HelperProcess

log = logging.getLogger(__name__)


class SubprocessHelper(HelperProcess):
    """The helper as a program of its own (no console window), its output in log_file. Its input stays open
    while the toolbox runs: when the toolbox ends, the helper reads the end and closes."""

    def __init__(self, command: list[str], log_file: Path) -> None:
        self._command = command
        self._log_file = log_file
        self._process: subprocess.Popen | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                return
            self._log_file.parent.mkdir(parents=True, exist_ok=True)
            out = self._log_file.open("a", encoding="utf-8")
            out.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} starting the screen window\n")
            out.flush()
            flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
            try:
                self._process = subprocess.Popen(self._command, stdin=subprocess.PIPE, stdout=out,
                                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8", **flags)
            except OSError as e:
                log.warning("the screen window didn't start: %s", e)
                self._process = None
            finally:
                out.close()  # the program has its own copy

    def send(self, line: str) -> bool:
        with self._lock:
            if self._process is None or self._process.poll() is not None:
                return False
            try:
                self._process.stdin.write(line.replace("\n", " ") + "\n")
                self._process.stdin.flush()
                return True
            except OSError:
                return False

    def running(self) -> bool:
        with self._lock:
            return self._process is not None and self._process.poll() is None

    def stop(self) -> None:
        with self._lock:
            process, self._process = self._process, None
        if process is None or process.poll() is not None:
            return
        try:
            process.stdin.close()  # it closes itself on the end of its input
            process.wait(timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            process.kill()
