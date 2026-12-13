from pathlib import PureWindowsPath

from streamer_toolbox.core.interfaces.box import Box


class RemoveFileEnding(Box):
    name = "remove_file_ending"
    label = "Remove file ending"
    help = "A file's name without its ending (.mp3, .png): just the name, and the full path without it"
    group = "Files"
    flow_only = True
    outputs = {"name": "text", "path": "text"}
    hints = {"file": "A name or a full path: C:/memes/bonk.mp3 gives bonk and C:/memes/bonk"}

    async def run(self, file: str) -> dict[str, str]:
        text = str(file).strip().strip('"')
        ending = PureWindowsPath(text).suffix  # takes / and \ alike
        without = text[:-len(ending)] if ending else text
        return {"name": PureWindowsPath(without).name, "path": without}
