import asyncio

from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.files.file_types import FOLDER
from streamer_toolbox.core.files.folder_files import folder_files
from streamer_toolbox.core.interfaces.box import Box


class FilesInFolder(Box):
    name = "files_in_folder"
    label = "Get files in folder"
    help = "Every file in a folder, as a list of full paths (A-Z)"
    group = "Files"
    flow_only = True
    files = {"folder": FOLDER}
    hints = {"sub_folders": "Also the files in its sub folders"}

    async def run(self, folder: str, sub_folders: bool = False) -> list[str]:
        return await asyncio.to_thread(folder_files, folder, "*", to_bool(sub_folders))
