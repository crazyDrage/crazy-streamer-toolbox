from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.files.boxes.files_in_folder import FilesInFolder
from streamer_toolbox.core.files.boxes.files_matching import FilesMatching
from streamer_toolbox.core.files.boxes.read_lines_file import ReadLinesFile
from streamer_toolbox.core.files.boxes.read_text_file import ReadTextFile
from streamer_toolbox.core.files.boxes.remove_file_ending import RemoveFileEnding
from streamer_toolbox.core.files.boxes.write_text_file import WriteTextFile


class FileActions:
    """File boxes: text files, e.g. a counter an OBS text source shows (SAMMI's lizard_combo.txt), and the files
    in a folder (a soundboard's memes). Flow only: they're not offered over the API or in the SAMMI deck, so no
    caller can read or write files on this PC.

    One Box class per box, in boxes/."""

    def add_to(self, actions: ActionRegistry) -> None:
        for box in (WriteTextFile(), ReadTextFile(), ReadLinesFile(), FilesInFolder(), FilesMatching(), RemoveFileEnding()):
            actions.add_box(box, "file")
