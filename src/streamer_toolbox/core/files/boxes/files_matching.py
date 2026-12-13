import asyncio

from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.files.file_types import FOLDER
from streamer_toolbox.core.files.folder_files import folder_files
from streamer_toolbox.core.interfaces.box import Box


class FilesMatching(Box):
    name = "files_matching"
    label = "Files in folder by name"
    help = "The files in a folder whose name fits a pattern, as a list of full paths (A-Z)"
    group = "Files"
    flow_only = True
    files = {"folder": FOLDER}
    hints = {"pattern": "* is any text, ? one letter: *.jpg, lizard_*.*, meme?.png. Several: *.jpg, *.png",
             "sub_folders": "Also the files in its sub folders"}

    async def run(self, folder: str, pattern: str = "*.*", sub_folders: bool = False) -> list[str]:
        return await asyncio.to_thread(folder_files, folder, pattern, to_bool(sub_folders))
