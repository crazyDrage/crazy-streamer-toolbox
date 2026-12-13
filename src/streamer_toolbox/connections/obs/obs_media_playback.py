import asyncio
import logging
import uuid
from pathlib import Path, PureWindowsPath
from typing import Any

from streamer_toolbox.connections.obs.boxes.media_status import MediaStatus
from streamer_toolbox.connections.obs.boxes.new_media_source import NewMediaSource
from streamer_toolbox.connections.obs.boxes.obs_audio_box import MONITORING, monitor_type, track_numbers, TRACKS
from streamer_toolbox.connections.obs.boxes.obs_media_playback_shared import (ADDRESS_STARTS, FINISHED, STARTED,
                                                                              _seconds, fitted_like)
from streamer_toolbox.connections.obs.boxes.place_like_source import PlaceLikeSource
from streamer_toolbox.connections.obs.boxes.play_video_once import PlayVideoOnce
from streamer_toolbox.connections.obs.boxes.wait_until_media_is_over import WaitUntilMediaIsOver
from streamer_toolbox.connections.obs.obs_placement import ObsPlacement
from streamer_toolbox.connections.obs.obs_request_error import ObsRequestError
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.media.animation_length import AnimationLength

log = logging.getLogger(__name__)


class ObsMediaPlayback:
    """Play video once: a Media Source made just for one video, with its own sound settings (monitoring, tracks,
    volume, like in the Audio Mixer's Advanced Audio Properties), shown in a scene, removed again when the video
    is over. Nothing to set up in OBS first, and two videos at once don't fight over one source.

    The end is noticed by asking OBS the media state a few times a second (local, cheap), so a clip shorter than
    that is still caught: ENDED counts even when PLAYING was never seen. An animated picture (APNG, GIF, WebP)
    goes by its file's own length instead (his 12-12: OBS gives it none), its last frame shown until then."""

    def __init__(self, requests: ObsRequests, poll_seconds: float = 0.2, start_timeout: float = 10.0) -> None:
        self._requests = requests
        self._poll = poll_seconds
        self._start_timeout = start_timeout
        self._running: set[asyncio.Task] = set()

    def add_to(self, actions: ActionRegistry) -> None:
        for box in (PlayVideoOnce(self), NewMediaSource(self), PlaceLikeSource(self), WaitUntilMediaIsOver(self),
                    MediaStatus(self)):
            actions.add_box(box, "obs")

    async def play_once(self, scene: str, file: str, monitoring: str = "", tracks: Any = "",
                        volume: Any = "", place_like: str = "", wait: bool = True,
                        place: Any = "", name: str = "") -> dict[str, Any]:
        """His 12-09: the new source is called `name`; empty: the Place like source's name + _<hash>, without
        one temp_video_<hash>."""
        name = str(name or "").strip() or f"{str(place_like or '').strip() or 'temp_video'}_{uuid.uuid4().hex[:6]}"
        online = str(file).strip().casefold().startswith(ADDRESS_STARTS)
        length = None if online else AnimationLength.seconds(Path(str(file).strip()))
        made = await self.new_media_source(scene, file, name, keep_last_frame=length is not None)
        name = made["source"]
        try:
            await self._set_up(scene, name, made["item_id"], monitoring, tracks, volume, place_like, place)
            await self._requests("SetSceneItemEnabled", {"sceneName": scene, "sceneItemId": made["item_id"],
                                                         "sceneItemEnabled": True})
        except BaseException:
            await self._remove(name)
            raise
        if to_bool(wait):
            return await self._play_and_remove(name, length)
        task = asyncio.create_task(self._play_and_remove(name, length))
        self._running.add(task)
        task.add_done_callback(self._running.discard)
        task.add_done_callback(_told)
        # his 12-12 (lurk_animation): seconds was 0 here, so a Wait after it waited for nothing
        return {"seconds": length if length is not None else await self._length(name), "source": name}

    async def _length(self, name: str) -> float:
        """How long the video is, as soon as OBS knows it (once it plays); 0 if it doesn't say in time."""
        loop = asyncio.get_running_loop()
        give_up = loop.time() + self._start_timeout
        while loop.time() < give_up:
            try:
                status = await self._requests("GetMediaInputStatus", {"inputName": name})
            except ObsRequestError:  # already gone
                return 0.0
            seconds = _seconds(status.get("mediaDuration"))
            if seconds or status.get("mediaState") in FINISHED or status.get("mediaState") == "OBS_MEDIA_STATE_ERROR":
                return seconds
            await asyncio.sleep(self._poll)
        return 0.0

    async def new_media_source(self, scene: str, file: str, name: str = "", visible: bool = False,
                               keep_last_frame: bool = False) -> dict[str, Any]:
        if not str(file).strip():
            raise ValueError("which file? (file is empty)")
        file = str(file).strip()
        online = file.casefold().startswith(ADDRESS_STARTS)  # OBS plays it from the address, nothing is downloaded
        what = "video" if online else PureWindowsPath(file).stem
        name = str(name).strip() or f"toolbox {what} {uuid.uuid4().hex[:6]}"
        source = {"input": file, "is_local_file": False} if online else {"local_file": file, "is_local_file": True}
        made = await self._requests("CreateInput", {
            "sceneName": scene, "inputName": name, "inputKind": "ffmpeg_source",
            "sceneItemEnabled": to_bool(visible),
            "inputSettings": {**source, "looping": False, "restart_on_activate": True, "close_when_inactive": True,
                              **({"clear_on_media_end": False} if keep_last_frame else {})}})
        return {"source": name, "scene": scene, "item_id": made["sceneItemId"]}

    async def place_like(self, scene: str, source: str, like: str) -> None:
        await self._place_like(scene, await self._requests.scene_item_id(scene, source), like)

    async def wait_media_end(self, source: str) -> dict[str, Any]:
        return {"seconds": await self._until_over(source)}

    async def media_status(self, source: str) -> dict[str, Any]:
        status = await self._requests("GetMediaInputStatus", {"inputName": source})
        return {"state": str(status.get("mediaState", "")).removeprefix("OBS_MEDIA_STATE_").lower(),
                "seconds": _seconds(status.get("mediaDuration")), "position": _seconds(status.get("mediaCursor"))}

    async def _set_up(self, scene: str, name: str, item: int, monitoring: str, tracks: Any, volume: Any,
                      place_like: str, place: Any = "") -> None:
        """His 12-09: with a source to place like (the template), the new source goes right above it, and the sound
        settings left empty (monitoring, tracks, volume) are the template's; its balance and sync offset too.
        Without a template: monitor and output, OBS's default tracks, full volume, as before."""
        place_like = str(place_like or "").strip()
        template = await self._requests.scene_item_id(scene, place_like) if place_like else None
        audio = await self._audio_of(place_like) if place_like else {}
        monitoring = str(monitoring or "").strip()
        await self._requests("SetInputAudioMonitorType", {"inputName": name, "monitorType": monitor_type(monitoring)
                             if monitoring else audio.get("monitorType", MONITORING["monitor and output"])})
        if str(tracks or "").strip():
            on = track_numbers(tracks)
            await self._requests("SetInputAudioTracks", {"inputName": name,
                                                         "inputAudioTracks": {t: t in on for t in TRACKS}})
        elif "inputAudioTracks" in audio:
            await self._requests("SetInputAudioTracks", {"inputName": name,
                                                         "inputAudioTracks": audio["inputAudioTracks"]})
        mul = max(float(volume), 0.0) if str(volume if volume is not None else "").strip() else \
            audio.get("inputVolumeMul", 1.0)
        if mul != 1.0:
            await self._requests("SetInputVolume", {"inputName": name, "inputVolumeMul": mul})
        if audio.get("inputAudioBalance", 0.5) != 0.5:
            await self._requests("SetInputAudioBalance", {"inputName": name,
                                                          "inputAudioBalance": audio["inputAudioBalance"]})
        if audio.get("inputAudioSyncOffset", 0):
            await self._requests("SetInputAudioSyncOffset", {"inputName": name,
                                                             "inputAudioSyncOffset": audio["inputAudioSyncOffset"]})
        if place not in (None, ""):  # a place of its own wins over "like a source"
            await self._requests("SetSceneItemTransform", {
                "sceneName": scene, "sceneItemId": item,
                "sceneItemTransform": ObsPlacement.from_value(place).to_transform()})
        elif template is not None:
            await self._place_like_item(scene, item, template)
        if template is not None:  # right above the template (a new source starts on top of the scene)
            index = (await self._requests("GetSceneItemIndex", {"sceneName": scene,
                                                                "sceneItemId": template}))["sceneItemIndex"]
            await self._requests("SetSceneItemIndex", {"sceneName": scene, "sceneItemId": item,
                                                       "sceneItemIndex": index + 1})

    async def _audio_of(self, source: str) -> dict[str, Any]:
        """The template's sound settings OBS gives; a source without sound (an image, a colour) gives none."""
        found: dict[str, Any] = {}
        for request, key in (("GetInputAudioMonitorType", "monitorType"), ("GetInputAudioTracks", "inputAudioTracks"),
                             ("GetInputVolume", "inputVolumeMul"), ("GetInputAudioBalance", "inputAudioBalance"),
                             ("GetInputAudioSyncOffset", "inputAudioSyncOffset")):
            try:
                answer = await self._requests(request, {"inputName": source})
            except ObsRequestError:
                continue
            if key in answer:
                found[key] = answer[key]
        return found

    async def _place_like(self, scene: str, item: int, other: str) -> None:
        await self._place_like_item(scene, item, await self._requests.scene_item_id(scene, other))

    async def _place_like_item(self, scene: str, item: int, other_id: int) -> None:
        """Same spot, and fitted into the other source's box (its bounds, or the size it is shown at). His 12-09
        ("it doesn't use the size of the `Place like source`"): a source that has no size of its own right now
        (an empty Media Source, sound only) gives its scale instead, so the new one is shown that much smaller or
        bigger."""
        now = (await self._requests("GetSceneItemTransform", {"sceneName": scene,
                                                              "sceneItemId": other_id}))["sceneItemTransform"]
        await self._requests("SetSceneItemTransform", {"sceneName": scene, "sceneItemId": item,
                                                       "sceneItemTransform": fitted_like(now)})

    async def _play_and_remove(self, name: str, length: float | None = None) -> dict[str, Any]:
        try:
            return {"seconds": await self._until_over(name, length), "source": name}
        finally:
            await self._remove(name)

    async def _until_over(self, name: str, length: float | None = None) -> float:
        """length: an animated picture's own (AnimationLength): over that long after it started, whatever OBS
        says about its end."""
        loop = asyncio.get_running_loop()
        give_up = loop.time() + self._start_timeout
        started = False
        began = 0.0
        seconds = 0.0
        while True:
            try:
                status = await self._requests("GetMediaInputStatus", {"inputName": name})
            except ObsRequestError:  # removed by hand in OBS: over as well
                return length if length is not None else seconds
            state = status.get("mediaState", "")
            seconds = _seconds(status.get("mediaDuration")) or seconds
            if state == "OBS_MEDIA_STATE_ERROR":
                raise RuntimeError(f"OBS couldn't play {name!r}: is the file there and a video or sound?")
            if length is not None and (started or state in FINISHED):
                began = began if started else loop.time()
                started = True
                if loop.time() - began >= length:
                    return length
                await asyncio.sleep(min(self._poll, length - (loop.time() - began)))
                continue
            if state in FINISHED or (started and state == "OBS_MEDIA_STATE_STOPPED"):
                return seconds
            if state in STARTED and not started:
                began = loop.time()
            started = started or state in STARTED
            if not started and loop.time() > give_up:
                raise TimeoutError(f"the video didn't start within {self._start_timeout:g} s: is the scene live "
                                   "(a source only plays when its scene is shown) and the file right?")
            await asyncio.sleep(self._poll)

    async def _remove(self, name: str) -> None:
        try:
            await asyncio.shield(self._requests.remove_input(name, missing_ok=True))
        except ObsRequestError:
            pass  # already gone


def _told(task: asyncio.Task) -> None:
    """A video played without waiting that went wrong (it didn't start, OBS couldn't play it): one line in the log
    (his console 12-12 had "Task exception was never retrieved" with a whole traceback). The source was removed."""
    if not task.cancelled() and task.exception() is not None:
        log.warning("OBS · Play video once (not waited for): %s", task.exception())
