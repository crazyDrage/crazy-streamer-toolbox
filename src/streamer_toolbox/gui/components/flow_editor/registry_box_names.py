import inspect
from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.actions.registered_action import RegisteredAction
from streamer_toolbox.core.learn.box_names import BoxNames
from streamer_toolbox.gui.components.flow_editor.param_input import field_label
from streamer_toolbox.gui.components.flow_editor.trigger_kinds import TRIGGER_KINDS


class RegistryBoxNames(BoxNames):
    """The names the editor shows (Add box, the box form, Add trigger), for a practice's steps. A box that isn't
    there now (a plugin switched off) keeps its id as its name."""

    def __init__(self, actions: ActionRegistry) -> None:
        self._actions = actions

    def _action(self, action: str) -> RegisteredAction | None:
        return self._actions.get(action) if action in self._actions else None

    def box(self, action: str) -> str:
        found = self._action(action)
        return (found.label if found and found.label else "") or action

    def help(self, action: str) -> str:
        found = self._action(action)
        return found.description.strip() if found else ""

    def field(self, action: str, key: str) -> str:
        found = self._action(action)
        return (found.labels.get(key) if found else None) or field_label(key)

    def default(self, action: str, key: str) -> Any:
        found = self._action(action)
        try:
            parameter = inspect.signature(found.handler).parameters.get(key) if found else None
        except (TypeError, ValueError):
            return None
        return None if parameter is None or parameter.default is inspect.Parameter.empty else parameter.default

    def trigger(self, kind: str) -> str:
        return TRIGGER_KINDS.get(kind, ("", kind))[1]
