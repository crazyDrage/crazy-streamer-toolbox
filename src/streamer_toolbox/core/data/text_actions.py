from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.data.boxes.build_text import BuildText
from streamer_toolbox.core.data.boxes.change_case import ChangeCase
from streamer_toolbox.core.data.boxes.clean_text import CleanText
from streamer_toolbox.core.data.boxes.cut_text_ends import CutTextEnds
from streamer_toolbox.core.data.boxes.join_list_to_text import JoinListToText
from streamer_toolbox.core.data.boxes.replace_in_text import ReplaceInText
from streamer_toolbox.core.data.boxes.split_lines import SplitLines
from streamer_toolbox.core.data.boxes.split_text import SplitText
from streamer_toolbox.core.data.boxes.text_ends_with import TextEndsWith
from streamer_toolbox.core.data.boxes.text_length import TextLength
from streamer_toolbox.core.data.boxes.text_starts_with import TextStartsWith
from streamer_toolbox.core.data.boxes.trim_text import TrimText
from streamer_toolbox.core.variables.variable_store import VariableStore


class TextActions:
    """Text boxes (SAMMI's String commands): split a chat message into words, join, replace, length, case, clean,
    starts/ends with, cut characters from both ends.

    One Box class per box, in boxes/."""

    def __init__(self, variables: VariableStore | None = None) -> None:
        self._variables = variables  # Build text reads variables by their name in texts

    def add_to(self, actions: ActionRegistry) -> None:
        for box in (BuildText(self._variables), SplitText(), SplitLines(), JoinListToText(), ReplaceInText(), TextLength(), ChangeCase(),
                    TrimText(), CleanText(), TextStartsWith(), TextEndsWith(), CutTextEnds()):
            actions.add_box(box, "text")
