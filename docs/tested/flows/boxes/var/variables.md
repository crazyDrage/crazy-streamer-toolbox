# Flows > Boxes > Variables > Variables

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| Delete variable | `var.delete` | 2026-10-30 | - | - | - | - | 12-08: Group first, Name lists that group's variables; new Group field: one outside it stays |
| Delete variables in group | `var.delete_group` | - | - | - | - | 2026-12-07 | His 12-07 (variable groups): the Variables page's Delete all in group as a box; out deleted. Tested in a flow run (unit test) |
| Get variable | `var.get` | - | yes | yes | yes | 2026-12-10 | his 2026-11-28: works, understandable, usable in flow "VTube Studio - default - model position: save/load"; 12-08: Group first, Name lists that group's variables ("No group" = in none); one outside the Group gives the Default; his 2026-12-10: works, understandable, usable in flow "Command - VTS - load model state", "Command - VTS - save model state" |
| Get variables in group | `var.get_group` | - | - | - | - | 2026-12-07 | His 12-07 (variable groups): "I guess it would be handy". Data-only; gives the names as a list (his 12-07: "should only get the variable names", loop with For each). Tested in a flow run (unit test) |
| Has variable | `var.exists` | - | yes | yes | yes | 2026-12-10 | His 12-07: "a check if a variable exist with trigger". Ports then / else like If; optional field (a.b); name list in groups. Tested in a flow run (unit test); 12-08: Group first, Name lists that group's variables ("No group" = in none); one outside the Group goes else; his 2026-12-10: works, understandable, usable in flow "Command - VTS - load model state", "Command - VTS - save model state" |
| Math on variable | `var.add` | 2026-10-08 | - | - | - | - | 12-08: Group first, Name lists that group's variables; Group "No group" takes it out of its group |
| Set field | `var.set_field` | 2026-10-08 | - | - | - | - | 12-08: Group first, Name lists that group's variables; Group "No group" takes it out of its group |
| Set variable | `var.set` | 2026-10-08 | yes | yes | yes | 2026-12-10 | his 2026-11-28: works, understandable, usable in flow "VTube Studio - default - model position: save/load"; 12-08: Group first, Name lists that group's variables; Group "No group" takes it out of its group; his 2026-12-10: works, understandable, usable in flow "Command - VTS - save model state" |
| Temp variable | `var.temp` | 2026-12-13 | - | - | - | - |  |
