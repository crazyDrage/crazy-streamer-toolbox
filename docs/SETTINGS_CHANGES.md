# Settings changes

What changed in the settings folder (`config/` next to `toolbox.toml`), version by version. His rule
(2026-11-05): "make sure you write down the settings changes and write a version updater".

## How the version updater works

- The settings folder has a number: `settings_version` in `toolbox.toml`'s `[toolbox]` table (none = 0).
- Each change of the folder's shape is one **step** (a `SettingsUpgrade`, `core/upgrades/`). At start the toolbox
  runs every step newer than the folder's number, in order, once, and writes the new number after each one. The
  log says what each step changed ("settings upgrade 2 (Twitch accounts): ...").
- **Backup first** (his rule, 2026-11-05: "before a setting update, always backup the settings"): before the first
  waiting step runs, the settings folder goes into `backups/upgrades/settings-v<old>-before-v<new>-<date>_<time>.zip`
  (like the starter's backup: without `cache/`, `backups/`, `app_window/`). Kept: the **5 newest** and the
  **first of every day** ("just in case we have 5+ version updates in one day"); the starter's own clean-up never
  touches this folder; first-of-day ones older than 30 days go ("30 days is fine"). **No backup, no upgrade**: the settings stay as they are, a "Settings not upgraded"
  button shows next to the toolbox's name, the next start tries again. A new, empty settings folder gets no
  backup (nothing to keep). To go back: unpack the zip over the settings folder (with the toolbox closed).
- Flow exports carry the number they were made at. Importing an older one runs the steps' flow part on it; an
  export from a **newer** toolbox is refused ("update this toolbox first").
- Settings from a newer toolbox are read as they are, nothing is changed, and a yellow "Newer settings" button
  shows next to the toolbox's name.
- A new step: a `SettingsUpgrade` class with the next `version`, added to the list in `toolbox_assembly.py`,
  `SETTINGS_VERSION` raised by one (`core/upgrades/settings_version.py`), a test that starts from the old
  shape, and an entry below. Running a step twice must change nothing.

Small additions that an older toolbox simply ignores (a new key with a default, a new default event type) don't
need a step; they are listed under "Without a step" in their version's entry.


## Version 15 (2026-12-27, in v0.8.0)

Step 15 (2026-12-27, his "for all platforms one common name"): `DonationUpgrade`
(`core/upgrades/donation_upgrade.py`).

- The Any platform event `cheer` (Twitch Bits only) is `donation`: Bits, YouTube Super Chat and Super Sticker,
  Rumble rant, Fansly tip, with `amount` and `currency` ("bits" for Twitch) instead of `bits`. Start boxes `cheer`
  become `donation`, `${box.<it>.bits}` its `amount`; Send cheer (`event.send.cheer`) becomes Send donation
  (bits → amount, currency added); the flow "Event: cheer" is "Event: donation".
- Overlay → Events: the default type `cheer` becomes `donation` (amount, currency; StreamElements widgets hear it
  as cheer-latest from Twitch, superchat-latest from YouTube, tip-latest otherwise). `sub` is heard as
  sponsor-latest too (a YouTube member). New default type `paid_redeem` (hidden until used).
- Alerts on `cheer` are on `donation` (input bits → amount, a currency input added; the starter's "Cheer" with
  its words becomes "Donation"). A widget's `events.json` with `cheer` has `donation`.
- New Any platform event `paid_redeem` (Twitch Power-ups and Bits combos, StreamSocket events; reward, cost,
  currency). StreamSocket events were `redeem` before: a flow on Redeem (any platform) no longer starts on them.
- An older toolbox on these settings: Start boxes `donation` / `paid_redeem` never start, Send donation is an
  unknown action.

Without a step:
- A plugin's plugin.json can have `requires` (his 12-27): other plugins it needs, with or without a lowest
  version. Nothing in the settings changes; an older toolbox ignores the key.
- On my screen (12-27): `config/screen_windows.json`, a list of widget windows (one window before, in
  `screen_window.json`, read until the list is saved). Widget pieces can have `toolbox.hidden`; alert items
  `locked`. An older toolbox ignores all of these.
- Flow inputs can have the kind `time` (20:00, with a clock; his 12-24), and there is a new box Wait until a time
  (`time.wait_until`). An older toolbox treats a `time` input as text and doesn't know the box ("unknown action").
- Get chatters (`twitch.get_chatters`) can have `recent_minutes` (his 12-23; 10 when missing, 0 = as before): who
  wrote in chat in that time is added to Twitch's list, which is minutes late. An older toolbox ignores it.
- New box Play YouTube video (`obs.play_youtube`, his 12-23) and the page it shows (/youtube/player).
  Nothing in the settings changes; an older toolbox doesn't know the box ("unknown action").
- New box List chat commands (`any.list_commands`, his 12-23). Nothing in the settings changes; an older
  toolbox doesn't know it: a flow with one stops there ("unknown action").
- Loop until stopped can have `steady` (his 12-22; off = as before): on, a round starts every Pause
  seconds however long the round takes. An older toolbox ignores it and waits Pause after each round.
- Get date and time: a builder window for Format (his 12-22). Nothing in the settings changes.
- Key trigger (his 12-22): the number pad has its own names (`num_0`…`num_9`, `num_add`, …); before, number pad 5
  came in as `5`. A trigger `5` / `ctrl+5` now only fires from the 5 above the letters. New: mouse buttons `mouse_left`,
  `mouse_right`, `mouse_middle`, `mouse_back`, `mouse_forward`. An older toolbox never fires a `num_` or `mouse_` trigger.
- Ask to pick from list (his 12-22): a tap only marks a name, the Pick button sends it. Nothing in the settings
  changes.
- Six new OBS boxes (his 12-22): Animate source position / size / crop / rotation, Animate filter setting, Animate
  volume (`obs.animate_*`). Nothing in the settings changes; an older toolbox doesn't know them: a flow with one
  stops there ("unknown action").
- `[points]` can have `per_message` (0 = none) and `message_seconds` (30): points for a chat message, at most once
  per viewer in that time (his 12-22). An older toolbox ignores both and gives no points for messages.
- New connection Stream Avatars (`[streamavatars]`: `enabled` off; his 12-22) with its key in
  config/secrets/streamavatars_key.txt. An older toolbox ignores both.
- Move model (`vts.move_model`) can have `wait_until_done` (his 12-21; off = as before). An older toolbox doesn't
  know the field and goes on as soon as the move starts.
- New box Find device (`network.find_device`, `save_ip` off) and Web request's `no_answer_ok` (his 12-21; off = as before). Nothing in
  the settings changes.
- New box Ask to pick from list (`popup.pick`, his 12-21). Nothing in the settings changes; an older toolbox
  doesn't know it: a flow with one stops there ("unknown action").

## Version 14 (2026-12-15, in v0.7.1)

Step: `AllSourcesUpgrade` (`core/upgrades/all_sources_upgrade.py`). His "`Source` is not possible to remove the
name after setting one. It is better to split the box into all and one given": Where is a source
(`obs.sources_in_scenes`) needs a source now; every source in every scene is the new box Everything in all scenes
(`obs.all_sources_in_scenes`). A Where is a source box saved with an empty source (or none) becomes Everything in
all scenes with the same id, so its wires stay and it gives the same list. A source wired in that is empty when
the flow runs now stops the box with a message, where it gave every source before. An older toolbox doesn't know
`obs.all_sources_in_scenes`: such a box stops its flow ("unknown action").

Without a step:
- Box titles renamed (his 12-15, rule 15): OBS Scene sources → What is in a scene, Sources in scenes → Where is a
  source, Add source to scene → Add source to a scene, Add source to scenes → Spread source over scenes. Flows
  keep the code names, so nothing in the settings changes.
- Play video once, Add source to a scene, Spread source over scenes and Copy source can have `under` (his 12-15:
  "an option to add the new source under or over the existing one. Default is over"): on = right under the
  template / original. An older toolbox doesn't know the field and puts it over.
- 80 more box titles renamed (his 12-16 on temp/research/27_box_name_check.md: "you can rename if you are
  done"), e.g. Files in folder → Get files in folder, Wait for all → Wait for every wire, Scene list → Get scenes;
  the Event sends lose their underscores (Send chat deleted), the category Youtube is YouTube, the triggers
  Cheer (bits) and Timer (seconds) are Cheer and Timer. Titles only: flows keep the code names.
- The Debug filter (his 12-16) keeps what it hides in the GUI's general storage under `debug_filter`
  (`{"kinds": [...], "sources": [...], "similar": [...]}`); an older toolbox ignores it. The last lines kept in
  `cache/messages.json` get `source` and `action` (a run's); an older toolbox reads them without.
- Three new Text boxes (his 12-17): Starts with (`text.starts_with`), Ends with (`text.ends_with`) and Cut
  from start and end (`text.cut_ends`, text[start:len-end]). Nothing in the settings changes; an older toolbox
  doesn't know them: a flow with one stops there ("unknown action").


## In v0.7.0 (2026-12-13): still version 13, no step

Without a step:
- The `twitch` table can have `variables_made = "yes"` (his 12-11): the first connect made the variables of the group `twitch_variables` (Latest follower, Sub points, ..., the lists `twitch_follows` / `twitch_subs` / `twitch_cheers` / `twitch_raids`, `twitch_stream_started`, `twitch_month`), each with its name in texts. Variables already there keep their value. An older toolbox ignores the key and leaves the variables as they are (it doesn't update them).
- `follower_check` in the `twitch` table is shown as "Update events every (seconds)" now: the same check also asks subs, sub points and this month's bits and corrects the twitch_variables. Same key, same value.
- New file `variable_names.json` next to `variables/` (his 12-11): {variable: its name in texts}, e.g. `twitch_sub_points` → `Sub points`, so a text says `[Sub points]` or `{Sub points}`. Made when a name is first set (Variables → Change). An older toolbox ignores it: such texts show `[Sub points]` as written.
- Build text fills `[name]` as well as `{name}` (his 12-11), and a variable's name in texts when no line of its own has that name. An older toolbox leaves `[name]` and those names as written.
- New file `connections/twitch/redeems.json` (his 12-11, the local redeem list): every redeem with its own id, its group and its settings, also those not on Twitch now. Made when the toolbox first reads Twitch's rewards; a reward already on Twitch keeps its Twitch id as its own id, so flows saved before need no change. A file that can't be read is put aside as `redeems.broken-<time>.json`, never written over. An older toolbox ignores it: it sees only what is on Twitch, and a redeem made again on Twitch (a new Twitch id) no longer starts flows saved with its first id.
- A Live button's `icon` in `live_deck.json` can be empty (his 12-10: no icon, only the text). An older toolbox shows the play icon on it.
- New table `window` with `on_close` (his 12-13, Settings → Window and the window's Remember my choice): `ask` (the default), `background` (the toolbox keeps running, the tray opens the window again) or `stop`. New folder `app_window_webview/`: the toolbox's own window's browser data (pywebview). An older toolbox ignores both: closing its window stops it.
- The `sound` table can have `output` (his 12-12, Settings → Sound): the name of the output the toolbox's sounds play on; empty = the system's default. An older toolbox ignores it and plays on the system's default.
- A flow's input can have `kind` (his 12-12 soundboard): `sound`, `image`, `video`, `number`, `yes_no`, `color`, ... gives its field on a Live button and on the flow's box that kind's picker. An older toolbox ignores it: a text field, as before.
- New file `secrets/fansly_session.txt` (his 12-10 / 11): the Fansly Management Session's token, made by Claim on the Fansly tab. An older toolbox ignores it. The `fansly` table can have `way` (his 12-11: `chatroom` = the typed chatroom, read only, the default; `session` = the Management Session, whose own chatroom is kept in `session_chatroom`, never mixed with the typed one). An older toolbox ignores both and reads the typed chatroom.
- The `twitch` table can have `client_id` again (his 12-11, Use your own app key: a Twitch app of his own, a Public client, no secret; empty = the toolbox's own app). An older toolbox ignores it and logs in with its own app, so logins made with his key ask to log in again there.
- The `twitch` and `youtube` tables in `toolbox.toml` can have `chat_account` (his 12-10, Send chat messages as: the account chat messages go out as when no account is picked; empty = the main account). An older toolbox ignores it and sends as the main account.


## Version 13 (2026-12-09, in v0.6.2)

Step: `ButtonIdsUpgrade` (`core/upgrades/button_ids_upgrade.py`). His "I need a variable on `Start · Manual` -
where it came from? (test, button, API, ...) - ID": every button in `live_deck.json` gets `"id"` (`button_1`,
`button_2`, ...; like SAMMI's button ID). A press gives it to its flow's Manual Start box (`id`), and Set /
Get button value find the button by it. A deck never saved gets its IDs when it is first saved. An older toolbox
ignores `id` and drops it the next time it saves the deck.

Without a step:
- Channel info (`twitch.get_channel`) can have `user` (his 12-10: whose channel; empty = yours). An older toolbox doesn't know the field.
- New file `variable_groups.json` next to `variables/` (his 12-07, Set variable's Group): {variable: group}. Made when a group is first set. An older toolbox ignores it (the variables themselves are unchanged).
- A flow box can have `save_group` next to `save_as` (his 12-07: "save it in a variable" with its group). An older toolbox ignores it: the variable is saved, without a group.
- An export's variable can carry `group`; an older toolbox imports the variable without it.
- A flow box can have `gives_settings = true` (his 12-08, the box's "Give its settings" switch: a `settings` dot, `${box.n3.@settings}`). An older toolbox ignores the switch; a field wired to that dot then fails with "unknown helper @settings".
- The Group of Set variable, Math on variable, Set field, Add to / Remove from list and `save_group` can be `No group` (his 12-08: takes the variable out of its group). An older toolbox puts the variable into a group named "No group".
- Get variable's Group can be `No group` (his 12-08: only a variable without a group). An older toolbox reads it as a group of that name: the variable isn't in it, so it gives the Default or stops.
- Play video once (`obs.play_video_once`): Monitoring and Volume are empty by default now (his 12-09: empty sound settings are the Place like source's). A saved box without them and without Place like source plays as before (monitor and output, volume 1); with Place like source it now gets that source's monitoring, tracks, volume, balance and sync offset, and goes right above it. An older toolbox reads an empty Monitoring as an error ("monitoring is one of ...") and an empty Volume as an error too.
- Play video once can have `name` (his 12-09: the new source's name; empty = the Place like source's name + `_<hash>`, else `temp_video_<hash>`, where it was `toolbox <file> <hash>`). An older toolbox doesn't know the field.
- Add source to scenes can have `place_like` (his 12-09: the template by name, in every scene). An older toolbox doesn't know the field. Its placing now fits the source into the template's box (bounds, or the size it is shown at) instead of copying the template's scale.


## Version 12 (2026-12-01, in v0.6.1)

Step: `KeepEmotesUpgrade` (`core/upgrades/keep_emotes_upgrade.py`). His "`Media · Keep media locally` should not
have the input `Emoji dictionary`", and no box only for Twitch: "The box will be run before the loop, and this will
create the object. the `Objects · Set in object` box will set the value". Keep media locally takes one web address;
an emoji dictionary's pictures are kept by a loop (`core/media/emote_loop.py`):

Create object → For each (Object keys of the dictionary) → Keep media locally (Get from object, the emote's name)
→ Set in object (run on a wire: the Create object gets the new object) → next round; For each's done goes on.

- A Keep media locally box with an emoji dictionary and no web address becomes that loop. Its id goes to the
  Create object (wires into it stay); `${box.<id>.emoji_dict}` reads `${box.<id>}`; its done wires leave from the
  For each's done.
- One with a web address too keeps it; the loop comes after it on its done wire.
- A `media.keep_emotes_locally` box (a box this step made at first, only on his settings, 12-01) becomes the loop.
- Twitch pfp and chat emotes (the toolbox's own) has the loop for the Twitch and the BetterTTV emotes.

New with it (no step needed): Objects → Create object (`object.create`, `keeps`), and Set in object has a run wire
(`writes_back = "object"`); without a wire into it, it works as before.

## Version 11 (2026-12-01, in v0.6.1)

Step: `SharedChatUpgrade` (`core/upgrades/shared_chat_upgrade.py`). His "build that. And update the default flow
and events" (Twitch's shared chat, with the channel a message came from).

- The chat event type that came with the toolbox gets the values `channel` (the channel the message was written
  in), `shared` (Yes/No, false when missing) and `channel_icon` (that channel's picture when shared, else empty),
  at the end. One he made himself, or one that has them, stays.
- `Event: chat · Twitch`, changed by hand or not, gets only the new parts: its Twitch chat Start box hears the
  shared chat too (`shared = "*"` in its match, unless the match names `shared` already), and its Send chat boxes
  get `channel` and `shared` from that Start box where they have none. Imported exports get the same (`flow()`).
  Where it has one Send chat box without `channel_icon` and uses the helper flow "Twitch pfp and chat emotes":
  before Send chat, If shared → that helper for `channel_id` → Choose value (the picture, or none) → Send chat's
  `channel_icon` (new box ids after his highest; his wires into Send chat go to the If).
- Every other flow stays as it is. Its chat triggers keep hearing the own chat only: a trigger without `shared`
  in its match never matches a message from another channel.

Without a step:
- `twitch.chat` and `chat` events carry `channel`, `channel_login`, `channel_id` and `shared`. Messages from the other channel
  in a shared chat used to be dropped; now they come with `shared = true` and the role from that channel's badges.
  An older toolbox ignores a trigger's `shared` key (it never gets shared messages).
- Triggers `twitch.shared_chat_start` / `_change` / `_end`, the box `twitch.shared_chat` and the default flow
  "Twitch - default - shared chat status" (variables `twitch_shared_chat_<channel>`; only through the Twitch tab's "Add default
  flows", switched off like the others). An older toolbox doesn't know the triggers and the box.
- The same window offers the widget `twitch_chat` (his "testing" with the shared chat's channel icon), copied into
  config/widgets when ticked.


## Version 10 (2026-11-30, in v0.6.0)

Step: `RoleIconUpgrade` (`core/upgrades/role_icon_upgrade.py`). His "I did edit `Event: chat · Twitch` and the
event after. Update the default twitch events for it."

- The chat event type that came with the toolbox gets the value `role_icon` (a picture's address for the
  chatter's role), at the end. One he made himself, or one that has it already, stays.
- `Event: chat · Twitch` as the toolbox made it (versions 6 to 9) and nobody changed is made new (its name and on/off
  stay): Switch on the role (broadcaster, mod, vip, sub, viewer, else none), a `Static file` box per role (None to
  start with: pick a file of the static folder), Choose → Send chat's `role_icon`. A Twitch flow changed by hand
  stays as it is, and the main `Event: chat` is never touched by this step.

Without a step:
- New folder `static/` (Settings → Static files), served at `/toolbox/static/<file>`; made at start. The repo and
  every download have it (`config/static/.gitkeep`).
- New folder `practices/`: a flow's practice plan (`practice_of_<flow>.practice.toml`), made when a practice is
  first opened or recorded. An older toolbox ignores it.
- Switch's `ignore_case` (on when missing: as before), an event list cell's `hide_empty` (off when missing), the
  boxes Static file and Local file to web address: an older toolbox doesn't know the boxes (they fail as unknown
  boxes) and ignores the fields.


## Version 9 (2026-11-23, in v0.6.0)

Step: `EmoteBoxesUpgrade` (`core/upgrades/emote_boxes_upgrade.py`). His "the keep media localy should be a seperate
box" (11-14) and "We shoudl seperate the chache for twitch and BetterTTV emotes" (11-23).

- `Twitch emotes` and `BetterTTV emotes` lose Keep on this PC and Folder. A `Keep media locally` box after each keeps
  the pictures in the same folder (`twitch_emotes`, `bttv_emotes`; 100 MB, 5 MB a file, 30 days), so nothing is
  downloaded again. What read their dictionary reads the Keep box's.
- `BetterTTV emotes` no longer asks BetterTTV. `Remembered value` (6 hours) and the new box `BetterTTV emote list`
  come in front of it. One that no run wire reaches, or that is off or frozen, gets a note instead.
- `cache/bttv_emotes.json` is no longer read; it stays on disk. Imported older flows get the same change.


## Version 8 (2026-11-22, in v0.6.0)

Step: `BuildObjectUpgrade` (`core/upgrades/build_object_upgrade.py`). His "Build object box needs an update. it
should look more like the Input box, and adding variables. remove the start input, because we have a combine
object box".

| Before (version 7) | After (version 8) |
|---|---|
| Build object (`object.build`) with `name_1` / `value_1` ... `name_5` / `value_5` | one line per name, `{name = value}` (+ Add value); empty names left out, a later pair with the same name wins (as before) |
| Build object's `start` (an object to add the pairs to) | gone: a Join objects box (`first` = that object, `second` = Build object) after it, and what read Build object's result reads Join objects' |

Without a step:
- New file `secrets/warudo_in_key.txt` (in the vault like every secret): the key in the address Warudo's
  plugin connects to (Connections → Warudo → Warudo → toolbox). Made at the first Copy address. Missing: no
  line is let in until it is made. An older toolbox ignores it (it has no such address).
- New file `secrets/vnyan_in_key.txt`: the same for VNyan's WebSocket Message node (Connections → VNyan →
  VNyan → toolbox). An older toolbox ignores it.
- VNyan's default address is now `ws://127.0.0.1:8000/vnyan` (was localhost; VNyan's own client turns localhost
  into ::1, 11-22). Only a default: an address someone saved stays.
- `[vnyan]` `api` is no longer read (the box Send API message to VNyan went, his 11-22 "outdated now"; Send data
  to VNyan does it over the websocket). A saved one stays in the file and is ignored. A flow that still has the
  box `vnyan.api_message` shows it as a box that no longer exists.
- New file `inbox_types.json`: `{"warudo": ["camera", "default"]}`, the types that connected in once (a
  trigger's type list, the tab's list; Remove takes one out). Missing or broken: none yet, they come back
  as they connect. An older toolbox ignores it.
- New file `alert_backup.log` next to `alert_backup.json` ("Keep alerts through a restart" on): one line per
  change of the alert line since the picture in `alert_backup.json` (`{"add": alert}`, `{"next": 1}`,
  `{"clear": 1}`, each with its `number`; next / clear carry `sent` and `files`). `alert_backup.json` gets
  `number` (the last change it holds). Missing log or number: the picture alone, as before. An older toolbox
  reads only the picture, so after going back it misses the changes in the log (the last few alerts).
- `live_deck.json`: a button may have `confirm` (asks before it runs), `state` (the output of its flow it follows)
  and `on_label` / `on_color` / `on_icon` / `on_text_color` (its look while that output means on). Missing: false /
  empty. An older toolbox ignores them (the button just runs and looks the same).
- New file `live_states.json`: on / off of the flow outputs Live buttons follow (`{flow: {output: true}}`),
  so a button's state stays after a restart (his 11-18). Missing or broken: everything off.
- New folder `fonts/`: font files the toolbox hosts for every device (uploaded in Settings → Fonts, copied
  from this PC, or put there by hand). New file `fonts.json`: `{"this_machine": [names]}`, fonts of this PC
  used by name. Missing on Windows: the twelve fonts the font fields offered before. Older toolboxes ignore both;
  a text whose font is hosted shows another font there.
- Per browser (not in the settings folder): `live_start_page` (the page Live opens with on that device),
  `live_editing`, `live_clipboard`.

## Version 7 (2026-11-16)

Step: `ChatEmotesUpgrade` (`core/upgrades/chat_emotes_upgrade.py`). His "we don't need emotes and emoji_dict.
remove the old one".

| Before (version 6) | After (version 7) |
|---|---|
| the chat event type that came with the toolbox has `emotes` (Twitch's list of the message's emotes) | gone; `emoji_dict` has the emotes |
| a Send chat box with the field `emotes` | without it; a field that gave an emoji dictionary (`${box.….emoji_dict}`) moves to `emoji_dict` when that has none |

Without a step:
- Imported StreamElements chat widgets get their emotes (data.emotes, tags, renderedText) from `emoji_dict`: each
  whole word of the message in it; the id is Twitch's when the address is Twitch's, else the word.
- The flow "Twitch pfp and chat emotes" reads its inputs as wires from the Input box (`${box.input.…}`); one made
  before reads `${input.…}` (both work). "Add default flows" → "Update them" makes it new.
- An event list's event can be changed in place, and a new one's look copied from another (no new settings).
- The boxes Twitch emotes and BetterTTV emotes have a field `folder` (shared folder of the kept pictures; missing:
  `twitch_emotes` / `bttv_emotes`, empty: the box's own). Flows made before keep working; their pictures are
  downloaded once more into the shared folder.

## Version 6 (2026-11-16)

Step: `EmojiDictUpgrade` (`core/upgrades/emoji_dict_upgrade.py`). His emoji dictionary.

| Before (version 5) | After (version 6) |
|---|---|
| the chat event type that came with the toolbox | the values `picture` (v0.4.1 and before never got it) and `emoji_dict` at its end, those it hasn't (a type he made himself stays as it is) |
| v0.4.1's `Event: chat`, unchanged (the chat Start box straight into Send chat) | made new: `Event: chat` for every platform but Twitch, `Event: chat · Twitch` with the picture and the emotes |
| `Event: chat · Twitch` as step 5 made it from dev.5 to dev.7's chat flow (its Send without `emoji_dict`) | made new with `emoji_dict` |

Without a step:
- `Event: chat · Twitch` (made new by "Add default flows" → "Update them"): Start → the box "Twitch pfp and chat
  emotes" (a flow of its own, as a box: If user id → Remembered value / picture / keep → Choose value → Twitch
  emotes → End) → Send with `picture` and `emoji_dict`. Flows made before keep their shape.
- The box Twitch emotes (`twitch.emotes`, field `keep`): its kept pictures are in `cache/media/` like Keep media
  locally's. An older toolbox doesn't know the box.
- A list's text cell: `emoji_dict` (a value's name) and `emoji_size`; a list entry's `layers` (back, front). An
  older toolbox draws the text without pictures and the entry without layers.

## Version 5 (2026-11-15)

Step: `ProfilePictureUpgrade` (`core/upgrades/profile_picture_upgrade.py`). His round 90.

| Before (version 4) | After (version 5) |
|---|---|
| a flow's box `twitch.profile_picture` with `user` and `platform` | `user_id`; `platform` is gone (only Twitch; the platform check is an If on the flow). A flow whose box had a platform gets a log line: put an If before it |
| the chat flow dev.5 to dev.7 made (Start → picture → keep → Send), unchanged | split (his round 90): `Event: chat` (any platform) → Set variable `event_chat_platforms_with_own_flow` (Create if none) → List has platform → else → Send; and `Event: chat · Twitch` (Twitch chat) → Remembered value → found → Send, no value → picture → keep → Remembered value's `set` dot. `twitch` goes into the list. The main flow's name and on / off stay |
| `cache/twitch_pictures.json` (the picture box's own day cache) | deleted: the box asks Twitch each time, Remembered value keeps the address |

Without a step:
- `cache/remembered_values.json`: the values of the box Remembered value, by group ({group: {name: {value, at,
  used, keep}}}). An older toolbox doesn't read it. Deleting it only means asking again.
- Set variable's field `only_if_new` (Create if none; off when missing). An older toolbox refuses a Set
  variable that has it.
- Variables `event_<type>_platforms_with_own_flow` (a list of platform names): a toolbox-made main event flow
  leaves those platforms to their own flow. Made by the flow itself (Create if none) and by the toolbox
  when it makes a platform flow. Main flows made before keep their shape (they send every platform; only
  chat has a platform flow so far, and its old flow is made new above).
- The If box's field `ignore_case` (on when missing, as before). An older toolbox refuses an If that has it
  switched off.
- A box can have run dots that start it (`starts`); a flow wire into one carries its `entry` (`"set"`). An older
  toolbox doesn't know the box Remembered value at all.


## Version 4 (2026-11-06)

Step: `RumbleAccountsUpgrade` (`core/upgrades/rumble_accounts_upgrade.py`).

| Before (version 3) | After (version 4) |
|---|---|
| `secrets/rumble_address.txt`: the one Rumble address | `secrets/rumble/<name>.txt`: one file per account. The old file is moved to `rumble.txt`; Connect renames it after the channel / user name in Rumble's answer |
| no main account | `[rumble] main_account = "rumble"` |

Without a step: `[rumble] multiple_accounts`, `bot_accounts` (unused: read only), `listen`; Rumble events carry
`account` and `main_account`.
- `alerts.json`: a piece of kind `"picture"` with a `"file"` (his round 85: pictures and videos as pieces). An older
  toolbox leaves such a piece out (it only reads the kinds it knows); the alert's other pieces stay.
- `media/<export title>/`: the files an imported `.toolbox` export brought (pictures, sounds of its alerts and
  flows); the alerts and flows name them by their full path, like files picked by hand. Nothing reads the folder
  itself, so an older toolbox doesn't mind it. A `.toolbox` file carries the settings version it was made at
  (flows from an older one are upgraded on import; one from a newer toolbox is refused).
- `config/widgets/<name>/widget.js` of a widget saved in the widget editor (an Element's settings): the editor's
  own keys `toolbox` (on the settings: `top_first`; on a layer: `off`, `front`; on a piece: `react`, `goal`,
  `ticker`), the piece kinds `shape` and `goal`, the alert editor's animation names. An older toolbox draws such
  a widget without them (no shapes, goal bars or running tickers; fades instead of slides). Imported Elements
  are unchanged until they are saved in the editor.
- The same widget.js: the piece kind `eventList` with `toolbox.list` (his round 89: an event or chat history;
  `count`, `gap`, `newest`, `stays`, `keep`, `enter`, `enter_seconds`, `entries` with a `table` of
  cells each). An older toolbox doesn't draw it (the widget's other pieces stay). On the widget page it keeps
  the last entries in the widget's `data/store.json` under `toolbox-event-list:<piece name>`: data the widget
  gathered ("Remove all of it" on the widget page takes it away). A profile picture is no list setting: a flow
  gives it as an event value (his 11-13).
- `cache/twitch_pictures.json`: the profile picture addresses the box "Twitch profile picture" got from Twitch
  (at most 5000 people, a day each). Only that box reads it; deleting it only means asking Twitch again.
- The default event type `chat` has a value `picture` (his 11-14), and its own flow (made the first time something
  uses `chat`) goes Chat → Twitch profile picture (`user_id`, `platform`) → Send chat with `picture` from that box.
  Only for a chat type that comes in new: one already in `event_types.json` keeps its values, and a flow made
  before stays as it is ("only the default that will get added"). An older toolbox sends `picture` as one more
  value and has no `twitch.profile_picture` box.

- `cache/media/`: pictures and videos the box "Keep media locally" downloaded (his ideas of 11-14 and 11-15).
  The place is the address: `flows/box/<flow>/<box id>/` for a box in a flow (served at
  `/toolbox/media/flows/box/<flow>/<box id>/<file>`, `latest.png` = its newest), `shared/<folder>/` for a box
  with a Folder and for Live / the API (`shared/media/`), `boxes.json` = which box keeps in which shared folder.
  Files are `<code>_<name>.<ending>` (code from the address, name from the box's File name). Each folder has an
  `index.json` (each file's address, when it was fetched and last used, its size; the folder's limits; each
  box's newest). A box left out at Save flow, or a deleted flow, loses its own folder. Only the toolbox reads
  it; deleting it only means downloading again. The chat type's own flow (made new) keeps the profile picture:
  Chat → Twitch profile picture → Keep media locally (File name = `user_login`) → Send chat, `picture` =
  `/toolbox/media/flows/box/event_chat/n3/<file>`. The dev builds' `cache/media/<folder>/` and `/media/kept/`
  are gone without a step (never in a release); a left-over `cache/media/media/` can be deleted.

An older toolbox on version 4 settings: finds no Rumble address (it looks for `rumble_address.txt`).


## Version 3 (2026-11-06)

Step: `YouTubeAccountsUpgrade` (`core/upgrades/youtube_accounts_upgrade.py`). His ask: "the multi account option
should be possible for every streaming platform".

| Before (version 2) | After (version 3) |
|---|---|
| `secrets/youtube_token.json`: the one YouTube login | `secrets/youtube/<name>.json`: one file per account, named after the channel's handle (else its title) as letters, digits and `_`. The old file is moved there and removed |
| no main account | `[youtube] main_account = "<name>"`: the moved login |

Without a step:
- `[youtube] multiple_accounts`, `bot_accounts`, `listen`: the YouTube tab's account list (like Twitch's).
- YouTube events carry `account` (a dot) and `main_account`, like Twitch's.

An older toolbox on version 3 settings: finds no YouTube login (it looks for `youtube_token.json`).


## Version 2 (2026-11-05, after v0.3.1)

Step: `AccountsUpgrade` (`core/upgrades/accounts_upgrade.py`). Plan: `docs/PLAN_multi_accounts.md`.

| Before (version 1) | After (version 2) |
|---|---|
| `secrets/twitch_token.json`: the one Twitch login | `secrets/twitch/<login>.json`: one file per account, named after its Twitch login. The old file is moved there (encrypted as before when a toolbox login is set) and removed |
| no main account | `[twitch] main_account = "<login>"` in `toolbox.toml`: the moved login |
| event type `chat_deleted` hears `delete-message` | it also hears `delete-messages` (all of a chatter's messages); added only to the type that came with the toolbox |
| `[twitch] client_id`, `client_secret`, `redirect_url` (a Twitch app of his own) | gone: only the toolbox's own Twitch app logs in (his "we don't need a custom one anymore"). A login made with an own app asks for one Connect; the step's log line says so |

Flows don't change. Nothing to do for the streamer (no new Connect), unless his Twitch login came from an app
of his own.

Without a step:
- New default event types, added hidden the usual way (`defaults_added` in `event_types.json`):
  `community_gift`, `superchat`, `member`, `charity`, `merch`.
- `secrets/` sub folders are encrypted too when a toolbox login is set or changed.
- `[twitch] multiple_accounts` (false), `bot_accounts` ([]), `listen` ([]): the Twitch tab's account settings.
- A trigger's `accounts = "a, b"` (Twitch triggers, when several accounts listen) and a box's `account = "name"`
  (Twitch boxes): flows that use them do nothing different in an older toolbox (it ignores the key / the
  field), so they don't need a step.
- `[twitch] follower_check` and `[youtube] follower_check` ("60" seconds, "0" = off): the follower check (his
  failsafe of 2026-11-05). What it has seen is kept in `config/followers/<platform>_<account>.json`
  (`{"filled": true, "ids": [...]}`, the newest 5000); a missing file only means the next check fills it again.
- "Any platform" triggers start only for the main account's events unless they say `accounts = "all accounts"`
  (his answer to OPEN 123). Before, there was no second account whose events came in, so nothing changes for
  flows saved before.

An older toolbox (v0.3.1) on version 2 settings: shows "Newer settings", reads them as they are, but finds no
Twitch login (it looks for `twitch_token.json`), and refuses flow exports made at version 2.


## Version 1 (2026-11-01, round 78, in v0.3.0)

Step: `EventsUpgrade` (`core/event_types/events_upgrade.py`, the work in `EventConversion`).

- Widgets' own inputs (`widgets/<name>/inputs.json`) become event types (`event_types.json`, Overlay → Events)
  and the widget's `events.json`.
- Alerts get an event type (`AlertRule.event`); their own inputs go. The old file is kept as
  `alerts.before_round_79.json`.
- In flows, `alert.play.<id>` and `widget.send.<widget>.<input>` boxes become the event's Send box with
  "only to" that alert or widget. Imported older flows get the same change.


## Version 0 (before 2026-11-01)

No `settings_version` key. Older files were upgraded where they were read (alerts.json from before round 65,
flows from before round 55 / 63); that still happens and keeps working on files copied in by hand.
