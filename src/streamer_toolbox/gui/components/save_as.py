import base64
import json

from nicegui import ui

# the browser's own Save as window (Chrome / Edge: showSaveFilePicker); "fallback" = a browser without it, or one
# that refuses because the click is too long ago; "cancel" = he closed the window
_SCRIPT = """
async () => {
  if (!window.showSaveFilePicker) return "fallback";
  try {
    const handle = await window.showSaveFilePicker({suggestedName: %(name)s});
    const writable = await handle.createWritable();
    await writable.write(%(blob)s);
    await writable.close();
    return "saved";
  } catch (e) {
    return e.name === "AbortError" ? "cancel" : "fallback";
  }
}
"""


class SaveAs:
    """Saves text to a file he picks in a Save as window (his round 60: Export folder should ask where). A browser
    without that window gets the file as a normal download, as before."""

    @staticmethod
    async def text(text: str, name: str, mime: str) -> bool:
        """True if the file was saved or downloaded, False if he cancelled."""
        blob = "new Blob([%s], {type: %s})" % (json.dumps(text), json.dumps(mime))
        return await SaveAs._save(blob, name, lambda: ui.download.content(text, name, mime))

    @staticmethod
    async def content(content: bytes, name: str, mime: str) -> bool:
        """The same for a file that isn't text (a .toolbox zip): it goes to the browser as base64."""
        packed = base64.b64encode(content).decode("ascii")
        blob = ("new Blob([Uint8Array.from(atob(%s), c => c.charCodeAt(0))], {type: %s})"
                % (json.dumps(packed), json.dumps(mime)))
        return await SaveAs._save(blob, name, lambda: ui.download.content(content, name, mime))

    @staticmethod
    async def _save(blob: str, name: str, download) -> bool:
        script = _SCRIPT % {"name": json.dumps(name), "blob": blob}
        try:
            answer = await ui.run_javascript(f"({script})()", timeout=600)
        except TimeoutError:
            return False
        if answer == "cancel":
            return False
        if answer != "saved":
            download()
        return True
