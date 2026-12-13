from streamer_toolbox.core.app_name import APP_NAME
from streamer_toolbox.core.system.window_close_setting import BACKGROUND, STOP

CANCEL = "cancel"
TEXT = ("Keep the toolbox running in the background? Flows, alerts, overlays, SAMMI and the Live page on your phone "
        "keep working, and the toolbox icon next to the clock opens the window again.")


def ask_on_close() -> tuple[str, bool]:
    """His 12-13: the window's X asks before it closes. A small Windows dialog (WinForms, which the toolbox's
    window already runs on): Keep running in the background / Stop the toolbox / Cancel, and Remember my choice.
    (background | stop | cancel, remember). Call it on the window's own thread (its closing event)."""
    import clr
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Point, Size
    from System.Windows.Forms import (AutoScaleMode, Button, CheckBox, DialogResult, Form, FormBorderStyle,
                                      FormStartPosition, Label)

    form = Form()
    form.Text = APP_NAME
    form.AutoScaleMode = AutoScaleMode.Dpi
    form.FormBorderStyle = FormBorderStyle.FixedDialog
    form.StartPosition = FormStartPosition.CenterScreen
    form.MaximizeBox = form.MinimizeBox = False
    form.ShowInTaskbar = False
    form.TopMost = True
    form.ClientSize = Size(520, 150)
    text = Label()
    text.Text = TEXT
    text.Location, text.Size = Point(16, 14), Size(490, 52)
    keep, stop, cancel = Button(), Button(), Button()
    for button, words, result, x, width in ((keep, "Keep running in the background", DialogResult.Yes, 16, 230),
                                            (stop, "Stop the toolbox", DialogResult.No, 254, 150),
                                            (cancel, "Cancel", DialogResult.Cancel, 412, 94)):
        button.Text, button.DialogResult = words, result
        button.Location, button.Size = Point(x, 74), Size(width, 30)
    remember = CheckBox()
    remember.Text = "Remember my choice (change it in Settings → Window)"
    remember.Location, remember.Size = Point(16, 116), Size(490, 24)
    for control in (text, keep, stop, cancel, remember):
        form.Controls.Add(control)
    form.AcceptButton, form.CancelButton = keep, cancel
    result = form.ShowDialog()
    choice = {DialogResult.Yes: BACKGROUND, DialogResult.No: STOP}.get(result, CANCEL)
    return choice, bool(remember.Checked) and choice != CANCEL
