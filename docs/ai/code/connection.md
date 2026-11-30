# Adding a connection (the toolbox talks to a new program or service)

Read `docs/ai/code/rules.md` first. Good small examples to copy: `connections/vnyan_connection.py` (send
only), `connections/rumble_connection.py` (reads, publishes events), `connections/sammi_connection.py` (an
HTTP API with pickers).

## Steps

1. `connections/<id>_connection.py`: `class <Name>Connection(ConnectionBase)` with
   - `id` (also its table in `toolbox.toml` and its tab), `title`, `icon` (a Material icon name);
   - `__init__`: `super().__init__({<default settings>}, settings)`. `enabled` is added for you and is
     **off** by default: a connection never talks to anything until the streamer pressed Connect;
   - `fields()`: what the tab asks for (`SettingField`; `secret=True` for passwords and tokens);
   - `start()`, `stop()`, `test(settings)`. `test` returns a `ConnectionStatus` and may ask the streamer
     something once (a login, a pairing popup). `start` never does, and never raises: a failure goes into
     the status;
   - `boxes()`: its boxes, one `Box` class each, named `<what>` (the toolbox adds them as `<id>.<what>`),
     each with a `group` (see `docs/ai/code/action.md`). The built-in connections use `add_actions(actions)`
     instead, where they hand their groups the client and add their own Box classes with `add_box`;
   - `retry_when_down = True` if it should connect by itself once the program is started later.
   - `default_flows()` (optional): a `.flows.toml` file (the format of Flows → Export folder) next to it; its
     tab gets "Add default flows", which puts them switched off into the folder the file names
     (`core/flows/DefaultFlows`; Twitch and YouTube have one, `tests/connections/test_default_flow_files.py`
     checks the triggers and fields of the built-in ones).
   - `settings_file()` + `fields_from_file(data)` (optional): a file that fills the tab's fields (YouTube:
     the JSON Google gives for an OAuth client, `connections/youtube/google_client_file.py`). The tab shows an
     upload; the values go into the fields, Connect still tests and saves them.
   - `account_choice()` (optional, for a program with several logins; Twitch has it): `(on, names)`, two
     callables: is its "Multiple accounts" switch on, and the accounts' names. Every box of the connection
     then gets an Account field (`ActionRegistry.accounts_for`, `core/actions/AccountHandler`): shown while the
     switch is on or when a box names one (rule 29), kept out of the box's own `run`. While the box runs,
     `core/connections/current_account.ACCOUNT.get()` is that account ("" = the main one, his answer 122): use
     its login there. Plan and answers: `docs/PLAN_multi_accounts.md`.
2. Everything else it needs goes into `connections/<id>/`, one class per file: the client, the actions class,
   the event mapping.
3. Add it to the list in `assembly/built_in_connections.py`, giving it `tables.get("<id>", {})`.
4. Events: take the `EventBus` in `__init__`, `publish("<id>.<what>", {...})`, and list the event's fields
   (`docs/ai/code/events.md`).
5. Tests: `tests/connections/test_<id>_connection.py`, the service faked. Pass `"enabled": True` in the test's
   settings.
6. Docs: a line in `docs/USER_GUIDE.md` (what the streamer has to switch on in the program), the folder map in
   `docs/ARCHITECTURE.md`.

The Connections page gets the tab by itself. Settings are saved into `[<id>]` in `toolbox.toml` when Connect
succeeds.

## How it has to behave

- An action of a switched-off connection raises `NotConnectedError` with words the streamer can act on
  ("X is switched off under Connections → X").
- An action of a connection that is on but failed tries again, so a program started after the toolbox works.
- Secrets (tokens, keys) go into their own file next to the settings (`config/secrets/<id>_token.txt`), never into
  `toolbox.toml`, never into a log or an error text.
- New permissions on the streamer's account (scopes, write access) are asked at Connect and are the
  streamer's decision; don't make them required for what already works.
- If you couldn't try it with the real program, say so in the class's docstring and on its tab, and name
  what is a guess.

## A REST service with many answers

`devtools/box_gen` writes the answer dataclasses, one Box class per box (and their shared base), the group
class, a fake and a test from a JSON spec with example answers: `docs/PLAN_box_maker.md`.
