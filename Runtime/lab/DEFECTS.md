# What is still wrong
12 kinds of fault, 17 places, from 4 runs. Rendered by: llvmpipe (LLVM 20.1.2, 256 bits). **This is a software rasteriser: the picture is what the engine draws, but frame times mean nothing.**
107 faults on declared stand-ins (box cars, box city, made-up traffic) are left out: they will be replaced.
Reproduce: the command in the row. Coordinates: x east, y up, z = -north, metres. How the checks work and what they cannot see: `API.md`.

| # | Track | Sev. | Fault (worst example) | Places | Where | Picture | Reproduce |
|---|---|---|---|---|---|---|---|
| 1 | **light** | 9 | DO NOT MERGE YET: app_rig.gd in place of core/environment.gd (light 574c9bb, app 66f3577) gives brown murk at noon and near-black at sunrise, sunset and night. Distance from real photographs, app then trial: day 15.1 / 24.7, night 10.2 / 14.5, sunrise 9.1 / 22.5, sunset 7.8 / 19.6. Same with test/app_shot.sh, at quality test and high. Left: app now, right: trial | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_01_by_eye.jpg) | `lab.py run --only app_day --shots drive` |
| 2 | **runtime** | 7.7 | something at Main/Node/tile_0_-28/MeshInstance flickers by 20 levels in 2 of 7 steps while only the camera moves | 2 | [59.2, 4.48, -7013.27] | [flicker](../../Handoff/renders/lab/d_02_flicker.jpg) | `lab.py run --only app_day --shots drive` |
| 3 | **runtime** | 8 | Lane lines and kerbs are sawtoothed. Measured on the app's own --shot: balanced (FSR2 at 0.58 scale) 0.23 px, FSR2 at 1.0 0.13, FSR1 at 0.77 0.12, TAA at 1.0 0.09. The Mac uses MetalFX instead: not tested | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_03_by_eye.jpg) | `lab.py run --only app_day --shots drive` |
| 4 | **runtime** | 7 | Shadow edge on the curved tower breaks into a dotted pattern several metres wide; reads as a game at a glance | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_04_by_eye.jpg) | `lab.py run --only app_day --shots drive` |
| 5 | **light** | 7 | Head lamps burn the car ahead to pure white while the road just in front of our own car stays black | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_05_by_eye.jpg) | `lab.py run --only app_night --shots drive` |
| 6 | **light** | 7 | Night: no street lamps, no lit windows and no city glow on the ground; the whole picture is too dark (the brown sky is gone since 66f3577, but nothing lights the scene now) | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_06_by_eye.jpg) | `lab.py run --only app_night --shots drive` |
| 7 | **runtime** | 5.8 | jagged edges: long straight lines wobble by 0.30 px along the model's exactly straight edges (4x multisampling 0.17, no smoothing at all 0.29); 259 edges measured | 4 | whole picture | [jagged](../../Handoff/renders/lab/d_07_jagged.jpg) | `lab.py run --only app_night --shots drive` |
| 8 | **runtime** | 6.0 | something at Main/Node/tile_0_-28/MeshInstance changes in one frame (2 to 3) by 11 levels while only the camera moves | 1 | [64.39, 4.63, -7017.99] | [pop](../../Handoff/renders/lab/d_08_pop.jpg) | `lab.py run --only app_night --shots drive` |
| 9 | **light** | 6 | Shaded walls are strongly blue at noon; bounce light from the sunlit sand and road is missing | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_09_by_eye.jpg) | `lab.py run --only app_day --shots drive` |
| 10 | **runtime** | 5.0 | 20.6 % of the picture is black without detail | 1 | whole picture | [crushed](../../Handoff/renders/lab/d_10_crushed.jpg) | `lab.py run --only app_night --shots drive` |
| 11 | **light** | 5 | Low sun: walls are still one flat tone each, with no haze between near and far towers (the exaggerated orange is gone since 66f3577) | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_11_by_eye.jpg) | `lab.py run --only app_sunset --shots drive` |
| 12 | **worldgen** | 3.4 | 2.3 % of the picture sparkles by more than 4 levels per frame, worst at Main/Node/tile_0_-28/MeshInstance | 2 | [59.91, 4.49, -7015.27] | [shimmer](../../Handoff/renders/lab/d_12_shimmer.jpg) | `lab.py run --only app_day --shots drive` |

## Scores and comparison with real photographs

### app_day: the app's own drive, day, seed 992.0, hour 13.0, commit 66f3577
Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering.

- `app_day_drive`: 12 of 23 numbers outside the range of real photographs; worst: tiles without any texture, % 75.06 (real 0 to 8.769); local contrast (32 px pieces) 1.75 (real 5.98 to 16.577); bright parts (95 %) 184.91 (real 193.44 to 232.08); road detail, 8 px 0.02 (real 0.638 to 3.492)

### app_night: the app's own drive, night, seed 992.0, hour 21.5, commit 66f3577
Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering.

- `app_night_drive`: 16 of 23 numbers outside the range of real photographs; worst: bright parts (95 %) 63.45 (real 131.59 to 193.2); upper sky over road, stops 3.55 (real -3.73 to 0.61); middle brightness 21.14 (real 42.54 to 80.31); deep shadow (5 %) 0.21 (real 8.2 to 28.39)

### app_sunrise: the app's own drive, sunrise, seed 992.0, hour 7.3, commit 66f3577
Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering.

- `app_sunrise_drive`: 10 of 23 numbers outside the range of real photographs; worst: tiles without any texture, % 79.12 (real 1 to 37.05); road detail, 1 px 0.27 (real 0.634 to 1.134); road detail, 2 px 0.15 (real 0.749 to 1.58); road detail, 4 px 0.07 (real 0.802 to 2.156)

### app_sunset: the app's own drive, sunset, seed 992.0, hour 17.4, commit 66f3577
Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering.

- `app_sunset_drive`: 7 of 23 numbers outside the range of real photographs; worst: tiles without any texture, % 75.75 (real 1 to 37.05); road detail, 1 px 0.29 (real 0.634 to 1.134); road detail, 2 px 0.17 (real 0.749 to 1.58); road detail, 4 px 0.09 (real 0.802 to 2.156)
