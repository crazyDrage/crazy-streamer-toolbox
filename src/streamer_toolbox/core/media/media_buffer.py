import asyncio
import hashlib
import ipaddress
import json
import logging
import re
import shutil
import socket
import threading
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from streamer_toolbox.core.files.write_whole import write_whole
from streamer_toolbox.core.media.kept_media import Kept
from streamer_toolbox.core.web.web_client import web_client

log = logging.getLogger(__name__)

# where overlays and OBS load a kept file from (api/media_router.py); the address is the file's place in
# cache/media/ (his 11-15: "every flow, and box in the flow should have an endpoint")
ROUTE = "/toolbox/media"
# his 12-01: "That group should have a seperate path like /toolbox/media/box/<box>/group/bttv_emotes/file_name.png
# ... We can change `box` with `flow` to make it flow box specific"
FLOW_PLACE = "flow"  # + /<flow>/<box id>: a box's own folder (no Folder given)
BOX_PLACE = "box"  # + /<kind>/group/<folder>: a group the boxes of one kind share (the box's Folder field)
GROUP = "group"
KEEP_KIND, FILE_KIND = "keep_locally", "local_file_address"  # Keep media locally, Local file to web address
OLD_BOX_PLACE, OLD_SHARED_PLACE = "flows/box", "shared"  # before 12-01: moved on start, their addresses still work
INDEX = "index.json"
BOXES = "boxes.json"  # "<flow>/<box id>" -> "<kind>/<folder>": the group that box keeps in (only with a Folder)
FOLDER = re.compile(r"[\w-]{1,40}")
KIND = re.compile(r"[a-z0-9_]{1,40}")
FLOW = re.compile(r"[a-z0-9_]{1,100}")  # a flow's file name (FlowStore.NAME)
BOX = re.compile(r"[\w-]{1,40}")
CODE = 16  # hex digits of the address's hash at the front of a file's name: the same address = the same file
FILE = re.compile(rf"[0-9a-f]{{{CODE}}}(_[A-Za-z0-9-]{{1,40}})?\.\w{{2,5}}")
LATEST = re.compile(r"latest(\.\w{2,5})?")  # latest.png: the newest file a box (or a shared folder) kept
NOT_IN_NAME = re.compile(r"[^A-Za-z0-9-]+")
# what is kept: pictures and videos (no SVG: opened on the toolbox's own address it could run code)
KINDS = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp",
         "image/apng": ".apng", "image/avif": ".avif", "video/webm": ".webm", "video/mp4": ".mp4"}
# a file on this PC by its ending (Local file to web address): the same kinds
FILE_KINDS = {".png": ".png", ".jpg": ".jpg", ".jpeg": ".jpg", ".gif": ".gif", ".webp": ".webp",
              ".apng": ".apng", ".avif": ".avif", ".webm": ".webm", ".mp4": ".mp4"}
MB = 1024 * 1024
DAY = 24 * 60 * 60
USED_EVERY = 60 * 60  # "last used" is written down at most once an hour per file
Resolve = Callable[[str], Awaitable[list[str]]]  # a host name -> its IP addresses


class MediaBuffer:
    """Pictures and videos from the web kept on this PC (his idea of 11-14: "a media buffer system, where we
    remember an url, and save it localy"). `keep(url)` downloads it once and gives where it lies. The address
    is the file's place under cache/media/ (his 11-15):

        /toolbox/media/flow/<flow>/<box id>/<code>_<name>.png            a box in a flow, its own folder
        /toolbox/media/flow/<flow>/<box id>/latest.png                   the newest file that box kept
        /toolbox/media/box/<kind>/group/<folder>/<code>_<name>.png       a group (the box's Folder field)
        /toolbox/media/box/keep_locally/group/media/<file>               kept on Live / the API

    <kind> is the box: keep_locally (Keep media locally) or local_file_address (Local file to web address). A box
    with a Folder keeps in that group (pictures used in several flows are downloaded once) and gives the group's
    address (his 12-01: "That group should have a seperate path"; a box moved to another flow left 404s behind);
    its own address (latest.png) still leads there. The addresses from before 12-01 (/flows/box/..., /shared/...)
    still work: their folders are moved on start (_move_old), and an old box address finds its file in whichever
    group has it. <code> comes from the address (the same address = the same file), <name> is the box's File
    name (optional, e.g. the chatter's login). Only files of a folder's index are served.

    Each folder has the limits the box that last kept something in it gave: the whole folder's size (the
    longest unused go first), one file's size, and how many days a file is good for (0 = while there is room).
    The days count twice (his 11-20): a file older than that is downloaded again the next time it is kept (a
    changed picture comes through), and a file nobody asked for in that many days goes. One that is still
    shown stays: an emote of a kept chat list showed as its word once its download was 30 days old.
    A changed profile picture has another address, so it is a new file; the old one goes when room is needed.
    A box's own folder goes when Save flow leaves the box out or its flow is deleted (`forget`).

    Only http(s) addresses on the internet: not this PC, not the home network (a flow from someone else must
    not reach the router through the toolbox). A name is looked up first: one that points inside (localtest.me
    is 127.0.0.1) is refused too. Left open: a name server that answers differently a moment later (DNS
    rebinding) still gets through, as httpx looks the name up again.

    Its index files are read and written under one thread lock (`_files`): overlays ask for kept files in the
    web server's threads, many at once (a kept chat list: ~40 emotes), and each may write the index ("last
    used"). Without it most of them failed on the first load after an hour (his 11-18)."""

    def __init__(self, folder: Path, transport: httpx.AsyncBaseTransport | None = None,
                 clock: Callable[[], float] = time.time, resolve: Resolve | None = None) -> None:
        self._folder = folder.resolve()  # a whole path: OBS needs one for `file`
        self._transport = transport
        self._clock = clock
        self._resolve = resolve or _addresses
        self._locks: dict[tuple[str, str], asyncio.Lock] = {}
        self._files = threading.RLock()
        with self._files:
            self._move_old()

    async def keep(self, url: str, folder: str = "", max_mb: float = 500, file_mb: float = 20,
                   days: float = 0, name: str = "", box: tuple[str, str] | None = None) -> Kept:
        """box: (flow name, box id) of the box that keeps it; None on Live / the API."""
        url = str(url or "").strip()
        _check_url(url)
        key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:CODE]

        async def fetch(place: str) -> Path:
            return await self._download(place, url, key, _name_part(name), int(file_mb * MB))

        return await self._keep(url, key, fetch, folder, max_mb, file_mb, days, box, KEEP_KIND)

    async def keep_file(self, path: str, folder: str = "", max_mb: float = 500, file_mb: float = 20,
                        name: str = "", box: tuple[str, str] | None = None) -> Kept:
        """A picture or video on this PC, copied in so overlays can load it from the toolbox (his 11-30: "local
        file to web address", e.g. a mod icon for Send chat). Only pictures and videos, by their ending. The
        same file as it is now is copied once; once it changes (size or time), it is copied again."""
        source = _check_file(path)
        try:
            found = await asyncio.to_thread(source.stat)
        except OSError:
            raise ValueError(f"there is no file {str(source)[:200]}") from None
        if not source.is_file():
            raise ValueError(f"{str(source)[:200]} is a folder, not a file")
        key = hashlib.sha256(f"{source}|{found.st_size}|{found.st_mtime_ns}".encode("utf-8")).hexdigest()[:CODE]
        most = int(file_mb * MB)

        async def copy(place: str) -> Path:
            if found.st_size > most:
                raise ValueError(f"bigger than {most / MB:g} MB")
            data = await asyncio.to_thread(source.read_bytes)
            return self._write(place, key, _name_part(name), FILE_KINDS[source.suffix.casefold()], data)

        return await self._keep(source.as_uri(), key, copy, folder, max_mb, file_mb, 0, box, FILE_KIND)

    async def _keep(self, url: str, key: str, fetch: Callable[[str], Awaitable[Path]], folder: str, max_mb: float,
                    file_mb: float, days: float, box: tuple[str, str] | None, kind: str = KEEP_KIND) -> Kept:
        """Where a file is kept and its index: `fetch(place)` puts it there when there is no good one yet."""
        folder = _check_folder(folder) if str(folder or "").strip() else ""
        if box is not None:
            box = _check_box(*box)
        if file_mb <= 0 or max_mb <= 0:
            raise ValueError("the sizes must be more than 0 MB")
        place = _own(box) if box is not None and not folder else _group(kind, folder or "media")
        if box is not None:
            with self._files:
                self._map(box, f"{kind}/{folder}" if folder else "")
        # one lock per file (the same picture asked twice at once is one download) and one per folder around its
        # index: pictures kept at the same time (a message's emotes) each read and write the index whole, so
        # without it one's entry was written over by the other's (his 11-16: "only one emote at the time")
        async with self._locks.setdefault((place, key), asyncio.Lock()):
            async with self._locks.setdefault((place, ""), asyncio.Lock()):
                with self._files:
                    found = self._good(place, self._index(place), key, days)
            if found is None:
                found = await fetch(place)
                entry = {"url": url, "fetched": self._clock(), "used": self._clock(), "size": found.stat().st_size}
            else:
                entry = None
            async with self._locks.setdefault((place, ""), asyncio.Lock()):
                with self._files:
                    index = self._index(place)  # as it is now: others may have kept theirs meanwhile
                    index["limits"] = {"max_mb": max_mb, "file_mb": file_mb, "days": days}
                    if entry is not None:
                        index["files"][found.name] = entry
                    elif found.name in index["files"]:
                        index["files"][found.name]["used"] = self._clock()
                    elif found.is_file():  # it went from the index meanwhile, its file is still there: in again
                        index["files"][found.name] = {"url": url, "fetched": self._clock(), "used": self._clock(),
                                                      "size": found.stat().st_size}
                    index["latest"][""] = found.name
                    if box is not None:
                        index["latest"]["/".join(box)] = found.name
                    self._tidy(place, index, keeping=found.name)
                    self._save(place, index)
        return Kept(f"{ROUTE}/{place}/{found.name}", found)  # a Folder: the group's, whatever box kept it

    def find_for_box(self, flow: str, box: str, file: str) -> Path | None:
        """A kept file at a box's address (latest.* = the newest it kept), only while it is good; also the
        addresses from before 12-01 (/flows/box/...)."""
        if not FLOW.fullmatch(flow) or not BOX.fullmatch(box):
            return None
        with self._files:
            group = self._boxes().get(f"{flow}/{box}")
            place = _group(*group.split("/")) if group else _own((flow, box))
            found = self._find(place, file, f"{flow}/{box}")
            if found is None and not group and not LATEST.fullmatch(file):
                found = self._in_any_group(file)
            return found

    def find_in_group(self, kind: str, folder: str, file: str) -> Path | None:
        """A kept file of a group (latest.* = the newest anyone kept there)."""
        if not KIND.fullmatch(kind) or not FOLDER.fullmatch(folder):
            return None
        with self._files:
            return self._find(_group(kind, folder), file, "")

    def find_shared(self, folder: str, file: str) -> Path | None:
        """An address from before 12-01 (/shared/<folder>/<file>): the file in the group of that name."""
        if not FOLDER.fullmatch(folder):
            return None
        with self._files:
            for kind in self._kinds():
                found = self._find(_group(kind, folder), file, "")
                if found is not None:
                    return found
            return None

    def _in_any_group(self, file: str) -> Path | None:
        """His 12-01 404: a box with a Folder moved to another flow (or gone) left addresses behind (a Remembered
        value, a kept chat) of its old place; its file is still in its group, so it is found there."""
        if not FILE.fullmatch(file):
            return None
        for kind in self._kinds():
            groups = self._folder / BOX_PLACE / kind / GROUP
            for folder in sorted(groups.iterdir()) if groups.is_dir() else ():
                if folder.is_dir() and FOLDER.fullmatch(folder.name) and (folder / file).is_file():
                    found = self._find(_group(kind, folder.name), file, "")
                    if found is not None:
                        return found
        return None

    def _kinds(self) -> list[str]:
        boxes = self._folder / BOX_PLACE
        if not boxes.is_dir():
            return []
        return sorted(kind.name for kind in boxes.iterdir() if kind.is_dir() and KIND.fullmatch(kind.name))

    def _move_old(self) -> None:
        """The layout before 12-01, once: flows/box/<flow>/<box> -> flow/<flow>/<box>; shared/<folder> ->
        box/<kind>/group/<folder> (a folder of files copied from this PC: Local file to web address's, else Keep
        media locally's); boxes.json's groups get their kind."""
        kinds: dict[str, str] = {}
        old = self._folder / OLD_SHARED_PLACE
        for folder in sorted(old.iterdir()) if old.is_dir() else ():
            if not folder.is_dir() or not FOLDER.fullmatch(folder.name):
                continue
            files = list(self._index(f"{OLD_SHARED_PLACE}/{folder.name}")["files"].values())
            local = sum(str(entry.get("url", "")).startswith("file:") for entry in files)
            kinds[folder.name] = FILE_KIND if files and local * 2 > len(files) else KEEP_KIND
            _move(folder, self._folder / _group(kinds[folder.name], folder.name))
        boxes = self._folder / OLD_BOX_PLACE
        for flow in sorted(boxes.iterdir()) if boxes.is_dir() else ():
            for box in sorted(flow.iterdir()) if flow.is_dir() else ():
                _move(box, self._folder / FLOW_PLACE / flow.name / box.name)
            _remove_empty(flow)
        for place in (boxes, boxes.parent, old):
            _remove_empty(place)
        path = self._folder / BOXES
        try:
            mapped = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            mapped = {str(k): str(v) for k, v in dict(mapped).items()}
        except (OSError, ValueError, TypeError):
            return
        moved = {k: (v if "/" in v else f"{kinds.get(v, KEEP_KIND)}/{v}") for k, v in mapped.items()}
        if moved != mapped:
            self._save_boxes(moved)

    def forget(self, flow: str, boxes: list[str]) -> None:
        """These boxes of the flow are gone (Save flow without them, the flow deleted): their own folders go;
        what they kept in a shared folder stays for the others, until room is needed."""
        if not FLOW.fullmatch(flow):
            return
        with self._files:
            self._forget(flow, boxes)

    def _forget(self, flow: str, boxes: list[str]) -> None:
        mapped = self._boxes()
        before = dict(mapped)
        for box in boxes:
            mapped.pop(f"{flow}/{box}", None)
            if BOX.fullmatch(box):
                shutil.rmtree(self._folder / _own((flow, box)), ignore_errors=True)
        flow_folder = self._folder / FLOW_PLACE / flow
        if flow_folder.is_dir() and not any(flow_folder.iterdir()):
            flow_folder.rmdir()
        if mapped != before:
            self._save_boxes(mapped)

    # ---- inside ----

    def _find(self, place: str, file: str, latest_of: str) -> Path | None:
        index = self._index(place)
        if LATEST.fullmatch(file):
            file = index["latest"].get(latest_of, "")
        if not FILE.fullmatch(file):
            return None
        entry = index["files"].get(file)
        path = self._folder / place / file
        if entry is None or not path.is_file():
            return None
        days = float(index.get("limits", {}).get("days", 0) or 0)
        if days and self._clock() - _last_use(entry) >= days * DAY:
            return None
        if self._clock() - float(entry.get("used", 0)) >= USED_EVERY:
            entry["used"] = self._clock()
            self._save(place, index)
        return path

    def _good(self, place: str, index: dict[str, Any], key: str, days: float) -> Path | None:
        for name, entry in index["files"].items():
            if name.startswith((key + ".", key + "_")):
                path = self._folder / place / name
                fresh = not days or self._clock() - float(entry.get("fetched", 0)) < days * DAY
                return path if fresh and path.is_file() else None
        return None

    async def _download(self, place: str, url: str, key: str, name: str, most: int) -> Path:
        async def checked(request: httpx.Request) -> None:  # every step of a redirect too
            _check_url(str(request.url))
            await self._check_name(request.url.host)

        async with web_client(self._transport, timeout=15, follow_redirects=True, max_redirects=5,
                              event_hooks={"request": [checked]}) as client:
            async with client.stream("GET", url) as answer:
                if answer.status_code != 200:
                    raise ValueError(f"the address answered {answer.status_code}")
                kind = answer.headers.get("content-type", "").split(";")[0].strip().casefold()
                ending = KINDS.get(kind)
                if ending is None:
                    raise ValueError(f"not a picture or video ({kind or 'no type given'})")
                if int(answer.headers.get("content-length") or 0) > most:
                    raise ValueError(f"bigger than {most / MB:g} MB")
                data = bytearray()
                async for chunk in answer.aiter_bytes():
                    data += chunk
                    if len(data) > most:
                        raise ValueError(f"bigger than {most / MB:g} MB")
        return self._write(place, key, name, ending, bytes(data))

    def _write(self, place: str, key: str, name: str, ending: str, data: bytes) -> Path:
        """The file in its folder as <code>[_<name>]<ending>; an older one with the same code goes."""
        path = self._folder / place / f"{key}{'_' + name if name else ''}{ending}"
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(path.suffix + ".part")
        part.write_bytes(data)
        part.replace(path)
        for other in [*path.parent.glob(f"{key}.*"), *path.parent.glob(f"{key}_*")]:  # an old name or kind
            if other != path and other.suffix != ".part":
                other.unlink(missing_ok=True)
        return path

    async def _check_name(self, host: str) -> None:
        try:
            ipaddress.ip_address(host)
            return  # an address itself: _check_url had it
        except ValueError:
            pass
        try:
            found = await self._resolve(host)
        except OSError as e:
            raise ValueError(f"{host} can't be found ({e})") from None
        for address in found:
            if not ipaddress.ip_address(address.split("%")[0]).is_global:
                raise ValueError(f"{host} points to this PC or the home network ({address}): not kept")
        if not found:
            raise ValueError(f"{host} can't be found")

    def _tidy(self, place: str, index: dict[str, Any], keeping: str) -> None:
        """Out with what is too old, then the longest unused until the folder fits (the file just kept stays)."""
        limits = index["limits"]
        days, most = float(limits.get("days", 0) or 0), float(limits.get("max_mb", 500)) * MB
        files: dict[str, dict[str, Any]] = index["files"]
        for name in list(files):
            if not (self._folder / place / name).is_file():
                del files[name]
            elif days and name != keeping and self._clock() - _last_use(files[name]) >= days * DAY:
                self._drop(place, index, name)
        total = sum(int(entry.get("size", 0)) for entry in files.values())
        for name in sorted(files, key=lambda n: float(files[n].get("used", 0))):
            if total <= most:
                break
            if name != keeping:
                total -= int(files[name].get("size", 0))
                self._drop(place, index, name)
        index["latest"] = {k: v for k, v in index["latest"].items() if v in files}

    def _drop(self, place: str, index: dict[str, Any], name: str) -> None:
        (self._folder / place / name).unlink(missing_ok=True)
        del index["files"][name]

    def _index(self, place: str) -> dict[str, Any]:
        path = self._folder / place / INDEX
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            files = {str(k): dict(v) for k, v in dict(data.get("files", {})).items() if FILE.fullmatch(str(k))}
            latest = {str(k): str(v) for k, v in dict(data.get("latest", {})).items() if str(v) in files}
            return {"limits": dict(data.get("limits", {})), "files": files, "latest": latest}
        except (OSError, ValueError, TypeError, AttributeError):  # an unreadable index: the files come again
            log.warning("media buffer: %s can't be read, starting it again", path)
            return {"limits": {}, "files": {}, "latest": {}}

    def _save(self, place: str, index: dict[str, Any]) -> None:
        path = self._folder / place / INDEX
        path.parent.mkdir(parents=True, exist_ok=True)
        write_whole(path, json.dumps(index, ensure_ascii=False, indent=1))

    def _map(self, box: tuple[str, str], folder: str) -> None:
        """Which group ("<kind>/<folder>") a box keeps in; written only when it changes."""
        mapped = self._boxes()
        key = "/".join(box)
        if mapped.get(key, "") != folder:
            if folder:
                mapped[key] = folder
            else:
                mapped.pop(key, None)
            self._save_boxes(mapped)

    def _boxes(self) -> dict[str, str]:
        path = self._folder / BOXES
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            return {str(k): str(v) for k, v in dict(data).items() if _kind_folder(str(v))}
        except (OSError, ValueError, TypeError):
            log.warning("media buffer: %s can't be read, starting it again", path)
            return {}

    def _save_boxes(self, mapped: dict[str, str]) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        write_whole(self._folder / BOXES, json.dumps(mapped, ensure_ascii=False, indent=1))


def _last_use(entry: dict[str, Any]) -> float:
    """When the file was last kept or asked for ("used" is written at most once an hour)."""
    return max(float(entry.get("used", 0) or 0), float(entry.get("fetched", 0) or 0))


def _own(box: tuple[str, str]) -> str:
    return f"{FLOW_PLACE}/{box[0]}/{box[1]}"


def _group(kind: str, folder: str) -> str:
    return f"{BOX_PLACE}/{kind}/{GROUP}/{folder}"


def _kind_folder(value: str) -> bool:
    kind, _, folder = value.partition("/")
    return bool(KIND.fullmatch(kind) and FOLDER.fullmatch(folder))


def _move(source: Path, target: Path) -> None:
    """A folder to its new place; one there already gets the files it doesn't have."""
    try:
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            source.replace(target)
            return
        for item in source.iterdir():
            if not (target / item.name).exists():
                item.replace(target / item.name)
        shutil.rmtree(source, ignore_errors=True)
    except OSError as e:
        log.warning("media buffer: %s not moved to %s (%s)", source, target, e)


def _remove_empty(folder: Path) -> None:
    try:
        folder.rmdir()  # only when empty
    except OSError:
        pass


def _check_box(flow: str, box: str) -> tuple[str, str]:
    if not FLOW.fullmatch(flow) or not BOX.fullmatch(box):
        raise ValueError(f"no folder for the box {box!r} of the flow {flow!r}")
    return flow, box


def _name_part(name: str) -> str:
    """The File name as a part of a file's name: letters, digits and -, at most 40 ("Kit Fox!" -> "Kit-Fox")."""
    return NOT_IN_NAME.sub("-", str(name or "")).strip("-")[:40].strip("-")


def _check_folder(folder: str) -> str:
    folder = str(folder or "").strip() or "media"
    if not FOLDER.fullmatch(folder):
        raise ValueError(f"the folder name {folder!r} may only have letters, digits, _ and - (40 at most)")
    return folder


def _check_file(path: str) -> Path:
    """A picture or video on this PC, by its ending (quotes from Windows' "Copy as path" are left out)."""
    text = str(path or "").strip().strip('"').strip()
    if not text:
        raise ValueError("which file? (it is empty)")
    source = Path(text).expanduser()
    if not source.is_absolute():
        raise ValueError(f"the file needs its whole path, e.g. C:\\Pictures\\mod.png, not {text[:80]!r}")
    if source.suffix.casefold() not in FILE_KINDS:
        raise ValueError(f"only pictures and videos are given an address ({', '.join(sorted(FILE_KINDS))}), "
                         f"not {source.name[:80]!r}")
    return source


def _check_url(url: str) -> None:
    if not url:
        raise ValueError("which address? (it is empty)")
    parts = urlsplit(url)
    if parts.scheme.casefold() not in ("http", "https") or not parts.hostname:
        raise ValueError(f"only web addresses (http / https) are kept, not {url[:80]!r}")
    host = parts.hostname.casefold().rstrip(".")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host or host.endswith((".local", ".localhost", ".lan", ".home", ".internal")):
            raise ValueError(f"{host} is no address on the internet") from None
        return
    if not address.is_global:
        raise ValueError(f"{host} is on this PC or the home network: not kept")


async def _addresses(host: str) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
    return [str(info[4][0]) for info in infos]
