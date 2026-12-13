import sys

WEBVIEW2 = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"  # the WebView2 runtime's id in EdgeUpdate


def webview_ready() -> bool:
    """Whether the toolbox's own window (WebviewWindow) can be shown: Windows, pywebview installed and the
    WebView2 runtime there (Windows 11 has it; without it pywebview falls back to Internet Explorer's engine,
    so the Edge app window is used instead)."""
    if sys.platform != "win32":
        return False
    try:
        import webview  # noqa: F401
    except ImportError:
        return False
    import winreg
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{WEBVIEW2}"),
                      (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2}"),
                      (winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\EdgeUpdate\Clients\{WEBVIEW2}")):
        try:
            with winreg.OpenKey(root, key) as found:
                version, _ = winreg.QueryValueEx(found, "pv")
                if version and version != "0.0.0.0":
                    return True
        except OSError:
            continue
    return False
