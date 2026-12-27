from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.flows.flow_trigger import ROLES, WHO, WHO_MAX
from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.core.flows.flow_library import FlowLibrary

ANYONE = ""
ROLE_CHOICES = {ANYONE: "don't check", "viewer": "a viewer", "sub": "a sub", "vip": "a VIP", "mod": "a mod",
                "broadcaster": "you (the broadcaster)"}


class ListChatCommands(Box):
    """His 12-23: "a flow box listing all commands. Everything `Start · Any platform · Chat message` is set to
    command ... at least the flow folder and flow name listed, to sort the commands out" (for !commands and
    !commands_soundboard without typing every command in)."""

    name = "list_commands"
    label = "List chat commands"
    help = "Every chat command your flows' Chat message triggers start on (set to Command), with the flow, its " \
           "folder and what it does. 'commands' has one object per command, 'names' only the commands, 'text' " \
           "them in one line for chat, e.g. !lurk, !hug, !so"
    group = "Chat"
    outputs = {"commands": "list", "names": "list", "text": "text", "count": "number"}
    labels = {"folders": "Only these folders", "include_off": "Also flows that are off",
              "usable_by": "Only commands usable by", "one_per_flow": "One per flow",
              "separator": "Between them in text"}
    hints = {"folders": "Empty = every folder. e.g. 9. sound board for a !commands_soundboard",
             "include_off": "Off: only flows (and folders) that are on and whose triggers are on",
             "usable_by": "e.g. a viewer: leaves out the commands only mods may use (the trigger's Who)",
             "one_per_flow": "On: a flow with several (!best-fan, !bestfan) gives only its first; the others are "
                             "in its 'also'",
             "separator": "Default , (comma and space)"}

    def __init__(self, library: Callable[[], "FlowLibrary"]) -> None:
        self._library = library
        self.options = {"usable_by": fixed_choices(ROLE_CHOICES)}
        self.many = {"folders": self._folders}

    async def _folders(self) -> list[str]:
        return self._library().folders()

    async def run(self, folders: str = "", include_off: bool = False, usable_by: str = ANYONE,
                  one_per_flow: bool = False, separator: str = ", ") -> dict[str, Any]:
        library = self._library()
        wanted = {part.strip().casefold() for part in str(folders or "").split(",") if part.strip()}
        role = str(usable_by or "").strip().casefold()
        found = []
        for flow in library.all():
            on = flow.enabled and flow.triggers_enabled and not library.folder_settings.off(flow.folder)
            if (not on and not to_bool(include_off)) or (wanted and flow.folder.casefold() not in wanted):
                continue
            for trigger in flow.triggers:
                command = str(trigger.match.get("command", "")).strip()
                if not command or not _is_chat(trigger.kind):
                    continue
                if role and not trigger.matches(trigger.kind, {"command": command, "message": command,
                                                               "role": role}):
                    continue
                found.append({"command": command, "flow": flow.label, "flow_name": flow.name,
                              "folder": flow.folder, "description": flow.description,
                              "platform": trigger.kind.split(".")[0] if "." in trigger.kind else "any",
                              "who": _who(trigger.match), "on": on})
        for entry in found:  # the flow's other commands, e.g. other spellings
            entry["also"] = [c["command"] for c in found if c["flow_name"] == entry["flow_name"]
                             and c["command"] != entry["command"]]
        if to_bool(one_per_flow):
            firsts: dict[str, dict[str, Any]] = {}
            for entry in found:
                firsts.setdefault(entry["flow_name"], entry)
            found = list(firsts.values())
        found.sort(key=lambda c: (c["folder"].casefold(), c["command"].casefold()))
        names = list(dict.fromkeys(c["command"] for c in found))
        between = ", " if separator is None or separator == "" else str(separator)
        return {"commands": found, "names": names, "text": between.join(names), "count": len(names)}


def _is_chat(kind: str) -> bool:
    """Any platform's Chat message, or one platform's (twitch.chat, youtube.chat, ...)."""
    return kind == "chat" or kind.endswith(".chat")


def _who(match: dict[str, Any]) -> str:
    """Who may use it, as the trigger says: the ticked roles, or everyone."""
    for key in (ROLES, WHO, WHO_MAX):
        if str(match.get(key, "")).strip():
            text = str(match[key]).strip()
            return {WHO: f"{text} and up", WHO_MAX: f"{text} and down"}.get(key, text)
    return "everyone"
