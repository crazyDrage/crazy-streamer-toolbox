from nicegui import ui


async def sure_to_delete(question: str, detail: str, used: list[str] | None = None) -> bool:
    """A yes/no before deleting, on this screen only (the ConfirmService asks on every open screen): the Flows
    page and the Edit flow page. used: what still uses it and stops working, a line each."""
    with ui.dialog() as dialog, ui.card().classes("w-[28rem] max-w-full gap-4"):
        ui.label(question).classes("text-lg font-semibold")
        ui.label(detail).classes("text-sm opacity-80")
        if used:
            with ui.column().classes("w-full gap-1"):
                ui.label(f"Still used in {len(used)} place{'s' if len(used) > 1 else ''}. That stops working:") \
                    .classes("text-sm font-semibold text-negative")
                with ui.column().classes("w-full gap-1 max-h-48 overflow-y-auto flex-nowrap"):
                    for line in used:
                        ui.label(f"· {line}").classes("text-sm")
        with ui.row().classes("w-full justify-end gap-2"):
            ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("no-caps flat")
            ui.button("Delete", icon="delete", on_click=lambda: dialog.submit(True)) \
                .props("no-caps unelevated color=negative")
    result = await dialog
    if not dialog.is_deleted:  # the page was left while it asked
        dialog.delete()
    return bool(result)
