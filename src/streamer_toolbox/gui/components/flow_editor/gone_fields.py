from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.gui.components.flow_editor.box_dots import box_parameters
from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft

FLOW = "flow."  # a box that runs another flow: flow.<its file name>


def remove_gone_fields(draft: FlowDraft, actions: ActionRegistry) -> list[str]:
    """A box that runs another flow loses the fields that flow has no input for any more, with their wires (his
    11-28: a field left over from an older version of that flow looked like it still did something). Boxes of a
    flow that is gone stay as they are. Returns one line per changed box for the note when the editor opens."""
    lines = []
    for node in draft.nodes:
        if not node.action.startswith(FLOW) or node.action not in actions:
            continue
        action = actions.get(node.action)
        gone = draft.remove_fields(node.id, box_parameters(action))
        if gone:
            names = ", ".join(key.replace("_", " ").capitalize() for key in gone)
            lines.append(f"{node.id} · {action.label or action.name}: {names}")
    return lines
