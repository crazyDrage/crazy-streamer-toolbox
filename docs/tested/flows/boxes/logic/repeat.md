# Flows > Boxes > Logic > Repeat

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| For each | `logic.for_each` | 2026-10-08 | yes | yes | yes | 2026-12-10 | his 2026-12-10: works, understandable, usable in flow "Command - VTS - load model state", "OBS - play twitch clip", "start softwares" |
| Loop (start / stop) | `logic.loop` | 2026-12-09 | - | - | - | 2026-12-09 | His 12-09: "this loop boxes needs an `next` trigger input": a wire into 'next' starts the next round while this one goes on (after its pause, at least 0.05 s), like For each's; each round keeps its own 'round' |
| Repeat | `logic.repeat` | 2026-12-09 | yes | yes | yes | 2026-12-10 | His 12-09: a 'next' dot like For each's, and the orange dot 'number' (1, 2, 3, ...); without a wire into next it waits for each round, as before; his 2026-12-10: works, understandable, usable in flow "VTS - tail direction" |
