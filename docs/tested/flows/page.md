# Flows

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| Flows | `/flows` | 2026-10-08 | - | - | - | - |  |
| Edit flow | `/flows/edit` | 2026-10-08 | - | - | - | - |  |
| Select → Export; a flow's and a folder's Export and Import use the one export / import window | `FlowsPage._export_many`, `_export_folder`, `_import` | 2026-11-22 | - | - | - | 2026-11-22 | His round 98: "in the select few should be a button for exporting" |
| Import an older exported flow (its alert / widget boxes become Send boxes; a newer one is refused) | `FlowLibrary.upgrade` | - | - | - | - | 2026-11-01 |  |
| Box IDs on the canvas (n3, t1 in front of each title) | `DrawflowGraph._html` | 2026-11-03 | - | - | - | 2026-11-03 |  |
| Pick several boxes (Shift + click, Shift + drag a frame): drag, copy, paste, duplicate, delete them together | `tbFlowMulti` | 2026-11-03 | - | - | - | 2026-11-03 | mouse only; phone has no Shift yet |
| Groups on the canvas: name, colour, move with its boxes, resize, fold into one box | `FlowGroup` | 2026-11-03 | - | - | - | 2026-11-03 | mouse only on phone too |
| Right click on a flow, in the side list and the overview: Open, new window, Run, Stop, Duplicate, Copy, Paste above, Move, Hide, Export, Delete | `FlowsPage side_menu` | 2026-11-23 | - | - | - | 2026-11-23 | His 11-23: "Right click a flow should give the the same context m,enue as in the overview", "past will past the copy above the current item". A folder stays A-Z until something is pasted into it, then it keeps that order |
| The orange flask after the title of a box or Start box nobody has said works yet (like the Add box window) | `BoxDots.untested`, `start_untested` | 2026-11-25 | - | - | - | 2026-11-25 | His 11-25: "add the WIP icon the the box in the flow, too" |
