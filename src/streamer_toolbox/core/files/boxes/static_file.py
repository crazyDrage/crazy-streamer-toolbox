from streamer_toolbox.core.files.static_folder import StaticFolder
from streamer_toolbox.core.interfaces.box import Box


class StaticFile(Box):
    """A file of the static folder and its address (his 11-30: "the static folder should get a seperate box, where
    we can only select from the static folder"), e.g. a mod icon for Event · Send chat. The field lists the
    folder's files (subfolders too); nothing outside it can be picked or given.
    "None" gives empty texts (his 11-30: "It is for removing an option", e.g. no icon for this viewer)."""

    name = "static_file"
    label = "Get static file address"
    help = "A file of the static folder (Settings → Static files), e.g. a mod icon; gives its address for overlays"
    outputs = {"address": "text", "file": "text"}
    group = "Media"
    labels = {"file": "File"}
    hints = {"file": "The files in the static folder (add more in Settings → Static files). None: empty texts out"}

    def __init__(self, folder: StaticFolder) -> None:
        self._folder = folder
        self.options = {"file": self.file_names}

    async def file_names(self) -> dict[str, str]:
        return {"": "None", **{inside: inside for inside in self._folder.files()}}

    async def run(self, file: str = "") -> dict[str, str]:
        inside = str(file or "").strip()
        if not inside:
            return {"address": "", "file": ""}
        found = self._folder.file(inside)
        if found is None:
            raise ValueError(f"the static folder has no file {inside[:120]!r} (Settings → Static files)")
        return {"address": self._folder.address(inside), "file": str(found)}
