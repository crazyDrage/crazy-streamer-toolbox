# Flows > Boxes > Twitch > Stream

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| Cancel raid | `twitch.cancel_raid` | - | - | - | - | - |  |
| Create clip | `twitch.create_clip` | - | - | - | - | - |  |
| Download clip | `twitch.download_clip` | - | - | - | - | - |  |
| Get channel info | `twitch.get_channel` | - | yes | yes | yes | 2026-12-10 | 12-10: new field User (empty = your channel, a name = theirs: a raider's game and title). Unit test only, not tried with real Twitch; his 2026-12-10: works, understandable, usable in flow "Twitch - raid", "Twitch - set category" |
| Get clip video address | `twitch.clip_address` | - | yes | yes | yes | 2026-12-10 | his 2026-12-10: works, understandable, usable in flow "twitch - find clip" |
| Get clips | `twitch.get_clips` | - | yes | yes | yes | 2026-12-10 | his 2026-12-10: works, understandable, usable in flow "twitch - find clip" |
| Get next ad break | `twitch.get_ad_schedule` | - | - | - | - | - |  |
| Put stream marker | `twitch.create_marker` | - | - | - | - | - |  |
| Run ad break | `twitch.run_ad` | - | - | - | - | - |  |
| Set category | `twitch.set_category` | - | yes | yes | yes | 2026-12-10 | his 2026-12-10: works, understandable, usable in flow "Twitch - set category" |
| Set stream title | `twitch.set_title` | - | - | - | - | - |  |
| Start raid | `twitch.start_raid` | - | - | - | - | - |  |
| Update clip downloader | `twitch.update_clip_downloader` | - | - | - | - | - |  |
