# Live

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| Live | `/` | 2026-10-08 | - | - | - | - |  |
| Export a button (right-click; brings the flow it starts), Export page / Import (edit bar and the page's right-click menu) | `LiveExchange` | 2026-11-22 | - | - | - | 2026-11-22 | His round 98: "The page itself and every button should get an export/import version" |
| Import on a page asks: the buttons on this page, or as it was (a page with its look and button spots; Keep both renames it) | `onto_page`, `ExportImporter._put_page` | 2026-11-22 | - | - | - | 2026-11-22 | His round 98 |
| Edit view: the pages in the bar, editing stays on when a page is picked in the side list | `LiveDeckView._view`, `EDIT_KEY` | 2026-11-17 | - | - | - | 2026-11-17 | His 11-17 points 1 + 2 |
| Copy a button, paste it on any page (right-click a free spot) | `LiveDeckView._copy`, `_paste` | 2026-11-17 | - | - | - | 2026-11-17 | His 11-17 point 3; the old same-page copy is now Duplicate |
| Right-click a free spot: Add button here; right-click outside edit view: Edit the buttons + the same menus | `LiveDeckView._board_menu`, `_edit_switch_item` | 2026-11-18 | - | - | - | 2026-11-18 | His 11-17 point 4 + 11-18 "at least an edit option"; on a phone a long press |
| Button menu: Cut, Move to page, Swap places | `LiveDeckView._cut`, `_move_to_page`, `_start_swap` | 2026-11-18 | - | - | - | 2026-11-18 | His 11-18 pick 3 |
| Keys while editing: Ctrl+C / X / V / Z, Delete, Escape (under the mouse); Page Up / Down | `live_deck.js`, `LiveDeckView._key` | 2026-11-18 | - | - | - | 2026-11-18 | His 11-18 pick 2 |
| Undo (button + Ctrl+Z), last 50 saves since the start | `DeckStore.undo` | 2026-11-18 | - | - | - | 2026-11-18 | His 11-18 pick 5 |
| Ask before it runs | `DeckButton.confirm` | 2026-11-18 | - | - | - | 2026-11-18 | His 11-18 pick 11 |
| Start with this page on this device (view menu) | `START_KEY` | 2026-11-18 | - | - | - | 2026-11-18 | His 11-18 pick 14 |
| State: a flow output sets the button's on look (any run of the flow) | `DeckStates`, `FlowRunner.outputs_heard` | 2026-11-18 | - | - | - | 2026-11-18 | His 11-18 picks 7 + 8 and his "flow output variable"; kept through a restart (live_states.json) |
| A deck wider than a phone starts at the left edge (was cut off) | `LiveDeckView._view` | 2026-11-18 | - | - | - | 2026-11-18 | Found while checking |
| Full screen: the lip on the left slides in a full-height bar (the buttons move over and get narrower) with Leave full screen on top, the pages, and small last / next page arrows at the bottom (the corner button is gone) | `LiveDeckView._full_screen_bar` | 2026-11-25 | - | - | - | 2026-11-25 | His 11-24 point 1; order his 11-25 |
| Open Live pages also show a deck changed outside the toolbox (live_deck.json by hand, by Hex, a copy) within a second | `DeckStore.version` | 2026-11-24 | - | - | - | 2026-11-24 | His 11-24 point 2 |
| Pressed again while busy (button window): run every press / skip until it is finished / skip for some seconds; the same on every device; a skipped press shakes the button | `DeckButton.again`, `DeckPresses` | 2026-11-25 | - | - | - | 2026-11-25 | His 11-25: "paralell, block until finished, wait x seconds" |
