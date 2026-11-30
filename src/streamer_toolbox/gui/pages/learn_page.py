from urllib.parse import quote

from nicegui import ui

from streamer_toolbox.core.flows.default_flows import DefaultFlows
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_pack import FlowPack
from streamer_toolbox.core.learn.learn_library import LearnLibrary
from streamer_toolbox.core.learn.learn_topic import LearnTopic
from streamer_toolbox.core.learn.practice_book import PracticeBook
from streamer_toolbox.core.learn.practices import PRACTICES
from streamer_toolbox.gui.components.sure_to_delete import sure_to_delete

EXAMPLES = "Examples"  # the folder "Add to my flows" puts a page's example flow in
SECTION_ICONS = {"First steps": "school", "Practice": "sports_esports", "Examples": "lightbulb"}


class LearnPage:
    """Learn (his round 66: "a tab only to help building flows ... to teach and understand how this toolbox
    works", between Plugins and Settings): the pages of LearnLibrary by section. /learn is the overview,
    /learn?show=<section> one section's pages, /learn?show=<page id> one page; the side list has the sections
    with their pages as sub rows. A page with an example flow has "Add to my flows": a copy in the folder
    Examples, switched off. A practice page has "Start the practice": it makes the practice's flow (switched
    off, folder Practice) and opens it; the editor shows the steps. An example flow also has "Build it yourself":
    its practice (PracticeBook), the same steps made from the flow."""

    def __init__(self, library: LearnLibrary, default_flows: DefaultFlows, flows: FlowLibrary | None = None,
                 practices: PracticeBook | None = None) -> None:
        self._practices = practices
        self._library = library
        self._default_flows = default_flows
        self._flows = flows

    def side_items(self) -> list[tuple[str, str, str] | tuple[str, str, str, bool]]:
        items: list[tuple[str, str, str] | tuple[str, str, str, bool]] = []
        topics = self._library.topics()
        for section in self._library.sections():
            items.append((section, f"/learn?show={quote(section, safe='')}", SECTION_ICONS.get(section, "menu_book")))
            items += [(t.title, f"/learn?show={t.id}", "article", True) for t in topics if t.section == section]
        return items

    def build(self) -> None:
        show = ui.context.client.request.query_params.get("show", "")
        topic = self._library.get(show) if show else None
        if topic is not None:
            self._topic(topic)
        elif show in self._library.sections():
            self._sections([show])
        else:
            ui.label("How the toolbox works, step by step, and examples you can copy into your flows.") \
                .classes("text-sm opacity-80")
            self._sections(self._library.sections())

    def _sections(self, sections: list[str]) -> None:
        topics = self._library.topics()
        for section in sections:
            with ui.row().classes("items-center gap-2 mt-2"):
                ui.icon(SECTION_ICONS.get(section, "menu_book")).classes("text-xl text-primary")
                ui.label(section).classes("text-lg font-semibold")
            with ui.element("div").classes("grid gap-3 w-full sm:grid-cols-2 xl:grid-cols-3 items-stretch"):
                for topic in (t for t in topics if t.section == section):
                    with ui.link(target=f"/learn?show={topic.id}").classes("no-underline text-inherit"), \
                            ui.card().classes("w-full h-full gap-1 cursor-pointer hover:bg-gray-500/10"):
                        with ui.row().classes("items-center no-wrap gap-2 w-full"):
                            ui.label(topic.title).classes("font-semibold flex-1")
                            if topic.practice in PRACTICES:
                                ui.icon("sports_esports").classes("opacity-60").tooltip("Try it yourself, step by step")
                            if topic.flows is not None:
                                ui.icon("account_tree").classes("opacity-60").tooltip("Has an example flow")
                        ui.label(self._first_line(topic)).classes("text-xs opacity-70")

    def _topic(self, topic: LearnTopic) -> None:
        ui.link(f"← {topic.section}", f"/learn?show={quote(topic.section, safe='')}").classes("text-sm")
        with ui.card().classes("w-full max-w-3xl gap-2"):
            ui.label(topic.title).classes("text-lg font-semibold")
            ui.markdown(topic.text, extras=["tables", "fenced-code-blocks"]).classes("tb-learn w-full")
            if topic.flows is not None:
                self._add_button(topic)
            if topic.practice in PRACTICES and self._flows is not None:
                self._practice_buttons(topic.practice)

    def _practice_buttons(self, name: str) -> None:
        practice = PRACTICES[name]
        there = self._flows.get(name) is not None

        def start() -> None:
            if self._flows.get(name) is None:
                self._flows.save(practice.new_flow())
            ui.navigate.to(f"/flows/edit?flow={name}")

        async def again() -> None:
            if await sure_to_delete(f"Start {practice.title} over?",
                                    f"Your practice flow {name} is made new: what you built in it goes."):
                self._flows.save(practice.new_flow(), name)
                ui.navigate.to(f"/flows/edit?flow={name}")

        ui.separator()
        with ui.row().classes("items-center gap-3"):
            ui.button("Go on with the practice" if there else "Start the practice", icon="sports_esports",
                      on_click=start).props("no-caps unelevated")
            if there:
                ui.button("Start over", icon="restart_alt", on_click=again).props("no-caps flat")
        ui.label(f"Makes the flow {practice.new_flow().label!r} in the folder Practice, switched off, and opens it. "
                 "The steps show above the boxes and tick themselves off.").classes("text-xs opacity-60")

    def _add_button(self, topic: LearnTopic) -> None:
        pack = FlowPack.from_text(topic.flows.read_text(encoding="utf-8"))
        labels = [f.label for f in pack.flows]

        def add() -> None:
            added, _there = self._default_flows.add(topic.flows, EXAMPLES)
            if added:
                ui.notify(f'Added to "{EXAMPLES}" (off): ' + ", ".join(added), type="positive")
            else:
                ui.notify(f'It is in "{EXAMPLES}" already', type="info")
            link.set_visibility(True)

        ui.separator()
        with ui.row().classes("items-center gap-3"):
            ui.button("Add to my flows", icon="playlist_add", on_click=add).props("no-caps unelevated")
            link = ui.link(f"Open {EXAMPLES}", f"/flows?show={quote(EXAMPLES, safe='')}").classes("text-sm")
            link.set_visibility(False)
            if self._practices is not None:
                for flow in pack.flows:
                    text = "Build it yourself" + (f": {flow.label}" if len(pack.flows) > 1 else "")
                    ui.button(text, icon="sports_esports",
                              on_click=lambda f=flow: ui.navigate.to(f"/flows/edit?flow={self._practices.start(f)}")) \
                                  .props("no-caps outline").tooltip("A practice flow of your own: the steps build this flow "
                                                          "box by box and say what each box does")
        ui.label(f'A copy of "{", ".join(labels)}" in the folder {EXAMPLES}, switched off: change it, then switch '
                 "it on.").classes("text-xs opacity-60")

    @staticmethod
    def _first_line(topic: LearnTopic) -> str:
        """The page's first sentence, for its card."""
        line = topic.text.split("\n\n", 1)[0].replace("\n", " ").replace("**", "").replace("`", "")
        line = line.removeprefix("What it does: ")
        return line[:1].upper() + line[1:]
