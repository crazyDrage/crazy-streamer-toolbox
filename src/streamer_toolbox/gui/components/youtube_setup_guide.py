from collections.abc import Callable
from typing import TYPE_CHECKING

from nicegui import ui

from streamer_toolbox.gui.components.outside_link import outside_link

if TYPE_CHECKING:
    from streamer_toolbox.connections.youtube_connection import YouTubeConnection

PICTURES = "/static/guides/youtube"  # gui/static/guides/youtube: his screenshots of 2026-11-27, cropped
NEW_PROJECT = "https://console.cloud.google.com/projectcreate"
YOUTUBE_API = "https://console.cloud.google.com/apis/library/youtube.googleapis.com"
AUTH_PLATFORM = "https://console.cloud.google.com/auth/overview"
AUDIENCE = "https://console.cloud.google.com/auth/audience"
NEW_CLIENT = "https://console.cloud.google.com/auth/clients/create"


class YouTubeSetupGuide:
    """YouTube's Step by step (his 12-11: "a page with how we add an account with Google Cloud console, one
    step after another"; then "We use the step by step button to add the KEY. The login button will be
    seperate"): a full-screen window over the tab that goes through making his own Google app in the Google
    Cloud console (project, YouTube Data API v3, login screen, publish, Desktop app client) and saves its JSON
    file. Logging in is Add account's. saved() once the app is saved."""

    def __init__(self, youtube: "YouTubeConnection", saved: Callable[[], None] = lambda: None) -> None:
        self._youtube = youtube
        self._saved = saved

    def open(self) -> None:
        with ui.dialog().props("maximized") as dialog, ui.card().classes("w-full items-center"):
            with ui.column().classes("w-full max-w-[60rem] gap-2"):
                with ui.row().classes("items-center w-full no-wrap"):
                    ui.label("Your Google app, step by step").classes("text-xl font-semibold")
                    ui.space()
                    ui.button(icon="close", on_click=dialog.close).props("flat round").tooltip("Close")
                ui.label("YouTube lets a program in only through a Google app. You make your own once: about 10 "
                         "minutes, free, no credit card. After that, adding an account is one login (Add "
                         "account, under Accounts).") \
                    .classes("text-sm opacity-80")
                with ui.stepper().props("vertical header-nav animated").classes("w-full") as stepper:
                    self._steps(stepper, dialog)
        dialog.on("hide", dialog.delete)
        dialog.open()

    def _steps(self, stepper: ui.stepper, dialog: ui.dialog) -> None:
        with ui.step("project", title="1. Make a Google Cloud project", icon="create_new_folder"):
            self._skip_note(stepper)
            self._link("Open Google Cloud: New Project", NEW_PROJECT)
            self._text("Log in with your Google account if it asks. Project name: anything, e.g. streamer-toolbox. "
                       "Parent resource: leave No organization. Press Create.")
            self._picture("1_new_project.png", "Google Cloud's New Project page")
            self._text("Google offers a free trial with credit at the top: you don't need it. Ignore Start free.")
            self._next(stepper, first=True)
        with ui.step("api", title="2. Switch on YouTube Data API v3", icon="toggle_on"):
            self._link("Open YouTube Data API v3", YOUTUBE_API)
            self._text("Check that your new project is picked at the top of the page (next to Google Cloud). Press "
                       "Enable. When it says API Enabled, like below, it is on.")
            self._picture("2_youtube_api.png", "YouTube Data API v3, enabled")
            self._next(stepper)
        with ui.step("branding", title="3. Set up Google's login screen", icon="badge"):
            self._link("Open Google Auth Platform", AUTH_PLATFORM)
            self._text("It says it isn't set up yet: press Get started.")
            self._list(["App name: what Google shows when you log in, e.g. My stream toolbox.",
                        "User support email: your own. Next.",
                        "Audience: External. Next.",
                        "Contact information: your email. Next.",
                        "Tick that you agree, then Create."])
            self._text("Then this page shows, with Branding, Audience and Clients on the left:")
            self._picture("3_auth_overview.png", "Google Auth Platform's overview with its menu")
            self._next(stepper)
        with ui.step("audience", title="4. Publish the app", icon="public"):
            self._link("Open Audience", AUDIENCE)
            self._text("Under Publishing status press Publish app and confirm. It says In production, like below.")
            self._picture("4_audience.png", "Audience: In production, External")
            self._text("Why: while it says Testing, Google ends your login every 7 days and you would log in again "
                       "each week.")
            self._text("Google doesn't check your app, and that's fine for your own use: Google shows a warning "
                       "when you log in, and at most 100 accounts may use it.", faint=True)
            self._next(stepper)
        with ui.step("client", title="5. Make the client", icon="key"):
            self._link("Open Create client", NEW_CLIENT)
            self._list(["Application type: Desktop app.",
                        "Name: anything (only you see it).",
                        "Leave \"Use this client for an AI-powered agent\" off.",
                        "Press Create."])
            self._picture("5_create_client.png", "Create OAuth client ID: Desktop app")
            with ui.row().classes("items-center gap-2 no-wrap"):
                ui.icon("warning", color="warning")
                ui.label("A window shows the Client ID and Client secret. Press Download JSON before you close it: "
                         "Google shows the secret only this once. Keep the file to yourself, it is the key to your "
                         "app.").classes("text-sm font-medium")
            self._next(stepper)
        with ui.step("file", title="6. Give the toolbox the client", icon="upload_file"):
            self._client_step(stepper, dialog)

    def _skip_note(self, stepper: ui.stepper) -> None:
        if not self._youtube.has_client():
            return
        with ui.row().classes("items-center gap-2"):
            ui.icon("check_circle", color="positive")
            ui.label("Your Google app is already saved. Going through it again makes a new one that replaces "
                     "it: log your accounts in again after that.").classes("text-sm")

    def _client_step(self, stepper: ui.stepper, dialog: ui.dialog) -> None:
        self._text("Load the JSON file from step 5 (press + or drop it on the box). Its name starts with "
                   "client_secret_.")
        state = ui.column().classes("w-full gap-1")

        def show_state(just_saved: bool = False) -> None:
            state.clear()
            with state:
                if not just_saved:
                    ui.label("Saved: " + self._youtube.client_id() if self._youtube.has_client()
                             else "Nothing saved yet.").classes("text-sm opacity-70")
                    return
                with ui.row().classes("items-center gap-2"):
                    ui.icon("check_circle", color="positive")
                    ui.label("Your Google app is saved.").classes("text-sm font-medium text-positive")
                ui.label("Next: log in with your YouTube account under Accounts → Add account → Log in, on this "
                         "PC.").classes("text-sm")
                ui.button("Close", on_click=dialog.close).props("unelevated no-caps")

        def saved() -> None:
            show_state(just_saved=True)
            ui.notify("Google app saved", type="positive")
            self._saved()

        async def uploaded(e) -> None:
            try:
                values = self._youtube.client_from_file(await e.file.read())
            except ValueError as error:
                ui.notify(f"Not saved: {error}", type="negative", multi_line=True)
                upload.reset()
                return
            self._youtube.set_client(values)
            saved()

        upload = ui.upload(on_upload=uploaded, auto_upload=True, max_files=1) \
            .props('flat bordered accept=".json" label="The client\'s JSON file"').classes("w-full max-w-[30rem]")
        with ui.expansion("No file? Type the Client ID and Secret instead").classes("w-full text-sm"):
            client_id = ui.input("Client ID").classes("w-full")
            secret = ui.input("Client Secret", password=True, password_toggle_button=True).classes("w-full")

            def save_typed() -> None:
                if not (client_id.value or "").strip() or not (secret.value or "").strip():
                    ui.notify("Both are needed", type="warning")
                    return
                self._youtube.set_client({"client_id": client_id.value, "client_secret": secret.value})
                secret.value = ""
                saved()

            ui.button("Save", icon="save", on_click=save_typed).props("unelevated no-caps")
        show_state()
        with ui.stepper_navigation():
            ui.button("Back", on_click=stepper.previous).props("flat no-caps")

    @staticmethod
    def _next(stepper: ui.stepper, first: bool = False) -> None:
        with ui.stepper_navigation():
            if not first:
                ui.button("Back", on_click=stepper.previous).props("flat no-caps")
            ui.button("Done, next", on_click=stepper.next).props("unelevated no-caps")

    @staticmethod
    def _link(text: str, url: str) -> None:
        with ui.row().classes("items-center gap-1"):
            ui.icon("open_in_new", size="xs").classes("opacity-70")
            outside_link(text, url).classes("text-sm font-medium")

    @staticmethod
    def _text(text: str, faint: bool = False) -> None:
        ui.label(text).classes("text-sm" + (" opacity-70" if faint else ""))

    @staticmethod
    def _list(lines: list[str]) -> None:
        with ui.column().classes("gap-0 pl-2"):
            for line in lines:
                ui.label(f"• {line}").classes("text-sm")

    @staticmethod
    def _picture(name: str, what: str) -> None:
        ui.image(f"{PICTURES}/{name}").props(f'alt="{what}" fit=contain position="0 0"') \
            .classes("w-full max-w-[44rem] rounded border border-gray-500/40")
