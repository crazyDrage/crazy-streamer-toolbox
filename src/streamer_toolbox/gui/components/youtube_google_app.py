from typing import TYPE_CHECKING

from nicegui import ui

from streamer_toolbox.gui.components.youtube_setup_guide import YouTubeSetupGuide

if TYPE_CHECKING:
    from streamer_toolbox.connections.youtube_connection import YouTubeConnection


class YouTubeGoogleApp:
    """The YouTube tab's Google app part (his 12-11: the Client ID, Secret, Redirect URL and file upload left the
    tab, "We use the step by step button to add the KEY"): whether his own Google app is saved, and Step by step
    (YouTubeSetupGuide), which makes it in the Google Cloud console and saves it. Logging in is Add account's."""

    def __init__(self, youtube: "YouTubeConnection") -> None:
        self._youtube = youtube
        self._guide = YouTubeSetupGuide(youtube, saved=self._state.refresh)

    def build(self) -> None:
        ui.separator()
        ui.label("Google app").classes("font-semibold")
        self._state()

    @ui.refreshable
    def _state(self) -> None:
        with ui.row().classes("items-center gap-2 w-full no-wrap"):
            if self._youtube.has_client():
                ui.icon("check_circle", color="positive")
                ui.label("Saved").classes("text-sm text-positive")
                ui.label(self._youtube.client_id()).classes("text-xs opacity-60 break-all")
            else:
                ui.icon("info", color="warning").classes("shrink-0")
                ui.label("Not set up yet. YouTube lets the toolbox in only through a Google app of your own, made "
                         "once (free).").classes("text-sm")
        ui.button("Step by step" if not self._youtube.has_client() else "Step by step (make it again)",
                  icon="format_list_numbered", on_click=self._guide.open) \
            .props("unelevated no-caps" if not self._youtube.has_client() else "outline no-caps")
