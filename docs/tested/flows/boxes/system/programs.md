# Flows > Boxes > Programs > Programs

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| Close program | `system.close_program` | 2026-11-22 | - | - | - | 2026-11-22 | His 11-22: "can we make a flow to close software, too?". Like its X (WM_CLOSE to its open windows; Linux SIGTERM), every copy by its file names; Force = End task; waits until gone (10 s, 0 = no wait); out was_running / closed; in the tray without Force: fails and says Force; never the toolbox itself. Tried on a throwaway Tk window (asked: closed itself in 0.08 s; forced; no window: not asked); none of his programs closed. Linux (Docker, python:3.14-slim, temp/linux_check/close_check.py): /proc, SIGTERM, SIGKILL, the box end to end incl. two copies, one that ignores SIGTERM, a path he set: 11 of 11 OK |
| Run program | `system.run` | 2026-10-08 | - | - | - | - |  |
| Run Python | `system.python` | 2026-10-30 | - | - | - | - |  |
| Start program | `system.start_program` | 2026-11-22 | yes | yes | yes | 2026-11-23 | His 11-22: a connection's program (OBS, VTube Studio, ...); the path added on its tab, never searched by the box; not again when it runs; doesn't wait (his answer). Tried: "running already" on T.I.T.S.; OBS not started (no OBS work); his 2026-11-23: works in flow "start softwares"; his 2026-11-23: understandable in flow "start softwares"; his 2026-11-23: usable in flow "start softwares" |
