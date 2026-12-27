# Architecture

How the code is laid out, and where a new piece goes.

Rules: interfaces are `abc.ABC` classes in `core/interfaces/`, one per file; data are (frozen) dataclasses;
one class per file (tests and fakes too); pathlib; PEP 8. A folder holds one kind of thing; helpers go in a
sub folder named after what uses them.

## Folder map (`src/streamer_toolbox/`)

```
__main__.py              the start: arguments, the launcher (runs the toolbox as a child, restarts it, shows
                         the tray icon: gui/services/ToolboxTray, not with --tied), ui.run
starter/                 the starter (his round 84; start-settings.bat / .sh): a Tkinter window + pystray tray icon to
                         start the toolbox with (how it opens, Open / Restart / Stop, backups). StarterApp does the
                         work without the window (ToolboxLauncher in a thread, the daily backup); loads none of
                         the web code (~30 MB instead of the old launcher's ~80). Its choices: core/system/
                         starter_settings (starter.json in the settings folder, written atomically); backups:
                         core/system/settings_backup + backup_policy (newest per day / month, 10 + 10)
assembly/                putting the toolbox together, without starting it: toolbox_assembly.assemble() (the
                         one place where the pieces are wired: connections, boxes, flows, pages),
                         BuiltInConnections (the list of connections, in the order of their tabs),
                         OwnBoxes (the boxes that belong to no program)
core/                    shared building blocks, no service-specific code. Every box is a Box class (core/
                         interfaces/box.py) in the boxes/ folder next to the group that adds it (core/<area>/
                         boxes/, connections/<id>/boxes/), one per file; see docs/ai/code/action.md
  interfaces/            every interface: Connection, VideoProbe, LayoutPolicy, SceneItemEditor,
                         ObsConnectionChecker, ConfirmService, MessageService, PageOpener, PluginContext,
                         ToolboxPlugin, SoundPlayer, MessageInbox; and what a plugin adds, one class per kind: Box, Trigger,
                         Tool, Page, Panel, Listener, FieldEditor
  actions/               ActionRegistry (every runnable action by name), RegisteredAction, action descriptions;
                         JsonBoxes + JsonBox + JsonBoxField (boxes written as JSON: a folder of *.json, each box
                         one request with fields whose kinds are ValueKinds names; first user: connections/obs/
                         boxes/; plugins: ctx.add_json_boxes; docs/ai/code/action.md has the file's shape);
                         BoxFilter (a named pick of categories "obs", sub groups "obs/Media" and single boxes,
                         minus `without`), BoxFilterStore (the basic ones + his own in config/box_filters.json),
                         BoxFilterDraft (one being edited: boxes / whole groups in and out) for the Add box window;
                         wip_boxes (WIP_BOXES: boxes parked because they don't do what they should yet, with the
                         reason; ActionRegistry.park leaves them out of all(), get / run still know them;
                         `[wip] show = true` in toolbox.toml shows them)
  testing/               what has to be tested before a build offers it. TestItem (a page, trigger, box, tool
                         or connection, with its file in the record), TestInventory (all of them in the side
                         menu's order, from the registry and the lists main has), TestList (the record as text in
                         docs/tested/, in git, sorted like the menu: <tab>/page.md, flows/triggers/<program>.md,
                         flows/boxes/<category>/<group>.md, tools/<tool>.md, connections/<id>.md; per row
                         "AI checked" (the day Hex tried it), three checks, the day and a note; tested = all
                         three). Every copy (the project folder and every build) has everything since
                         10-10; the old builds without what is untested (`package tested_only`) went 10-23.
                         The files are made by devtools/tested, not at start, and ticked in its test window,
                         not in the toolbox. TestGate tells the record what there is and writes the three
                         checks onto every box (RegisteredAction.is_tested /
                         is_understandable / is_usable). TestView: what he sees by them (Settings → What you
                         see, gui/components/test_view_panel): modes normal and testing, and a tick per
                         check a thing may miss (MAY_NOT: "May not work", ...): normal shows what misses only
                         ticked checks, testing only what misses a ticked one, plus the Debug box (core/flows/debug_actions: takes a value,
                         shows it in the Live page's Recent list, gives it on) and the Value box);
                         the Add box window, the Add trigger window, the Tools page and the Connections page
                         (overview and menu; a hidden connection stays connected, pages are never hidden) ask it. His own flows
                         are always shown; a flow keeps what it already uses.
                         the test toolbox (docs/tested/test-toolbox.bat, also started by test-window.bat) is the
                         toolbox with `--settings temp/test_settings --port 8855`; TestList.numbers numbers the rows
  config/                ToolboxConfig + its dataclasses (reads config/toolbox.toml), ConfigTableWriter
  connections/           the framework around Connection: ConnectionBase, ConnectionManager,
                         ConnectionStatus, ConnectionState, SettingField, NotConnectedError; connection_kinds
                         (Connection.kind: the groups of sort by Type) and connection_sorting (the overview's
                         Name / Type / Connected order, the side menu's too);
                         boxes/wait_until_connected = logic.wait_until_connected (his 11-22: after Start connection's program;
                         looks at the status, ConnectionManager.check = one keep_alive every 2 s while it waits)
                         boxes/is_connected = system.is_connected (his 12-09: Programs · Is connected, then /
                         else like If; one check, never waits; switched off = else)
  layout/                box maths (pure)
  media/                 video size + length probing (Mp4HeaderProbe: tkhd / mvhd), VideoActions (video.info:
                         width, height, seconds, orientation); sound: MiniaudioSoundPlayer + SoundActions
  alerts/                Alert, AlertQueue (one alert at a time to every listening overlay page; an alert's
                         files get one-time names under /overlay/file/), AlertActions (alert.show / alert.clear;
                         an alert of the list plays through its event's Send box, core/event_types),
                         AlertRule + AlertStore (config/alerts.json: his list of alerts, each with a name, inputs
                         (AlertInput: text / number / picture / sound, the amount), on / items / seconds / volume),
                         alert_starters (the usual ones: follow, sub, ...; their inputs, named like the event
                         types' values); each alert plays on an event type (AlertRule.event, core/event_types),
                         AlertBackup (keep the line through a restart),
                         AlertLook (where the list is on the screen, animations: ready ones or its own
                         AnimationSteps, text defaults; per rule, sent with the alert), AlertItem (round 104: a
                         rule is a list of items, text / picture / video / sound, each in the list or in free
                         position on the canvas; text has font, size, colour, outline), old_alert_items (files
                         from before round 104: text / picture / sound / pieces → items, a piece on the picture
                         keeps its canvas spot), AlertVariation (another text / picture / sound from an amount:
                         replaces the first such item)
  event_types/           Overlay → Events (his round 78): EventType (a name, its EventValues: name, default,
                         kind, "also known as"; the type's own "also known as"; default / hidden) and
                         EventTypeStore (config/event_types.json, his order; default_event_types.DEFAULTS are added
                         once each, hidden until something uses them). EventSender (one event to every widget and
                         alert that uses it, or "only to" one), EventActions (a box per type: event.send.<name>,
                         "Send <name>"), EventFlows (a type's own flow in the folder Events: trigger → Send box,
                         made once), EventUsers (who uses which type; picking one; an alert's inputs follow its
                         event; renames reach widgets, alerts and flows), EventConversion (once: round 74's widget
                         inputs and round 65's alerts become events, their boxes in flows Send boxes "only to";
                         EventsUpgrade = settings version 1; leftovers() every start, flow() for an import)
  upgrades/              the settings folder's version (next release plan, part 3): SETTINGS_VERSION, SettingsUpgrade
                         (one step: run() on the folder, flow() on an imported flow), SettingsUpgrades (runs the
                         steps newer than toolbox.toml's [toolbox] settings_version, in order, once; a newer
                         toolbox's settings are left as they are; exports carry the number, an older one is
                         upgraded on import, a newer one refused; newer settings → a HeaderNotice next to
                         the app name: AppShell.notices). Every version's changes: docs/SETTINGS_CHANGES.md;
                         AccountsUpgrade = version 2 (Twitch accounts folder, chat_deleted + delete-messages)
  widgets/               custom widgets in StreamElements' format (docs/WIDGETS.md): Widget, WidgetStore
                         (config/widgets/<name>/: the four parts, values.json, store.json), widget_events
                         (se_event: a toolbox event as their listener + event), WidgetSession (their "session
                         data"), WidgetHub (what flows send a widget's pages; EventBus → only the session data; Test, reload; items a flow showed or hid, box widget.item = WidgetItemActions, pieces may start hidden: toolbox.hidden), WidgetPage (builds
                         the page: field values filled in, widget.js, his code); example/ = the example widget;
                         the event types a widget gets (Widget.events, events.json; core/event_types); WidgetInput
                         = round 74's inputs.json, read once by EventConversion;
                         StreamElementsImport (the custom widgets of one of his StreamElements overlays, through
                         their API, read only); StreamElementsElements (one of his "Elements" = a settings
                         file without code: becomes a widget whose JS hands the settings to
                         gui/static/overlay/element.js, its files copied into the widget's media/ folder);
                         WidgetSession keeps the latest / recent / totals in config/cache/widget_session.json;
                         StreamElementsMedia (the files a widget names at StreamElements' servers, kept in its
                         media folder; streamelements_media.json; the widget's stand-in serves the copies),
                         WidgetHelpers (the outside scripts / style sheets a widget's HTML loads, kept in its
                         media folder; helpers.json; the page then loads the copies),
                         WidgetSafety (per widget, safety.json: the page's sandbox and its allowed hosts, as
                         response headers; api/widget_sandbox_middleware lets the sandboxed page reach its own
                         routes); LatestFollowers (Twitch's follower list → the session data)
  tips/                  TipActions: tip.fire = "Tip came in", the way in for tips from any service (a flow,
                         SAMMI, the API) → the `tip` event: Tip trigger, Tip alert, widgets' tip-latest
  values/                ValueKind (a kind of value a box field can hold, by name: how it is typed, what is
                         sent), ValueKinds (the global ones: text, number, whole_number, yes_no, color, time,
                         list, object, file, folder, image, sound, video, media; a connection or plugin adds its
                         special ones, e.g. "obs.scene"). Used by the boxes written as JSON
  exports/               Settings → Export / Import (his round 86: "export with everything connected"):
                         ExportFinder (from what he picks, everything connected: an alert's event, the flows
                         that send it, the flows those run as boxes, their global variables and files; Live
                         buttons and other users of the event offered, not ticked), ToolboxExport (the .toolbox
                         file: a zip with manifest.json + files; never secrets/), ExportImporter (each part new /
                         the same / taken → Replace, Keep both, Skip; what it needs but can't bring; files into
                         media/<export title>/), ExportPart, ImportRow. Round 98: a file or text for the
                         clipboard (ToolboxExport.to_text: one line of JSON, files as base64 up to 1 MB);
                         ExportReader takes a zip, pasted JSON or an old .toml / .flows.toml; Live pages
                         ("page") and buttons; replace_settings (an edit page's Import); onto_page. GUI: one
                         ExportWindow + ImportWindow for every button (export_panel, flows page, ItemExchange
                         for alerts / widgets / events, LiveExchange)
  templates/             TemplateLibrary (round 98): shipped/ + <settings>/templates, each a .toolbox export
                         with title and description; gui/pages/templates_page.py (the tab before Learn)
  files/                 FileActions (file.write_text / read_text, flow only); FileBrowser (a folder's sub
                         folders and files by ending → FolderListing, where the file window opens, places to jump
                         to), file_types (VIDEO / AUDIO / IMAGE / MEDIA_TYPES, ANY_FILE, FOLDER)
  security/              SecretVault (the optional login, Settings → Login: encrypts the files in
                         config/secrets/, scrypt + Fernet; SecretPath reads and writes through it;
                         SecretsLockMiddleware + UnlockPage hold everything back until the password;
                         StartOnce starts connections, timers and loads once it is open);
                         RemoteAccess (who may open the pages: this PC always, other devices with the [access]
                         password when [api] host = 0.0.0.0), PasswordHash (salted PBKDF2), LoginThrottle, SignedInDevices
                         (signed-in browsers by session cookie id, config/signed_in_devices.json)
  network/               NetworkFinder (Tools → Network devices, box network.find_device): own_networks (ifaddr), wake (one
                         empty UDP packet per address), NeighborTable (ABC; WindowsNeighbors: arp -a + SendARP,
                         LinuxNeighbors: ip neigh). Only searches when asked; every found address is asked again,
                         because the system's list keeps devices that left. find(mac, ip): the last address first,
                         the whole network only when it isn't there. DeviceList (gui) is the search on the Tools
                         page and in the box's window (DeviceInput, field editor "network_device")
  screen/                ScreenWindows (several, a tab each; "Add monitor") of ScreenWindow (Tools → On my screen,
                         ScreenWindowTool): a widget see-through and click-through
                         over one monitor. ScreenWindowSetting list in config/screen_windows.json (screen_window.json before); MonitorFinder (ABC;
                         WindowsMonitorFinder, real pixels); HelperProcess (ABC; SubprocessHelper) runs the program
                         streamer_toolbox.screen_window (pywebview + SeeThroughWindow: backdrop off, DWM frame over
                         the whole window, layered/transparent styles, display affinity for hide from capture) and
                         sends it the whole state as a JSON line per change; its input ending closes it. Hotkeys
                         come as key.pressed from the Keyboard connection (wants_key lets them through). Box screen.window
                         (ScreenWindowActions): show / hide / switch, how much it shows for this run
  popups/                PopupActions: popup.message (Show message), popup.ask (Ask yes or no; ports yes / no /
                         no_answer) and popup.pick (Ask to pick from list; picked / cancelled / no_answer) on every open toolbox screen, through MessageService and ConfirmService
  data/                  ListActions (list.add / remove / contains / size / get / random), JsonActions (json.read /
                         write), box_value helpers (to_list, to_bool, same = If-style equality, kind_of /
                         understand / to_kind: number / text / yes/no / list / object); ObjectActions (object.get /
                         has / keys / values / set / remove / build: on wired objects, changing gives a new one),
                         TextActions (text.split / join / replace / length / case / trim)
  system/                ProgramActions (system.run = Run program and wait: output / exit code / timeout, flow only;
                         system.open_website = Open website: webbrowser.open, http(s) or an .html file on this PC, flow only;
                         system.start_steam_game = Start Steam game: steam://rungameid/<App ID> through webbrowser.open, flow only),
                         ConnectionPrograms (his 11-22: Connection.program = its program's file names; the path
                         in toolbox.toml [programs], set on its tab (ProgramRow: searched only when he presses Add program
                         path or Find, his "not just because we can") with ProgramFinder:
                         RunningPrograms first, then InstalledPrograms = App Paths, Settings → Apps, Steam;
                         system.start_program = Start connection's program, start_detached: lives on without the toolbox;
                         system.close_program = Close program: ProgramCloser by file names, process_close =
                         WM_CLOSE to its windows (Linux SIGTERM) or End task with Force),
                         TimeActions (time.now = Get date and time, time.since); ToolboxLauncher, ToolboxRestart,
                         ParentWatch (see "Starting and restarting"); the toolbox's own update (next release
                         plan, part 1): ToolboxUpdate (GitHub's newest release at every start and every 6 hours, newer than
                         core/app_version.APP_VERSION → ToolboxRelease; prepare() downloads, checks the SHA-256,
                         unpacks, writes ready.json), the toolbox ends with UPDATE_EXIT_CODE, the launcher's
                         UpdateStarter runs update_swap with the NEW Python (src/ and python/ replaced whole, other
                         files copied over, config/ never touched, the old ones back on a failure) and ends;
                         the swap starts the toolbox again. gui: UpdatePanel (Settings → General, the header's
                         "Update x.y.z" HeaderNotice and its window). Only a download installs (python/, no .git).
                         prepare_file() takes a toolbox file from this PC instead (no download, the same steps
                         after it): Settings → Dev (gui DevPanel), shown only in dev mode (DevMode, [dev] enabled,
                         switched by typing "vex.hex" on Settings → About, gui AboutPanel; his 11-24 easter egg).
                         Test versions: app_version.STAGES (dev < alpha < beta < rc < release), ToolboxUpdate
                         .channel ([update] channel; anything but "release" reads every release, not "latest");
                         back_up() zips the settings folder into backups/ before the swap
  web/                   HttpActions: web.request (GET/POST/..., query, JSON body, headers → {status, ok, body},
                         JSON body already read; httpx transport injectable for tests); WebBoxes + WebTarget:
                         boxes that call a web API written as JSON only (target, input, output; plugins without
                         code)
  events/                EventBus: events (twitch.redeem, twitch.chat, timer) go to every listener as tasks;
                         EVENT_FIELDS: the data keys each event gives (Start box dots; keep in step with publish());
                         RoleBook: the bus's `fill`: every event that names a viewer gets a `role` (the one of
                         their last chat message; only chat tells it), for a trigger's roles / who / who_max;
                         RoleLoading (the setting: chat / start / every x minutes) + RoleLoader (loads a
                         platform's lists into the book; Twitch: connections/twitch/twitch_role_list);
                         ChatMemory: the newest chat messages by id, for the box "Get chat message"
  flows/                 Flow = FlowNode boxes + FlowWire wires (+ inputs, triggers; `enabled` / `triggers_enabled`:
                         his two switches, runner and trigger router leave a switched-off one alone); FlowStore (one .toml per flow,
                         also templates; reads old [[steps]] files as a chain); FlowRunner (runs from a Start box along
                         wires, parallel per output, If picks then/else, Repeat fires a list of ports in turn,
                         fills ${var.x} ${input.x} ${event.x} ${get.action} ${box.n3.x}, save_as); box_wire helpers
                         (${box...} data wires); FlowOutline (graph → SAMMI-like list); FlowUses (where a flow is used);
                         LogicActions (If, Repeat, For each, Wait, Random, Set / Add to variable, Set field); FlowLibrary (keeps
                         flow.<name> actions in step with the files; export / import a flow as .toml text); DefaultFlows (a connection's default_flows() file or a Learn example: in switched off, only the missing ones); FlowTriggerRouter (EventBus → flows whose
                         triggers match, * wildcards); TimerClock (timer triggers, "every N seconds")
  history/               EventHistory (the toolbox's own dated record of follows, subs, cheers, raids, tips:
                         config/history/events.jsonl; sums per session / week / month / all time, top
                         givers), HistoryActions (boxes)
  learn/                 the Learn tab's pages: LearnLibrary reads topics/<id>.md (TOML head between +++:
                         title, section, order) and an example flow topics/<id>.flows.toml next to it
  events/common_events   CommonEvents: each platform's event also as the common one (chat, follow, sub,
                         resub, gift, cheer, raid, redeem, online, offline) with `platform` + `source`
  points/                the toolbox's own currency: PointStore (config/points/points.json, per viewer and
                         platform; kept by user_id when known, so renames keep points; a damaged file is
                         copied aside, never overwritten with nothing), PointHistory (points/history.jsonl,
                         every change with why, two files of 5 MB at most), PointRules ([points] in
                         toolbox.toml), PointEarner (EventBus → chatters paid every few minutes, bonuses, the
                         points chat command), PointActions (boxes)
  variables/             VariableStore: the variables, one JSON file each (config/variables/<name>.json);
                         VariableGroups (variables.groups: variable_groups.json {name: group}; NO_GROUP
                         "No group" = in none, never a group's name; remember() keeps a group typed in a box
                         until a variable is in it, not saved). boxes/variable_box.py: what every variable box
                         shares: groups_and_none, names_in_group, in_group (reading: only that group counts),
                         keep_in_group (writing: put / "No group" takes out / "" leaves it), GROUP_HINT.
                         VariableNames (variables.text_names: variable_names.json {name: name in texts}, one
                         name one variable; his 12-11 [Sub points]); TextValues fills {name} and [name] in a
                         text: a value of its own first (Build text's lines), then a variable by that name
  connections/left_out   LEFT_OUT: the connections this copy leaves out (empty in the project; a build
                         adds the untested ones at start, see core/testing), and
                         which events go with a connection (hides triggers of off / left-out ones)
  (plugins)              PluginContext (core/interfaces) is a plugin's only door. ctx.add(thing) takes one
                         class per kind (Box, Trigger, Connection, Tool, Page, Panel, Listener, a FieldEditor
                         class, an APIRouter) and maps it onto the add_* methods (the older way, api 1 to 3):
                         boxes with everything a box can have, ONE connection (collected in UiRegistry.connections, joined to the
                         built-in ones in assembly/BuiltInConnections, configured from its [<id>] table), triggers (written
                         into EVENT_FIELDS and TRIGGER_KINDS at load), publish / on_event on the EventBus.
                         the example plugin (plugins/examples/example/, not loaded there; kept apart from this repository) is the
                         guided tour of all of it
connections/             ONLY the connection classes, one per service
  obs_connection.py  sammi_connection.py  mixitup_connection.py  vts_connection.py  twitch_connection.py
  streamelements_connection.py  streamlabs_connection.py  rumble_connection.py  youtube_connection.py
  fansly_connection.py (a LineConnection on the chat socket of Fansly's website: join the chatroom, "p" every
  10 s; no login, read only)
  websocket/             SocketConnection (the base of every websocket connection, his 11-21 rule: a send
                         that fails while connected restarts the connection and goes once more, no "on
                         disconnect" in between; a second failure = disconnected); VisitConnection (open,
                         send one text, close, through SocketMessageSender: VNyan, Warudo); RequestSocket (a
                         websocket that stays open and talks JSON: requests matched to their answers by an
                         id, the program's own messages, connects again by itself: once at once without
                         telling an error, then slower; AnswerLostError = the line closed before the answer,
                         not sent again); LineConnection (the connection class around one RequestSocket:
                         start / stop / test / _ask); SocketInbox (messages FROM a program that connects to
                         the toolbox's address → <id>.message, with its key and known types: Warudo, VNyan)
  tits/                  TitsActions (throw an item, activate a trigger, by name). The connection has two
                         websockets: /websocket for requests, /events → tits.hit / trigger_started / _ended
  streamerbot/           StreamerbotActions (run an action by name, code trigger, get global, write in
                         chat), streamerbot_events (the password answer; an event → streamerbot.event)
  firebot/               FirebotActions (run a preset effect list by name, custom variables, counters) over
                         Firebot's web API. Send only
  lumia/                 LumiaActions (command, alert, colour, anything else) over Lumia's Send API; the
                         connection's websocket → lumia.event
  voicemod/              VoicemodActions (voice, random voice, soundboard, switches) over its Control API
  heartrate/             HeartRate: the last heart rate whichever service told it (pulsoid_connection.py,
                         hyperate_connection.py, bluetooth_heart_rate_connection.py: a strap straight over
                         Bluetooth, BleakStrap + HeartRatePacket), the `heartrate` event, the heartrate.get box
  crowdcontrol_connection.py  listens to a streamer's public topic on Crowd Control's websocket →
                         crowdcontrol.effect (no sub folder: it has no boxes)
  discord/               DiscordActions: a message into a channel through its webhook
  tiltify/               TiltifyFeed (logs in as his application, asks for a campaign's new donations
                         again and again → tiltify.donation; not a tip)
  vnyan/                 VNyanActions: a named message to VNyan's node graph (its WebSocket Command node),
                         data (a JSON line → the Data of a node with an empty Command Text); each box has a
                         "Copy VNyan block" button (copies): VNyanCopyTexts makes the node blocks to paste into
                         VNyan, like his exports. VNyan → toolbox: SocketInbox (vnyan.message), tried with him
                         11-22 (temp/recordings/vnyan/). The API Message box went 11-22 (his "outdated")
  warudo/                WarudoActions: a named action to a Warudo blueprint (On WebSocket Action node, port
                         19190). Send only; the message's shape is not confirmed with the real program
  veadotube/             VeadotubeInstances (finds the running veadotube mini by the files it keeps),
                         VeadotubeClient (what is said on its line: the avatar's states, listens for
                         changes → veadotube.state; the line is VeadotubeConnection's, a LineConnection,
                         `nodes: {json}` frames), VeadotubeActions (set / show for a while / stack, by name)
  streamsocket/          StreamSocketClient (the Twitch extension "StreamSocket Events": its server's
                         websocket, secret check, the server's connection checks; a redemption →
                         streamsocket.event)
  youtube/               YouTubeAuth (Google login; reading only, writing in chat is his switch), YouTubeApi
                         (his channel, the live stream's chat, its messages, send), YouTubeChat (waits for a
                         stream, then asks the chat again and again; quota), youtube_events (a chat message →
                         youtube.chat / superchat / supersticker / member / member_milestone / gift_members;
                         money also → tip). The login uses the shared pieces in oauth/
  rumble/                RumbleFeed (asks Rumble's Live Stream API every few seconds; the address holds the
                         key), RumbleNews (what is new in an answer → rumble.chat / follow / sub / gift /
                         rant / online / offline; a rant also → tip)
  fansly/                FanslyNews (a chat socket message → fansly.chat / tip / sub; a tip also → tip; the
                         event sits as JSON text inside JSON text, each layer read on its own)
  streamelements/        AstroClient (their websocket: subscribe to the activities with the JWT, reconnect),
                         astro_events (an activity → streamelements.activity, a tip also → tip)
  streamlabs/            StreamlabsSocket (their socket: Engine.IO 3 on a plain websocket, pings, reconnect),
                         streamlabs_events (an event → streamlabs.activity with its platform; a donation,
                         Super Chat or Super Sticker also → tip)
  obs/                   what ObsConnection uses: websocket client wrapper, checker, scene item editor, fit actions,
                         source actions (show/hide, volume, Media Source: set file, set size, restart/play/pause/
                         stop), request actions (obs.request = SAMMI's raw request, flow only; ObsProtocol +
                         protocol/<category>.json: requests by category, data template, field hint). Newer action classes
                         share ObsRequests (request + pickers): ObsMediaPlayback (Play video once: own source,
                         removed after; polls the media state), ObsAudioActions, ObsOutputActions,
                         ObsFilterActions, ObsNewSourceActions, ObsSceneActions, ObsReadActions (reading
                         boxes without fields, each a Live value: scene / source list, studio mode, preview
                         scene, profile, scene collection). Play video once also comes
                         in parts: obs.new_media_source, obs.place_like, obs.wait_media_end.
                         ObsPlacement (a spot + box in a scene) and ObsPlacementActions (Place source, Get source
                         place, the place marker he drags in OBS)
                         ObsAnimationActions (SAMMI's Motion commands: Animate source position / size / crop /
                         rotation, Animate filter setting, Animate volume); obs/animation/: ObsAnimator (frames up
                         to 60 a second, a new animation of the same thing takes over), Smooth (the curves),
                         FineTimer (Windows' 1 ms timer only while one runs)
  mixitup/               MixItUpActions: Mix It Up's Developer API v2 as boxes (names in, IDs looked up)
  sammi/                 what SammiConnection uses: deck builder, toolbox deck, deck CLI (python -m ...connections.sammi)
                         SammiDeckList (SAMMI's own decks + buttons via getDeckList, for button / deck dropdowns)
  vtube_studio/          what VtsConnection uses: VTS API client, positions and their store, VtsItemActions (items and
                         pins), VtsExpressionActions, VtsHotkeyActions, VtsLookActions (tint,
                         physics, parameters, visual effects; physics / parameters are re-sent while they hold)
  oauth/                 what every browser login shares (Twitch, YouTube): OAuthCodeListener (one-shot on the
                         redirect port), OAuthToken, OAuthTokenStore (one file per service next to the settings)
  keyboard/              what KeyboardConnection uses: PynputKeyListener (the system-wide key listener),
                         KeyName (a key press as the name a trigger uses, "ctrl+k"),
                         KEY_GROUPS (the Choose key window's groups), WindowsMouseButtons (the mouse
                         buttons, polled, no mouse hook), KeyListeners (several listeners as one)
  twitch/                what TwitchConnection uses: TwitchAuth (login, refresh, validate), TwitchApi (Helix),
                         EventSubClient (websocket)
                         TwitchChannelActions (channel info, title, category, ads, users, followers; via
                         TwitchApi.helix); TwitchPictureLookup (profile picture addresses for the box "Twitch
                         profile picture": by id, batched, nothing kept: Remembered value keeps them, round 90)
                         The local redeem list (his 12-11, more than Twitch's 50): RedeemList (LocalRedeem items in
                         connections/twitch/redeems.json; a redeem's own id, what flows keep, and the id Twitch
                         has now), TwitchRedeems (LocalRedeems: put on = made on Twitch, take off = deleted there;
                         TwitchFull past 50). TwitchConnection turns a redeem event's reward_id into the own id
                         and the boxes' / refunds' ids back into Twitch's.
                         TwitchVariables (his 12-11): the widget values as variables in twitch_variables, made
                         at the first connect ([twitch] variables_made), heard() from the main account's
                         events, correct() with Twitch's values at each "update events" (follower check +
                         subscriptions + bits leaderboard of the month); this stream / month from the lists
core/cache/remembered_values  RememberedValues: values a flow keeps a while under a name (box "Remembered
                         value", cache.value; his round 90), by group with its own most count, each with the max
                         age it was kept with (none = a month, never forever), in cache/remembered_values.json.
                         The box's run dots: start (look up → found / no_value) and set (one of its `starts`,
                         Box.started_at()); its value field is read only at set. A box's own group goes with
                         the box (FlowLibrary.boxes_gone)
core/media/media_buffer  MediaBuffer: pictures and videos from the web kept on this PC (box "Keep media
                         locally", media_actions). The address is the place in cache/media/: a box in a flow
                         keeps in flows/box/<flow>/<box id>/ (its address /toolbox/media/flows/box/<flow>/<box id>/
                         <code>_<name>.png, latest.png = its newest), a box with a Folder in shared/<folder>/
                         (boxes.json says which box), Live / the API in shared/media/. An index per folder, the
                         folder's limits (size, biggest file, days); internet addresses only (names looked up).
                         A box left out at Save flow loses its folder (FlowLibrary.boxes_gone). The box knows
                         where it runs from core/flows/current_box (set by FlowRunner). api/media_router serves
                         them (only files of the index, sandboxed)
core/fonts/              FontLibrary: the fonts every text can use (his 11-18): files in config/fonts/ hosted for
                         every device, fonts of this PC by name in config/fonts.json (on this machine only).
                         InstalledFonts: this PC's fonts (Windows + Linux folders), which may be copied in (not
                         Windows' own: windows_font_names, research 21). FontReader (fontTools): family, weight,
                         license, embedding flag. api/font_router serves /toolbox/fonts/fonts.css + the files (CORS:
                         a widget's sandboxed page loads them too)
core/system/github_program  GithubProgram: a program fetched from a GitHub project's releases into the settings
                         folder and kept up to date (SHA-256 checked, once a day); used for TwitchDownloaderCLI
                         (connections/twitch/twitch_clip_downloader: the Download clip box)
cli/                     ToolboxCli: the running toolbox from a terminal (toolbox.bat / toolbox.sh: list, info,
                         run). Only calls the HTTP API, so it loads nothing of the toolbox but httpx
api/                     the HTTP API (POST /action/<name>), callers, tokens, allowlists; overlay_router: the
                         alerts overlay for OBS's Browser source (GET /overlay/alerts = gui/static/overlay/, its
                         websocket, the alert files) and widget_router (/overlay/widget/<name>: a shell holding the page (.../page) in a frame, its
                         websocket, his media files, the widget's own store). No tokens: the login gate guards
                         them like the pages
                         inbound_router: programs that send TO the toolbox, ws /connections/<id>/in/<type>?key=
                         (a connection's inbox(), a MessageInbox: SocketInbox for Warudo's plugin, 11-21, and
                         VNyan's WebSocket Message node, 11-22; addresses use 127.0.0.1). The key is checked
                         by the inbox; the login gate lets this PC through, other devices not yet
gui/
  pages/                 one file per page: Live, Flows, Edit flow, Variables, Overlay (the overlay's address,
                         Add it to OBS, a preview frame, tabs: Alerts, Widgets), Tools, Connections, Plugins,
                         Learn (LearnLibrary's pages; "Add to my flows" → DefaultFlows into Examples), Settings,
                         Login (other devices only)
  components/            reusable pieces: AppShell (the frame: main tabs in the header, the side list holds the open area's `sub_items`; before 2026-10-12 a fold-out list under a menu
                         area: the row opens the area's main view, its arrow folds the list; Connections,
                         Overlay, Tools, Settings: main view = cards, `?show=<part>` = that part alone), ConnectionPanel (one connection's settings),
                         FileDialog (the file window of a box's file field), BoxFilterPanel (Settings → Box
                         filters) + BoxFilterDialog (every box left, the filter's boxes right)
    flow_editor/         FlowEditor and what it uses: drafts (mutable copies), NodeEditor (one box's form), BoxDots (what a box takes and gives: fields, data
                         dots, kinds, the wires a field may take, its summary; no drawing),
                         ParamInput (value / variable / Live value / flow input / wire from a box),
                         FlowDraft.rename_input (an input renamed: ${box.input.x} / ${input.x} follow,
                         FlowEditor._input_renamed on blur), NodeEditor's Result part ("its group" first,
                         then the variable; _set_group),
                         ValueLinesInput (a Value box's lines), ActionPicker (Add menu with search),
                         FlowListView (SAMMI-like list), FlowBoxView + DrawflowGraph (boxes and wires),
                         AnimationInput / AnimationDialog / AnimationMap (a box's own model animation)
    twitch_tool/         TwitchTool (Tools page, first tab; sub tabs, one class each): RedeemsTab (the local
                         redeem list as a table: every column sorts, search, group pick and group on / off, On
                         Twitch switch, paused, flows, Connect, Move, edit, delete) + RedeemDialog,
                         MakeRoomDialog (Twitch full: take some off, wait), MoveRedeemDialog (a dashboard
                         reward: he deletes it there, it waits, the toolbox makes it again). Talks to
                         TwitchRedeems through LocalRedeems (core/interfaces). Twitch: only rewards this app
                         made may be changed, deleted or refunded
    alerts_tool/         AlertsTool (the Alerts tab of the Overlay page: a short block per event: on / off,
                         summary, Test, Settings) and AlertEditor (one alert's own page, &alert=<id>: the
                         overlay page in a frame with ?edit=1, fed by postMessage; dragging a piece or the
                         picture there posts its spot back; Advanced switch for the rest)
    widgets_tool/        WidgetsTool (the Widgets tab), WidgetEditor (one widget's own page, &widget=<name>: preview, test events, settings, code;
                         SplitPanes hides either side),
                         WidgetFieldsForm (settings drawn from FIELDS), WidgetFieldsList (FIELDS as a list:
                         core/widgets/FieldList; Code | List switch on the FIELDS tab)
    events_tool/         EventsTool (Overlay → Events: a block per event type that folds open, its values,
                         its other names; hidden ones with "Show everything", each with its eye)
    import_tool/         ImportTool (Overlay → Import: a card per Importer, core/interfaces; plugins add theirs
                         with ctx.add) and StreamElementsImporter (overlays, Elements, latest names; "Clean out
                         StreamElements" = core/widgets/StreamElementsCleaner). They hand widgets to an
                         ImportTarget (gui/services/WidgetImportTarget → the widget store)
    points_tool/         PointsTool (Tools page, Points tab: the switch, name and numbers, the viewers' list;
                         a viewer's pencil shows their last changes from PointHistory; a damaged file in red)
    fonts_panel.py       FontsPanel (Settings → Fonts: the list with marks, Add font: upload / from this PC)
    font_picker.py       FontPicker (every font field; FontPicker.source set once in the assembly)
    live_deck/           LiveDeckView (the Live page's deck: page tabs, button grid, edit mode, presses) and
                         DeckButtonDialog (one button: what it runs + its values, label, colour, icon, page).
                         Data: core/deck/ (Deck → DeckPage → DeckButton; DeckStore = config/live_deck.json, made
                         from the flows until first saved; `version` lets open tabs redraw after a save; undo
                         = the last 50 saves in memory; DeckStates = what flows last gave back, for buttons with
                         a state (FlowRunner.outputs_heard; on / off of the followed ones kept in config/live_states.json); DeckPager + boxes/ShowLivePage = a flow turns the
                         open Live pages)
  static/                served at /static: guides/ (pictures of step-by-step guides, e.g. youtube/ for
                         YouTubeSetupGuide), drawflow/ (vendored Drawflow 0.0.60, MIT), flow_boxes.js/.css
  services/              non-visual GUI helpers: RemoteLoginMiddleware (an ASGI gate for pages and NiceGUI's
                         socket: another device gets /login until signed in, and a socket only for a login page;
                         the API keeps its own tokens), OpenPages (every open page; AppShell attaches each one), confirm
                         dialog service and message service (both show on every open page), activity log, UI registry,
                         plugin context, page openers (window/browser), ToolboxTray (the launcher's tray icon:
                         open, restart, stop; OPEN 130) and tray_picture (its icon, the starter's too); MessageLog (every message, flow run and box
                         error; the last 10 kept in cache/messages.json) and NotifyCatcher (replaces ui.notify: each
                         message goes into the MessageLog and the InfoBar of its page, gui/components/info_bar: the
                         bar at the bottom, its Debug panel and DebugList, also at /debug, the pop-out window;
                         his round 81)
devtools/tested/         `python -m streamer_toolbox.devtools.tested`: makes docs/tested/ (a row for everything, the
                         README's table; ticks and notes stay). It calls `assemble()` of `assembly/toolbox_assembly` (the toolbox put
                         together, not started) with an empty config in a throwaway folder. `checked <row> ...`
                         sets "AI checked" to today. `window` (docs/tested/test-window.bat / .sh) is the test window; with `--toolbox <folder>` it starts the test toolbox itself, tied both ways (TiedToolbox, the toolbox's `--tied`):
                         TestWindow, a small NiceGUI page of its own on port 8849 that only reads and writes
                         docs/tested (one file at a time in the menu's order, Back / Next, search, ticks, notes),
                         so it stays open next to the toolbox and through its restarts
devtools/package/        `python -m streamer_toolbox.devtools.package`: Packager (the archive of the toolbox: what
                         git tracks minus the developers' files, plus start scripts; everything is in it and
                         Settings → What you see chooses) and DocBuilder (the docs as their own download: the manual, the files for AI)
devtools/licences/       `python -m streamer_toolbox.devtools.licences`: ThirdPartyTexts makes the texts in licenses/
                         that packages leave out (NiceGUI's web libraries, compiled Rust crates, the Linux Python's
                         parts); package/LicenceList writes THIRD-PARTY-LICENSES.txt and stops a build without them
devtools/box_gen/        class generator for developers: a service spec (JSON with example answers) → answer
                         dataclasses, actions class, fake, test (docs/PLAN_box_maker.md; never overwrites)
plugins/                 plugin loader, manifest (plugin.json), PluginSettings, WebOnlyPlugin (a folder with
                         boxes/ and no main.py; the plugin interfaces are in core/interfaces/). How to write
                         one: docs/PLUGINS.md. Get plugins (next release plan, part 4): PluginListing (one
                         listing file, TOML, format 1, a [[plugin]] block per version), ListingAddresses
                         (plugin_listings.txt: one address per line, # notes; the main one filled in),
                         PluginListings (reads them all; per plugin the newest version that fits this
                         toolbox, not broken, of a stage "Which versions" takes), ListedPlugin,
                         PluginInstaller (download, optional SHA-256, plugin.json id must match, an old one kept
                         in cache/plugins/kept); gui/components/PluginListingPanel = Plugins → Get plugins
```

`tests/` mirrors this folder by folder (`tests/core/actions/test_action_registry.py` tests
`core/actions/action_registry.py`; a test of one part of a class sits next to it, `test_flow_runner_switch.py`),
one class per file. Fakes are in `tests/fakes/`, builders in
`tests/helpers/`. SAMMI and Mix It Up are tested with `httpx.MockTransport`, OBS with
`FakeConnectableObsClient`; nothing talks to the real programs.

User files live in `config/` (gitignored except `toolbox.example.toml`): `toolbox.toml` (settings, one
`[table]` per connection, `[sound] folder`), `vts_token.txt`, `twitch_token.json`, `boxes/vts/position/positions.toml`,
`variables/`, `flows/`, `flow_templates/`.

## Starting and restarting (2026-10-01)
- `python -m streamer_toolbox` (also start.bat / start-headless.bat) is the **launcher** (ToolboxLauncher): it runs
  the toolbox itself as a child (`--child`, stdin = a pipe), opens the page once the child answers, and starts the
  child again when it ends with exit code 3 (`RESTART_EXIT_CODE`). The app window belongs to the launcher, so it
  stays open over a restart and the page reconnects.
- Settings → Restart: ToolboxRestart.request() → app.shutdown → the child exits with 3.
- The window's X → launcher.stop() closes the child's stdin → ParentWatch (raw `os.read` on fd 0; a thread in
  sys.stdin's buffered reader crashes Python at shutdown) → app.shutdown. The launcher killed = same, so no
  toolbox is left running without its window.
- Processes on Windows: launcher = `.venv` stub + python, child = stub + python with `--child` in its command line.

## Adding a service (e.g. YouTube)

1. `connections/youtube_connection.py` with `class YoutubeConnection(ConnectionBase)`:
   - `id`, `title`, `icon`; `fields()` (what its tab asks for; `secret=True` for passwords/tokens);
   - `start()` / `stop()` / `test(settings)`: `test` returns a `ConnectionStatus` (it may ask the streamer once,
     like VTS pairing or the Twitch login; `start` never does);
   - `add_actions(actions)`: the actions it offers (named `youtube.*`, each with a `group`);
   - events: take the `EventBus` and `publish("youtube.<what>", {...})`; flows with a matching trigger start.
2. Everything it needs besides that class goes in `connections/youtube/`.
3. Add it to the list in `assembly/built_in_connections.py`, reading its `[youtube]` table from the config.
4. Tests in `tests/connections/test_youtube_connection.py`, services faked (httpx.MockTransport, a local
   websocket server like `tests/fakes/fake_eventsub_server.py`).

The Connections page gets a tab for it automatically. Settings are saved into its table in `toolbox.toml`
when **Connect** succeeds. `enabled` defaults to false: a connection is off until Connect or its switch, and
from then on it connects at every start until switched off.

## How a connection behaves

- Toolbox start: `ConnectionManager.start_all()` starts every enabled connection. A failure shows on its tab;
  it never stops the toolbox.
- **Connect** on the tab: tests what was typed (empty fields keep the saved value). Only on success: switch on,
  save, reconnect. A failed test changes nothing.
- On/off switch: saves `enabled` and connects or disconnects right away.
- Actions of a connection that is off raise `NotConnectedError`; if it's on but failed at start, an action tries
  again (e.g. OBS started after the toolbox) and the status updates.
- Every 5 s the manager calls `keep_alive()` on each switched-on connection (never during a GUI restart of that
  connection). `ConnectionBase.retry_when_down = True` (OBS, SAMMI, Mix It Up, VTS) runs `start()` again while in
  ERROR; OBS and VTS also notice a dropped socket and go to ERROR first. So a program started after the toolbox
  gets connected by itself (VTS with the saved token only, never the Allow popup). SAMMI has no open socket to
  lose, so its `keep_alive` asks one read-only question while connected: refused or 401 = ERROR at once, a timeout
  only after 3 in a row (a busy SAMMI must not fire the Status change trigger). Warudo the same, but its look is a
  bare port check (`PortLook`: no websocket, nothing sent), so it can't start anything in its blueprints. Warudo
  listens on IPv4 only, so its `localhost` goes to 127.0.0.1 (`ipv4_local`), else Windows waits 2 s per message.

## How a flow gets started (2026-10-01)

Canvas sorting (2026-11-03, his round 83). Each box shows its id (n3, t1) in front of its title, as errors
and ${box.n3.url} name it. Several boxes at once: Ctrl / Shift + click, Shift + drag a frame (flow_boxes.js
tbFlowMulti; Python gets the picked box numbers as "tb_flow_picked"); dragging one moves all, Copy / Duplicate /
Delete act on all (FlowDraft.add_copies: the wires among them follow the copies; BoxClipboard keeps several;
a trigger's Start box can be among them).
Groups: Flow.groups (core/flows/flow_group.py FlowGroup: id g1, label, color, box, size, folded), saved as
[[groups]]; only a view, the runner never reads them. A box belongs to a group when its middle is inside the open
area (computed each time, nothing stored per box). flow_boxes.js draws them in the precanvas behind the boxes
(tbFlowGroupsDraw), keeps window.tbFlowGroups, FlowBoxView.sync reads it back with the graph. Folded: the
member boxes stay in the graph, moved onto the small box by a CSS transform (their saved spots don't change), so
their outside wires end at its edges; the wires among them are hidden.

Start boxes (2026-10-26, his round 63: "Triggers is a bad version of Flows"; custom triggers, the Triggers
page and Fire custom trigger are gone, docs/PLAN_triggers_canvas.md is history). A flow has a Start box per way
it starts: Manual (id "start": its button, SAMMI, Kit, the API, another flow) and one per trigger
(FlowTrigger.id t1, t2, ...; FlowTrigger.box its spot), plus the Input box (id "input": the inputs as orange
dots, no run wire). Flow.start_box / input_box are the spots of the other two. FlowTriggerRouter starts a flow at
the Start box of its first trigger that fits the event (FlowRunner.run(start=...), FlowRun.start). Data wires:
${box.t1.user} = what trigger t1's event gave, empty when another Start box started the run (each Start box on
its own, his answer 2); ${box.input.x} = an input; ${box.start.x} (files from before) = event and inputs
together. core/flows/start_boxes.py: free_trigger_id, first_wires (a new trigger's Start box gets the Manual
Start's run wires), with_trigger, new_flow (a new flow: Start → End box, his answer 1). Older files:
old_start_box.start_boxes_from_triggers gives triggers without an id theirs, with Start's wires, and moves
${box.start.x} to the Input box (an input) or the first trigger giving x. FlowDraft.from_flow does the same for
a flow made in code. Editor: DrawflowGraph draws Manual Start, the trigger Start boxes and Input from the draft
(data.special: start / trigger / input; deleting a trigger's box on the canvas takes the trigger away);
FlowBoxView's panel for them (FlowEditor._start_form: the trigger's match, the inputs), Add trigger;
FlowDraft.add_after right after a Start box also takes the Start boxes wired the same way. The list view shows
a block per Start box (FlowOutline.build(start)). Every Twitch event carries platform = "twitch".
GUI: Redeems tab → Connect (new flow / add to a flow: with_trigger).

Redeem triggers keep the reward's id (2026-10-02, his ask: SAMMI goes by name and breaks on a rename):
`reward = "Lizard", reward_id = "…"`. FlowTrigger matches by `reward_id` when it has one (ID_KEYS); a typed
name or pattern (`Lizard*`) has no id and matches by name. The name is kept current: FlowTriggerRouter calls
FlowLibrary.rename_reward on every redeem (title + id in the event) and on the `twitch.rewards` event that
TwitchConnection publishes once after connecting (the whole reward list). The trigger editor gets id → title
from TwitchConnection.reward_choices and shows the current name, or says the reward is gone. Pause reward /
Reward on / off keep the id too (older flows' names still work).

- Triggers: FlowTrigger.match = event fields (* wildcards, like SAMMI) plus two special keys: `words` (chat:
  one of the comma-separated words stands on its own in the message) and `who` (chat: the message's `role` is at
  least viewer / sub / vip / mod / broadcaster). The editor's chat trigger edits these via core/flows/chat_match.py
  (Command → `command`, Has word → `words`, Pattern → `message`).
- Twitch events: connections/twitch/eventsub_events.py lists the subscriptions (11; refused ones are skipped and
  shown as "Not available") and maps each notification to a toolbox event. Shared chat from the other channel
  comes with `shared` = true and `channel` / `channel_login` (where it was written; role from its source badges);
  a trigger only hears it when its match names `shared` (FlowTrigger), points and StreamElements-style session
  data skip it. Event: chat · Twitch hears it (`PLATFORM_MATCH`). Whether the chat is shared: the events
  channel.shared_chat.begin / update / end → `twitch.shared_chat_start` / `_change` / `_end` (active, channels =
  the other channels, host), and SharedChatLookup (Helix shared_chat/session + users) for the box Get shared chat and
  the tab's "Shared chat" line (asked once on connect, then kept by the events). VTS events: VtsConnection.EVENTS.
- FlowTriggerRouter starts every matching flow side by side. Before a start: QUIET kinds skip while running,
  FlowCooldowns (flow.cooldown, flow.user_cooldown by user_login) hold it back. Failed or held back + flow
  refund_on_fail + a redeem → the refund hook (TwitchConnection.finish_redeem, only toolbox-made rewards).
- FlowRunner.gate (FlowGate) applies flow.when_busy to every real run (trigger, button, API, flow as a box):
  alongside, queue (one asyncio.Lock per flow, in order) or skip (FlowSkipped). Test run ignores it.
- Stretchable wait (Wait box `if_started_again` = restart / add): before when_busy, `gate.stretch(flow)` pokes
  every run of that flow that hasn't got past such a wait (core/flows/retrigger.py); the new start doesn't
  run and gives `STRETCHED`. The run's Retrigger reaches the Wait box through the `current_retrigger`
  ContextVar (set in gate.enter). Test run: plain wait.

## Actions and the flow editor

Every own box is a `Box` class (core/interfaces/box.py; one file each in a `boxes/` folder next to its group),
added with `actions.add_box(box, owner)` as `<owner>.<name>` (owner = `obs`, `logic`, a plugin's id, ...). Its
class attributes are the RegisteredAction options below, `help` / `label` the texts, `run` the handler. Underneath, that is still
`actions.add(name, handler, description, label, group=..., options=..., capture=..., ports=..., flow_only=...)`
(JSON boxes, flows as boxes and plugins of api 1 to 3 use it directly):
- category = the part before the dot (`obs`, `vts`, `logic`, ...; titles in `CATEGORY_TITLES`), `group` = the sub
  category in the editor's Add menu (Category → Sub category → Action, like SAMMI, with search).
- `follows = {"name": "group"}` (2026-12-08, his Get variable "the name is connected to the group"): that
  field's options provider is called with the other field's value (`async def names(self, group: str = "")`);
  the other field is a chooser (the form is drawn again), and NodeEditor._drop_unfit takes out a value that is
  in another choice's list (a newly typed name stays). Every variable box: Group first, Name follows it.
- `gives_settings` (2026-12-08, FlowNode / NodeDraft, the box's "Give its settings" switch, not a box option):
  FlowRunner._call keeps `_settings_of(action, params)` (the handler's defaults + the fields as run) under
  `<id>@settings`; `${box.n3.@settings}` reads it (box_wire.SETTINGS); BoxDots adds the `settings` dot,
  DrawflowGraph puts it on its own row below the others (settings_push, flow_boxes.js).
- `options = {"param": async () -> list[str] | dict[str, str]}`: choices for that parameter (OBS scenes, VTS
  models/hotkeys); a dict is value → label (SAMMI buttons: ID → "text · deck [ID]").
- `capture`: the **Save current** button. `"other.action:param"` runs other.action and stores its result in the
  variable that `param` points at (vts.move_model_to → vts.get_model_position); `"other.action"` runs it with the
  box's matching parameters.
- `ports = ("then", "else")`: a box with several outputs; the handler returns True/False (or a port name), a
  list of port names (Repeat: fired one after the other) or an async generator of port names (For each: it sets
  its variable, then yields "each"; the runner finishes that round before asking for the next).
- `fills = {"request": provider}` (value → {other field: value}) fill other fields when a field is set, only
  where the other field is empty or still holds the last fill (RegisteredAction.filled; NodeEditor._set_param
  rebuilds the form); `live_hints = {"data": provider}` (box values → hint text). Used by the Raw request.
- Add trigger window (gui/components/flow_editor): trigger_kinds.py (TRIGGER_KINDS, TRIGGER_INFO = one line
  each, TRIGGER_CHOICES = a plugin trigger's dropdown) + TriggerCatalog (groups: Toolbox, Any platform, then
  the programs by name; search) + TriggerPicker (the same window shape as Add box). It gives a TriggerEntry.
- Add box window (gui/components/flow_editor): ActionCatalog (order: basics first, flows last; groups; search =
  every word anywhere) + ActionPicker (search on top, categories left / a row on a phone, boxes right). Show =
  one BoxFilter (round 21): the catalog is built with it, so categories, counts and search stay inside it; the
  one picked is kept in app.storage.general["box_filter"] (a filter that's gone = all boxes). The categories
  of connections that are switched off are left out (`switched_off` in `assembly/toolbox_assembly`), "Show them anyway" brings
  them back for that window.
- `files = {"file": MEDIA_TYPES}` (round 21): the field holds a file on this PC; ParamInput adds a folder button
  that opens FileDialog (lists through FileBrowser, so it also works from another device and gives the real
  path; `()` = any file, FOLDER = pick a folder; a typed name = a file that isn't there yet).
- `labels = {"lowest": "From"}`, `hints = {"seconds": "How long, e.g. 2 or 0.5"}`: a field's name and one help
  line in the box form; without a label the name shows as words ("if_started_again" → "If started again").
  Choices keep the order the options provider gives; lists longer than 12 (scenes, SAMMI buttons) go A-Z.
- Helpers on wires (core/data/value_helpers.py, his "data as a class" idea): a wire path part `@name` applies a
  helper to what's there: `${box.n3.@keys}`, `${box.n3.@kinds}` (key → kind), `@count`, `@kind`, `@first`,
  `@last`, `@text`; also in the middle (`${box.n3.items.@first.name}`). The field's "from box" list offers each
  dot's helpers right below it, only those that fit the dot's kind when it's known: one text, number or yes/no
  has none (round 21). A whole result's kind: "object" with declared outputs, else the handler's return type,
  else its last result (BoxDots.output_kind); Start fields are plain unless an input's default says more.
- `port_fields = "case"` (Switch): the box has any number of fields case_1, case_2, ... (count kept in `cases`,
  because empty fields aren't saved), each also an output before `ports`. Outputs are per box:
  `action.ports_for(node.params)` (core/actions/numbered_fields.py); everything that asks for a box's outputs
  passes its params. The form shows one field per case with × and "+ Add case"; taking one away renumbers the
  later cases and their wires (FlowDraft.remove_numbered), run through the `edit` hook of on_change so the box
  view reads back the canvas (old output names) first.
- `editors = {"animation": "vts_animation"}` (2026-10-01, his "custom variables in boxes" idea): a value the box
  keeps itself (any JSON-like object, stored in the flow file's params), edited in its own window instead of a
  ParamInput. EDITORS (value_editors.py) maps the kind to its field class (AnimationInput: map + one line + Edit opens
  AnimationDialog); the class's `text(value)` is the box line. The window can Save to file / Load from file:
  BoxValueFiles, `config/boxes/<program>/<box>/<name>.json` (a copy, not a link). New kinds: an input class with
  build() + text(), one entry in EDITORS. The class also gets the box's params (PlacementInput: its scene).
- `obs_placement` (round 23): PlacementInput + PlacementDialog. The window runs obs.put_place_marker (a
  see-through colour source in the scene, at the place the box has), he drags / sizes it in OBS, Use this place
  runs obs.take_place_marker (reads its transform → ObsPlacement, removes it). Applying = position + bounds
  (SCALE_INNER) of that size, so any source is fitted into the marker's box.
- Model animation (connections/vtube_studio: VtsAnimation, VtsAnimationStep, VtsAnimationPlayer; ModelMover in
  core/interfaces): steps = spot + seconds + wait; fixed spots or changes from where the model starts
  (as_relative / as_fixed calculate the steps over from a base). VTS moves take 0..2 s, so a longer step goes
  as eased frames (30/s, seconds 0). Rotation changes go the short way (VtsPosition.minus / towards).
  One animation at a time (VtsConnection._animation): a new one cancels the one playing; the waiting box sees
  it end, not an error (asyncio.wait, not await). Loop forever runs in the background and the box returns at
  once; Stop model animation (vts.stop_animation) cancels it, optionally back to where it began
  (player.start / go_back). Stopping the connection stops it too.
- `entries = ("stop",)` (2026-10-02, the Loop box): extra run dots on the box's left after its normal one. A
  wire records which (`FlowWire.entry`, `entry = "stop"` in the flow file; empty = the normal dot); Flow.targets
  gives the normal ones, Flow.entries the others. Such a box runs once at a time per flow (a second start:
  "already running"); a wire reaching an entry in any run of the flow goes to the running box as a BoxSignals
  message (core/flows/box_signals.py; the runner sets BoxSignals.current() right before calling the box, so
  handlers keep plain parameters). On the canvas: input_1, then the entries (red, labelled), then the data dots;
  node.data.entries in flow_boxes.js / DrawflowGraph shifts the data dot numbers.
  `toggles = ("switch",)` (2026-10-18, his round 55): entries that start the box when it isn't running. Decided
  in FlowRunner._follow (_starts_it) in one go with passing it on, so a Loop about to stop can't be restarted by
  the same wire; RegisteredAction.starts_at (lines + toggles) is what FlowOutline and _box_result count as
  starting dots.
  Drawn (10-19): a box with entries that aren't lines names its own run dot "start" in the title row
  (_html run_dot); each entry dot and label gets tb-entry-<name> (flow_boxes.js / .css): start green, stop red,
  switch blue.
- Loop (logic.loop, ports each / stopped, entries stop / switch): an async generator like For each; between
  rounds it waits `pause` (at least 0.05 s) or until stop or switch arrives; that ends it after the round that's
  running. It yields ("each", {"round": n}): a generator may yield (port, value), and the runner remembers the
  value as the box's result for that round (the orange dot `round`, outputs={"round": "number"}). Rounds of any
  generator don't add up toward MAX_RUNS; a run keeps its latest 1000 results. Test box: the first 20 ports.
- Make colour from numbers (logic.color): red, green, blue 0-255 → hex (#FF8000), kept inside 0-255. His rainbow
  horns (config/flows/rainbow_horns.toml) are built from plain boxes around it (his rule, 10-19: no box that is
  the whole solution; a "Colour steps" box was taken out again): variables rainbow_r / _g / _b and
  rainbow_phase 1-6; per round Get from list (which colour, where to: Value lists) → If below? → Choose value
  + / - → Math on variable → Clamp → Set variable → Make colour from numbers → Tint model, and If arrived → phase + 1
  → If > 6 → phase 1.
- The Colour group (his 12-10, Add box → Logic → Colour): Make colour from numbers, Read colour from text
  (logic.color_from_text), Write colour as text (logic.color_as_text, "Give it as" + red / green / blue / alpha dots),
  Invert colour (logic.invert_color, "Keep light and dark" = hue + 180°, same light and saturation). All read a
  colour through core/flows/boxes/color_text.py ColorText.read: #rgb(a), #rrggbb(aa), rgb() / rgba() / hsl() /
  hsla(), 3 or 4 plain numbers (alpha 0-1 a share, above 1 counted 0-255, 50% too), CSS names (css_colors.py).
  They give #RRGGBB, or #RRGGBBAA when see-through.
- `flow_only=True`: not on Live, in the SAMMI deck, GET /actions or POST /action/<name> (If, Wait, Run program and wait).
- End box (logic.end, 2026-10-02): FlowRunner.register runs a flow used as a box in its own task and goes on
  when the End box is reached (FlowRun.ended) or the flow is done; the rest runs on (a failure there is logged).
  Since 2026-10-18 (his rounds 54 and 55) a flow has **one** End box (FlowDraft.refuses: Add box, list view,
  paste and duplicate say no to a second) with one run dot and **named values** (`named_lines`): its params are
  the values it gives back (typed or a wire); FlowRunner puts them into FlowRun.outputs when it is reached, so
  they are dots of the flow's box like Flow output's (Flow.outputs = End values + Flow output names). The flow's
  box has one output. The names End boxes had (way out `name`; round 53 name_1, name_2, ... with a run dot each)
  are dropped when read, their wires go into the run dot (old_end_boxes.end_boxes_from_lines); `name` stays
  refused as a value's name for that reason.
- `named_lines=True` (End): the params beyond the handler's own are lines he names
  (RegisteredAction.lines_named); each is a field with a data dot (BoxDots._fields), read like a `typed` field,
  handed over as **values. NodeEditor._named_lines: name + value per line, rename keeps the order (_rename_key).
- `entry_fields = "value"` (Choose value): numbered fields like port_fields, but each is a run dot on
  the box's left (an entry). A run wire into one starts the box with only that field read, handed to the
  handler under the plain name; the others aren't read (they may come from a side that didn't run). The normal
  run dot isn't drawn (tb-lines-in); a wire saved into it counts as line 1. FlowOutline follows these wires too.
  Shown in pairs, each line's run dot above its value (his round 54): DrawflowGraph._order_in gives data.order_in,
  flow_boxes.js sets the dots' CSS order and redraws their wires; the rows are written in the same order.
- `live=True`: a reading action without parameters (loaded model, current scene); a box field can use it as a
  **Live value**, `${get.vts.get_model}` or `${get.vts.get_model_position.x}`, run when the box runs.
- `value_lines="values"`: the parameter holds named values typed into the box (`{name: value}`, the Value box);
  each line is a data output of its own, read like a `typed` field. (Split data, with `data_outputs`, is gone
  since 2026-10-16: FlowStore wires an old Split box's fields from what it took apart, old_split_boxes.)
- Every box can `save_as` its result in a variable; parameters can be `${var.name.field}`, `${input.x}`,
  `${event.x}`, `${box.n3.field}` (a value that is only a placeholder keeps its type, e.g. a position object).

Emotes in a flow: Get Twitch emotes in message and Get BetterTTV emotes in message only give addresses. Keep media locally (one per emote kind,
own folder) keeps the pictures; Ask BetterTTV for emote list sits behind Remembered value (settings version 9).

Flows page: a flow's right click menu is the same in the overview and the side list (`AppShell.side_menus`), filled when it opens. Paste above saves that folder's order in flow_folders.json; a folder without one is A-Z.

Flow semantics: each wire from a port starts its target; several wires from one port run at the same time. A
box with two wires in runs twice (Wait for every wire joins them; Go on at first wire goes on at the first and ignores the rest, per loop round). A failing box stops its branch; the flow reports
the first failure. Connection tabs only hold connection settings.

Data wires (orange, round 11): a field whose source is "Wire from a box" is `${box}` until wired, then
`${box.n3}` (n3's result) or `${box.n3.x}` (one field; a Value box has one output dot per line). In the box
view it's a square dot on the left of the box; results are square dots on the right, after the run dots
(Drawflow: `input_1` = run in, `input_2..` = wired fields; outputs = ports, then data outputs; the dot names are
kept in each Drawflow node's `data` so reading back survives form edits). When the field is read: if n3 has run
wires into it, its latest result in this run is used (error if it hasn't run yet; Test box falls back to its
last result); if it has none, n3 runs right then, every time a box needs it, like a Live value (its outputs
don't fire). Actions with ports (If, Ask yes or no, For each) and `-> None` actions have no result dot.
Declared outputs (`outputs={"width": "number", ...}` on actions.add): the keys a result always has (Video
info, Get model position, Set source size). Since round 12 they are **not** dots of their own (his wish: one
"result" dot); fields still pick `${box.n3.width}` from their list, and it's drawn from the result dot. (The
"by name" dot and Wire by name are gone since round 59: every field has its own dot.) A **Flow output** box (`logic.output`, name + value) makes a
flow used as a box give back {name: value} with a dot per output (Flow.outputs). Kinds: KindCheck (core/data)
gives a field's kind from its parameter type and warns when a wire brings the wrong one (text → number).
Flow.data_loop(): saving refuses orange wires that go round. Editor extras: **Test run** (FlowRunner.test_run: results + first failure,
shown on each box), long orange wires as short tagged ends (flow_boxes.js tbFlowStubs, a view switch).
A trigger's Start box has an orange dot per field its event gives (EVENT_FIELDS): `${box.t1.user}`; the Input box
one per input (`${box.input.seconds}`); a field that isn't there (another Start box started it) is empty.

Triggers (`[[triggers]]` in a flow file): `twitch.redeem` (reward), `twitch.chat` (message, `*` = any text;
events also carry command and args), `timer` (every = seconds). Timer runs are quiet: a run still going is
skipped, and only failures reach the activity list.
