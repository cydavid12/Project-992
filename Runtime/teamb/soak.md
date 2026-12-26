# soak: a night without a crash
READY 2721479 (branch fin/soak, origin/main of 26 December merged in)

**For job memory (makes GPU resources without end):** while macOS does not draw (window covered, screen dark, not yet shown) but the drive still runs, Godot's rendering device never ends a frame. Then the sky and sea passes pile up and NOTHING that is freed (tiles, buffers) is given back. The pause normally comes after two seconds, but only if the native helper reports it. main.gd now holds the drive after 90 steps without a drawn picture (`_nobody_draws`). From reading, not measured on a Mac. Not proven to be the causeway crash.

## Fixed
- **GPU side, by reading:** a lost answer of the light meter or cloud shade froze the exposure for the night: asked again after 240 drawn frames (air_effect, atmo_gpu). Buffers of contact shades and people's shadows were made anew at almost every change of count: now with room (contact, shadow_plan). Lamp materials were uploaded every frame: only on change (street_lamps).
- **Growing:** shadow_plan `_unread` grew without end while contact shades are off; lamp groups of a tile that came and went between two looks stayed (app_rig); scenes still loading at a change of place stayed in the engine (streamer, world_source `forget`); places of gone solids, old crash guests (solids, world_director).
- **Moved origin:** lamps of a tile that arrives in the frame of the move were moved twice, up to 8 km off (app_rig).
- **Time:** gusts in the plants were wind * time, so after hours each small change of wind made them race: now a grown distance `p992_drift` (nature shader, nature_lib, project.godot). The same for flags. Sea clock repeats every 1152 s, p992_time starts again at a cut or 16384 s. Cloud drift starts again at a cut after 1000 km. A changed time zone or summer time is noticed.
- A broken tile is tried again after 2, 8, 32 s and so on. Endurance report: real memory of the process, saved every 10 minutes.
- Read and found clean: steady_motion (its RID is freed at once), first_picture, wallpaper restart, cast events and life.

## Test
`godot --headless --path Runtime/app -s tests/soak.gd -- --world=nocturne --soak=6 --thin=4 --time=2026-10-31T20:00:00` (after plug_in.sh; `--standins --preset=balanced` for the stand-in director)
- nocturne, real director, stand-in ground: 6 h in 246 s on the loaded machine, 10 disturbances (sleep, moved origin, pause, quality, summer time, slow stretch, other place and back): 13 checks, 0 failed. From 4.2 h to 6 h nodes 2247 and 86.9 MB do not move. (Run before the quality disturbance was made to go back again by itself.)
- miami, stand-in director, 2.5 h in 111 s: 13 checks, 0 failed, 59 MB throughout.
- The lamp check fails on the old app_rig.gd and passes now. tests/run.gd: 163 checks, 0 failed. steady 100, endurance 17: 0 failed.

## NOT checked
Headless has no graphics device: nothing of the GPU side above was run, only read; RIDs are not counted, only nodes, objects, resources, static memory and our own containers. Cast, venue, nature, streets, car and the built city are not on this machine. tests/sharp.gd did not end within 100 s here. tests/solids.gd: 1 of 71 fails, its time limit (0.74 ms, 0.3 allowed) on a machine with load 15; not compared with main.
Left: if the sea's own readback never comes, wave heights for boats stand still (ocean_gpu `waiting`). A crash every 15 minutes restarts the app every time, because 10 good minutes clear the count. A frozen, living process is not restarted.

## The Mac, one real night
`--endurance` for 8 h: `growth_mb_per_hour`, `nodes_growing`, `hourly` in endurance_report.json. Cover the window and uncover it, let the screen sleep, sleep the Mac 30 minutes: the drive goes on, exposure right within seconds. After 3 hours: palms sway calmly, sea does not tremble. Video memory flat after the first full lap.
Switch off: `UNSHOWN` in main.gd very large; the rest has no switch.
Files of others: listed above, a few lines each.
