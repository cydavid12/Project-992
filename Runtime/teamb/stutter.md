# stutter: even frames and cheaper settings (branch fin/stutter, origin/main merged)
READY 2246da7

**Found by reading Godot 4.8 and proven here with the software renderer**
- `Updating buffers is forbidden during creation of a compute list`: every question to the RenderingServer first carries out what the loading threads ordered. The sea asked for its two depth maps INSIDE an open compute list, so furniture of a tile loading just then was refused and lost. Small test, 200 instance buffers: 22 lost before, 0 after. A test now reads all scripts for it.
- **Long stalls, likely cause: looks into the graphics chip.** `get_instance_transform`, `duplicate()` and `surface_get_arrays` on something loaded from a file fetch it back, and the engine waits each time until everything in flight is drawn. Counted: a tile of the city 14 such waits (median of 79 tiles on the way), 100 at most, for the shades under furniture; a new kind of plant 30 to 87; every new kind of car; an event's first picture. Now none while driving.

**Changed**
- `core/rows.gd`: places of instances come back by themselves some pictures later (shades, lamps, traffic lights). Shades ask only for tiles within 145 m and cost a sixth per look.
- Plants: copies of a mesh and its pictures are read by the worker thread; only the kinds of the tile that came are put together again; its mask is decoded by the worker.
- Cars: every kind is prepared at the start. `core/warm.gd`: all shaders of the place get their programs behind the first picture.
- **Traffic lights work in the city**: the script looked for `st_signal_`, the tiles say `f_signal_`; they never changed colour.
- `core/hitches.gd`: every frame over 120 ms writes one line with what it held (also in endurance_report.json). The endurance run started `/bin/ps` every 10 s, a stall of its own; it asks the Mac's helper now.

**New speed cuts, each with its own switch** (`speed_plan.gd`; counts from the engine's shaders, no time measured)
| cut | saves | loss | balanced |
|---|---|---|---|
| `one_split` | 8 to 16 of about 77 reads a pixel in the sun: the engine blends two sun maps over the whole split | see picture | on |
| `slow_clouds` | 56 % of the cloud march, only when more than 60 % of the sky is covered | there clouds change shape every 4.8 s instead of 2.1 | on |
| `thin_sun` | 32 MB, half the sun map's traffic | none seen | on |
| `plain_sun` | 4 to 28 more reads | hard shadows of roofs | off |
| `no_prepass` | SSAO, SSR and on Apple the whole depth pre-pass | contact darkness, wet reflections | off |
| `less_aniso`, `small_sky` | texture traffic | far lane lines, paint | off |
- Nothing to gain: the big renderer of 4.8 has no half precision; MetalFX has no settings but the scale.

**Tests**: `tests/run.gd` 236 checks, 0 failed; steady 100, endurance 17, soak (stand-in) 13, 0 failed; calm_test all good; `tests/rows.gd` with the real renderer 5 of 5; `tests/plants_drive.gd` on the real plants: 28 kinds, 0 wrong, main thread's longest frame 10 to 7 ms and 12 to 6 ms here (km 5, km 11). App with stand-in world drawn 2 minutes: no error. One lap by day (no built city, cars or plants here): the same 33 position lines and 1 camera line as origin/main, nothing new.
**The Mac, one command** (20 min, window in view): `caffeinate -d -s Runtime/mac/stutter.sh`. Send back `cache/mac/stutter/summary.txt` and `switches/profile.md`. Good: no `Updating buffers` line, `P992 hitch` lines rare and without `rows` or `plants`.
**Not checked**: any time or stall on Metal; the real city (not packed yet); that the 2.2 s stall was this. Picture `Handoff/renders/stutter/cuts_same_street.jpg`: base, one_split, thin_sun and no_prepass on a made-up street, no loss seen in the first two. `slow_clouds`, `less_aniso`, `small_sky` were not looked at. Memory of the warmed programs on Metal: the Mac must compare `footprint` with and without `P992_NO_WARM=1`.
**Switch off**: `P992_NO_WARM=1`, `P992_NO_HITCHES=1`; cuts: take the name out of `ON`.
**Files of others, few lines**: `main.gd`, `endurance.gd`, `profile.gd`, `quality.gd`, `shadow_plan.gd`, `street_*.gd`, `ocean_gpu.gd`, light (`air_effect`, `aerial.glsl`, `light_rig`), `nature_*`, `vehicle/traffic.gd`, `cast/actor.gd`.
