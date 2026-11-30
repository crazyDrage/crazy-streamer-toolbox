from typing import Any

from streamer_toolbox.core.learn.box_names import BoxNames


class FakeBoxNames(BoxNames):
    """Names as the action ids; Random number's defaults are 1 and 100 like the real box."""

    DEFAULTS = {("logic.random", "lowest"): 1, ("logic.random", "highest"): 100}

    def box(self, action: str) -> str:
        return action

    def help(self, action: str) -> str:
        return f"What {action} does."

    def field(self, action: str, key: str) -> str:
        return key

    def default(self, action: str, key: str) -> Any:
        return self.DEFAULTS.get((action, key))

    def trigger(self, kind: str) -> str:
        return kind
