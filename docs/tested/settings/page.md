# Settings

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| Settings | `/settings` | 2026-10-08 | - | - | - | - |  |
| General | `/settings?show=general` | 2026-10-08 | - | - | - | - |  |
| Other devices | `/settings?show=devices` | 2026-10-08 | - | - | - | - |  |
| Login | `/settings?show=login` | - | - | - | - | - |  |
| Add box filters | `/settings?show=boxes` | 2026-10-08 | - | - | - | - |  |
| What you see | `/settings?show=seen` | 2026-10-10 | - | - | - | - |  |
| Viewer roles | `/settings?show=roles` | - | - | - | - | - |  |
| Event recording | `/settings?show=recording` | - | - | - | - | - |  |
| Fonts | `/settings?show=fonts` | - | - | - | - | - |  |
| Static files | `/settings?show=static` | - | - | - | - | - |  |
| Export / Import | `/settings?show=export` | 2026-11-07 | - | - | - | - |  |
| Log | `/settings?show=log` | - | - | - | - | - |  |
| Sound | `/settings?show=sound` | - | - | - | - | - |  |
| Window | `/settings?show=window` | - | - | - | - | - |  |
| MCP | `/settings?show=mcp` | - | - | - | - | 2026-12-07 | His 12-07: an MCP server so Claude instances help write flows / widgets and run things; "a part in the settings just for MCP". On, key (New / Copy), the claude mcp add line, a switch per kind of tool. Checked 12-07 on a scratch toolbox with the official MCP client (mcp 2.3): 14 tools, read / save flow (arrives off) / test run / refusals. Screenshots desktop + phone |
| About | `/settings?show=about` | - | - | - | - | - |  |
| Export / Import: Save as file or Copy as text (one line of JSON for a chat, files inside up to 1 MB); Import from a file or pasted text (also ```json fences, old .toml / .flows.toml) | `ExportWindow`, `ImportWindow`, `ExportReader`, `ToolboxExport.to_text` | 2026-11-22 | - | - | - | 2026-11-22 | His round 98: "File and clipboard (JSON)" |
| Export: flows in their folders, a folder's tick takes all its flows; Live pages listed too | `ExportPanel.folders`, `ExportFinder.flow_folders` | 2026-11-22 | - | - | - | 2026-11-22 | His round 98: "Add a sub category ... folders"; tried 11-22 (a folder tick) |
| An older export's flows are upgraded on import (settings version in every export) | `SettingsUpgrades.flow` | 2026-11-22 | - | - | - | 2026-11-22 | His 11-22: "Just in case something needs to be converted"; tested with a version 7 Build object |
| Settings version: older settings upgraded once at start (toolbox.toml `[toolbox] settings_version`) | `SettingsUpgrades` | 2026-11-01 | - | - | - | 2026-11-01 |  |
| Newer settings warning next to the toolbox name (press: what it means; phone: icon only) | `HeaderNotice` | 2026-11-01 | - | - | - | 2026-11-01 |  |
| Update: Settings → General (version, Look for updates once a day, Look now), "Update x.y.z" next to the name, its window | `UpdatePanel` | 2026-11-01 | - | - | - | 2026-11-01 | Download and install not tried with a real release yet |
| Update bar: a newer version is also a wide bar on top of every page (What's new and update, Not now until the next start); open pages show or drop it without a reload | `HeaderNotice banner` | 2026-11-22 | - | - | - | 2026-11-22 | His 11-22: "It should be bigger" |
| Update: Which versions (releases only by default, test versions only when picked) | `UpdatePanel which versions` | 2026-11-01 | - | - | - | 2026-11-01 | The backup before an update is only tested by the tests |
| Middle click on a link (and right-click → Open in new window) in the toolbox window: one more toolbox window, no address bar; in a browser tab the browser's own popup as before | `AnotherAppWindow`, `/toolbox/window`, `context_menu.js` | 2026-11-22 | - | - | - | 2026-11-22 | His round 96: "It should open a toolbox window"; tried in an Edge app window with a real middle click |
| Info pop-ups (toasts) let clicks through to what is underneath; only their own buttons take a click | `look.css .q-notification` | 2026-11-01 | - | - | - | 2026-11-01 | Since round 81 only where a page has no info bar, and for Show message |
| Info bar at the bottom of every page: the newest message instead of a pop-up; Debug button with a count of new lines | `InfoBar` | 2026-11-02 | - | - | - | 2026-11-02 |  |
| Debug panel on the right: every message, flow run and box error, search, Clear; the last 10 kept through a restart | `DebugList` | 2026-11-02 | - | - | - | 2026-11-02 |  |
| Debug pop-out window (the panel's ⧉ button, /debug) (not in the toolbox any more) | `/debug` | 2026-11-02 | - | - | - | 2026-11-02 |  |
| Own window, less memory (Edge's extras off, one page process; in start-settings) | `--open lean-window` | 2026-11-03 | - | - | - | 2026-11-03 | off screen, demo; ~240 MB instead of 280-370 |
| Start without a window (headless) | `start-headless.bat` | - | - | - | - | 2026-11-03 | the same as --open none |
| Starter window: how it opens, Start, Open / Restart / Stop, tray icon, "Back up now?" on close | `start-settings.bat` | 2026-11-03 | - | - | - | 2026-11-03 | demo, off screen; ~30 MB |
| Starter: back up the settings (once a day, Back up now; keeps 10 daily + 10 monthly) | `SettingsBackup` | 2026-11-03 | - | - | - | 2026-11-03 |  |
| Settings → Fonts: the fonts, each marked all devices / on this machine only, shown in its own font | `FontsPanel` | 2026-11-18 | - | - | - | 2026-11-18 | His 11-18 (round 93) |
| Add font: upload a file (all devices, license warning) | `FontLibrary.add_file` | 2026-11-18 | - | - | - | 2026-11-18 |  |
| Add font: from this PC by name (on this machine only, warning) or copied in (fonts you installed, all devices) | `InstalledFonts`, `FontLibrary.copy_installed` | 2026-11-18 | - | - | - | 2026-11-18 | Windows' own fonts can't be copied (temp/research/21) |
| Font files put in the fonts folder by hand show up | `FontLibrary.faces` | 2026-11-18 | - | - | - | 2026-11-18 |  |
| One endpoint for every page: /toolbox/fonts/fonts.css (OBS, phone, widgets, alerts, the toolbox) | `font_router`, `Look`, `alerts.html`, `WidgetPage` | 2026-11-18 | - | - | - | 2026-11-18 | Checked: a phone-size page and a sandboxed frame load it |
| Font fields (widget pieces, event lists, alerts) offer the toolbox's fonts with marks | `FontPicker` | 2026-11-18 | - | - | - | 2026-11-18 |  |
| About: name, version, Python, links | `AboutPanel` | 2026-11-24 | - | - | - | 2026-11-24 | His 11-24 |
| "vex.hex" typed on About (not in a field) opens the Dev mode window; on: Settings → Dev (kept in [dev] of that toolbox's settings file) | `AboutPanel`, `DevMode` | 2026-11-24 | - | - | - | 2026-11-24 | His 11-24 easter egg |
| Dev: install a toolbox file (.zip / .tar.gz) like an update: settings backup, stop, swap, start (only a downloaded toolbox) | `DevPanel`, `ToolboxUpdate.prepare_file` | 2026-11-24 | - | - | - | 2026-11-24 | His 11-24; the swap itself not tried with a file yet |
