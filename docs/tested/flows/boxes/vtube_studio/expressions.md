# Flows > Boxes > VTube Studio > Expressions

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| Expression on / off | `vts.set_expression` | - | yes | yes | yes | 2026-12-10 | his 2026-12-10: works, understandable, usable in flow "VTS - human - controller (switch)", "VTS - tail direction", "Command - VTS - load model state" |
| Get active expressions | `vts.get_expressions` | - | yes | yes | yes | 2026-12-10 | His 12-07 (viewers save / load the model state from chat): the model's toggles (outfit, arm, wings) are expressions. Out expressions (on) and all. Tried 12-07 on his real VTS in his test flows "VTS model state: !save / !load" (Test run with a chat event, send chat collected): save, change, load = the same position, expressions, item scenes and item sets; also loaded from the dragon model; his 2026-12-10: works, understandable, usable in flow "Command - VTS - save model state" |
| Is expression on | `vts.expression_active` | - | yes | yes | yes | 2026-12-10 | his 2026-12-10: works, understandable, usable in flow "VTS - human - controller (switch)" |
