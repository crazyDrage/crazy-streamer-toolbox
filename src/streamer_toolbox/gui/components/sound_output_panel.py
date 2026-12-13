from nicegui import ui

from streamer_toolbox.core.interfaces.sound_player import SoundPlayer
from streamer_toolbox.core.media.sound_output import SoundOutput

DEFAULT = ""  # the list's first choice: the system's default output


class SoundOutputPanel:
    """Settings → Sound (his 12-12): which output the toolbox's sounds play on (Play sound, the soundboard),
    so a program that changes Windows' default output doesn't take them along. A Test plays a short tone there."""

    def __init__(self, output: SoundOutput, player: SoundPlayer) -> None:
        self._output = output
        self._player = player

    @ui.refreshable_method
    def build(self) -> None:
        ui.label("Sound").classes("text-lg font-semibold")
        ui.label("Where the toolbox's sounds play (Play sound, your soundboard). Pick one, so a program that "
                 "changes Windows' default output doesn't move them.").classes("text-sm opacity-80")
        chosen = self._output.name
        with ui.row().classes("items-center no-wrap gap-2 w-full"):
            select = ui.select({DEFAULT: "System default (follows Windows)", **({chosen: chosen} if chosen else {})},
                               value=chosen, label="Output", on_change=lambda e: self._choose(e.value)) \
                .props("outlined dense").classes("flex-1 min-w-0")
            ui.button("Test", icon="volume_up", on_click=self._test).props("no-caps outline") \
                .tooltip("Plays a short tone on the chosen output")
        missing = ui.label("").classes("text-sm text-warning")
        ui.label("Counts at once, no restart. Videos (Play video once) play in OBS: their sound goes where OBS "
                 "sends it.").classes("text-xs opacity-60")

        async def load() -> None:  # reading the outputs takes a moment: the page doesn't wait for it
            try:
                names = await self._player.outputs()
            except Exception as e:  # no sound system: the choice stays as it is
                missing.set_text(f"The outputs can't be read: {e}")
                return
            choices = {DEFAULT: "System default (follows Windows)"} | {n: n for n in names}
            if chosen and chosen not in names:
                choices[chosen] = f"{chosen} (not there now)"
                missing.set_text("Not there now (closed or unplugged): sounds play on the system default until "
                                 "it is back.")
            select.set_options(choices, value=chosen)

        ui.timer(0.1, load, once=True)

    def _choose(self, name: str | None) -> None:
        self._output.choose(name or DEFAULT)
        self.build.refresh()

    async def _test(self) -> None:
        try:
            await self._player.test()
        except Exception as e:
            ui.notify(f"The test didn't play: {e}", type="negative")
