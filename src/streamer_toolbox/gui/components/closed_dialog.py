from nicegui import ui


def closed_dialog(dialog: ui.dialog) -> None:
    """Removes a window that was closed; one whose page went away (a reload while it was open) is gone already."""
    if not dialog.is_deleted:
        try:
            dialog.delete()
        except ValueError:
            pass
