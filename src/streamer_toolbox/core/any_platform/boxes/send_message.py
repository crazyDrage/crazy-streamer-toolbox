from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.connections.connection_manager import ConnectionManager
from streamer_toolbox.core.interfaces.box import Box

# the platforms the toolbox can write in the chat of, and their own Send chat message box (Rumble has no way to;
# Fansly with its Management Session, his 12-11)
SENDERS = {"twitch": "twitch.send_chat", "youtube": "youtube.send_chat", "fansly": "fansly.send_chat"}
TITLES = {"twitch": "Twitch", "youtube": "YouTube", "fansly": "Fansly"}


class SendMessage(Box):
    """His 12-10 ("Make a flow box like the trigger `Any platform`, and add a `send message` box"): one box that
    writes in the chat of the platform named, e.g. the `platform` an Any platform trigger gives, so a flow
    answers where the message came from. Send to all: every platform that is connected right now. Each platform
    is written through its own Send chat message box, as the account its tab says under "Send chat messages as"
    (his 12-10: "a default account to send messages option in the connection")."""

    name = "send_message"
    label = "Send chat message"
    help = "Writes in the chat of the platform you name (e.g. the platform of an Any platform trigger), or with " \
           "Send to all in every connected platform's chat, as the account set on its tab under Send chat " \
           "messages as. Gives the platforms it wrote to"
    group = "Chat"
    labels = {"send_to_all": "Send to all"}
    hints = {"platform": "twitch, youtube or fansly; wire the platform of an Any platform trigger here",
             "send_to_all": "on: every platform that is connected now (Platform isn't needed then)"}
    options = {"platform": fixed_choices(TITLES)}
    outputs = {"sent_to": "list"}

    def __init__(self, actions: ActionRegistry, connections: ConnectionManager) -> None:
        self._actions = actions
        self._connections = connections

    async def run(self, message: str, platform: str = "", send_to_all: bool = False) -> dict[str, Any]:
        if not str(message).strip():
            raise ValueError("Send message: the message is empty")
        if send_to_all:
            targets = [p for p in SENDERS if self._connected(p)]
            if not targets:
                raise ConnectionError("Send message: no platform that can get a chat message is connected "
                                      f"({', '.join(TITLES.values())})")
        else:
            said = str(platform).strip().casefold()
            if not said:
                raise ValueError("Send message: pick a platform, or switch Send to all on")
            if said not in SENDERS:
                raise ValueError(f"Send message: the toolbox can't write in {platform}'s chat "
                                 f"(only {', '.join(TITLES.values())})")
            targets = [said]
        failed = []
        for target in targets:  # one platform failing doesn't stop the others
            try:
                await self._actions.run(SENDERS[target], message=message)
            except Exception as error:  # said below, with the platform's name
                failed.append(f"{TITLES[target]}: {error}")
        if failed:
            sent = [TITLES[t] for t in targets if not any(f.startswith(TITLES[t] + ":") for f in failed)]
            raise RuntimeError("Send message: " + "; ".join(failed)
                               + (f" (sent to {', '.join(sent)})" if sent else ""))
        return {"sent_to": targets}

    def _connected(self, platform: str) -> bool:
        found = next((c for c in self._connections.all() if c.id == platform), None)
        return (found is not None and bool(found.settings.get("enabled"))
                and not self._connections.is_paused(platform) and bool(found.status.ok))
