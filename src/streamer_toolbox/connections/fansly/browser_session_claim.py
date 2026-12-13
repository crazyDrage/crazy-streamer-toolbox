import asyncio
import itertools
import json
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path

import websockets

from streamer_toolbox.connections.fansly.session_claim import CLAIM_LINK, SessionClaim
from streamer_toolbox.gui.services.app_window_page_opener import installed_browsers

WAIT_SECONDS = 180  # he has to press Continue on Fansly's page (his 12-10: "I have to say continue there")
SESSION_KEY = "session_active_session"


class BrowserSessionClaim(SessionClaim):
    """Opens the claim link in a Chromium browser (Edge, Chrome, ...; Windows and Linux, installed_browsers) with
    a profile of its own that is thrown away afterwards, like a private window: logged out, so Fansly's page
    claims the session instead of using his normal login. He presses Continue there; the token is then read from
    the page's local storage (`session_active_session`, the way ZerGo0/fansly.streamerbot's setup describes it)
    over the browser's DevTools port, and the window is closed. Tried on his account 2026-12-10
    (temp/fansly_check/session_check.py): the page stores `null` first while it claims, so it waits for a dict
    with a token. Neither the link nor the token is logged."""

    def __init__(self, browsers: Sequence[Path] | None = None,
                 launch: Callable[[list[str]], subprocess.Popen] = subprocess.Popen) -> None:
        self._browsers = browsers
        self._launch = launch

    async def claim(self, link: str) -> str:
        link = str(link).strip()
        if not link.startswith(CLAIM_LINK):
            raise ValueError(f"That isn't a claim link: it starts with {CLAIM_LINK}")
        browsers = installed_browsers() if self._browsers is None else self._browsers
        browser = next((b for b in browsers if b.exists()), None)
        if browser is None:
            raise RuntimeError("Claiming needs Edge, Chrome or another Chromium browser, and none was found")
        port = _free_port()
        profile = Path(tempfile.mkdtemp(prefix="toolbox_fansly_claim_"))
        process = self._launch([str(browser), f"--remote-debugging-port={port}", f"--user-data-dir={profile}",
                                "--no-first-run", "--no-default-browser-check", "--new-window", link])
        try:
            return await self._token(port, process)
        finally:
            process.terminate()
            try:
                await asyncio.to_thread(process.wait, 10)
            except subprocess.TimeoutExpired:
                process.kill()
            await asyncio.to_thread(_remove, profile)

    async def _token(self, port: int, process: subprocess.Popen) -> str:
        page = None
        for _ in range(40):
            try:
                page = await asyncio.to_thread(_fansly_page, port)
                break
            except (OSError, StopIteration, ValueError):
                await asyncio.sleep(0.5)
        if page is None:
            raise RuntimeError("The browser didn't open the claim link")
        ids = itertools.count(1)
        async with websockets.connect(page, max_size=2**24) as socket_:
            for _ in range(WAIT_SECONDS):
                if process.poll() is not None:
                    raise RuntimeError("The window was closed before the claim was finished")
                msg_id = next(ids)
                await socket_.send(json.dumps({"id": msg_id, "method": "Runtime.evaluate", "params": {
                    "expression": f"localStorage.getItem('{SESSION_KEY}')", "returnByValue": True}}))
                answer = {}
                while answer.get("id") != msg_id:
                    answer = json.loads(await socket_.recv())
                token = _token_in(answer.get("result", {}).get("result", {}).get("value"))
                if token:
                    return token
                await asyncio.sleep(1)
        raise TimeoutError("No session in 3 minutes: press Continue on Fansly's page in the window that opens")


def _token_in(stored: object) -> str:
    try:
        session = json.loads(stored) if isinstance(stored, str) else None
    except ValueError:
        return ""
    return str(session.get("token") or "") if isinstance(session, dict) else ""


def _fansly_page(port: int) -> str:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2) as answer:
        targets = json.load(answer)
    return next(t["webSocketDebuggerUrl"] for t in targets
                if t.get("type") == "page" and "fansly.com" in t.get("url", ""))


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _remove(profile: Path) -> None:
    """The browser's helpers let go of the profile a moment after it closes; it may hold the session."""
    for _ in range(10):
        shutil.rmtree(profile, ignore_errors=True)
        if not profile.exists():
            return
        time.sleep(1)
