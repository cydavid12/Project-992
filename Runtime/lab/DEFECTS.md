# What is still wrong
11 kinds of fault, 15 places, from 4 runs. Rendered by: llvmpipe (LLVM 20.1.2, 256 bits). **This is a software rasteriser: the picture is what the engine draws, but frame times mean nothing.**
107 faults on declared stand-ins (box cars, box city, made-up traffic) are left out: they will be replaced.
Reproduce: the command in the row. Coordinates: x east, y up, z = -north, metres. How the checks work and what they cannot see: `API.md`.

| # | Track | Sev. | Fault (worst example) | Places | Where | Picture | Reproduce |
|---|---|---|---|---|---|---|---|
| 1 | **runtime** | 7.6 | something at Main/Node/tile_0_-28/MeshInstance flickers by 19 levels in 2 of 7 steps while only the camera moves | 2 | [59.2, 4.48, -7013.27] | [flicker](../../Handoff/renders/lab/d_01_flicker.jpg) | `lab.py run --only app_day --shots drive` |
| 2 | **runtime** | 8 | Lane lines and kerbs are sawtoothed. Measured on the app's own --shot: balanced (FSR2 at 0.58 scale) 0.23 px, FSR2 at 1.0 0.13, FSR1 at 0.77 0.12, TAA at 1.0 0.09. The Mac uses MetalFX instead: not tested | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_02_by_eye.jpg) | `lab.py run --only app_day --shots drive` |
| 3 | **runtime** | 7 | Shadow edge on the curved tower breaks into a dotted pattern several metres wide; reads as a game at a glance | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_03_by_eye.jpg) | `lab.py run --only app_day --shots drive` |
| 4 | **light** | 7 | Head lamps burn the car ahead to pure white while the road just in front of our own car stays black | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_04_by_eye.jpg) | `lab.py run --only app_night --shots drive` |
| 5 | **light** | 7 | Night: the sky is brown and brighter than the buildings, with no street lamps, no lit windows and no light on the ground to explain it | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_05_by_eye.jpg) | `lab.py run --only app_night --shots drive` |
| 6 | **runtime** | 5.9 | jagged edges: long straight lines wobble by 0.31 px along the model's exactly straight edges (4x multisampling 0.17, no smoothing at all 0.29); 263 edges measured | 4 | whole picture | [jagged](../../Handoff/renders/lab/d_06_jagged.jpg) | `lab.py run --only app_night --shots drive` |
| 7 | **light** | 6 | Shaded walls are strongly blue at noon; bounce light from the sunlit sand and road is missing | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_07_by_eye.jpg) | `lab.py run --only app_day --shots drive` |
| 8 | **light** | 5 | Low sun paints every wall the same flat orange; no fall-off, no haze between near and far towers | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_08_by_eye.jpg) | `lab.py run --only app_sunset --shots drive` |
| 9 | **runtime** | 4.7 | 18.0 % of the picture is black without detail | 1 | whole picture | [crushed](../../Handoff/renders/lab/d_09_crushed.jpg) | `lab.py run --only app_night --shots drive` |
| 10 | **light** | 4 | At sunrise the camera looks north, yet the north-west horizon, away from the sun, glows yellow-orange; expected there: dull blue-pink. To be checked against a real sky | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_10_by_eye.jpg) | `lab.py run --only app_sunrise --shots drive` |
| 11 | **worldgen** | 3.4 | 2.3 % of the picture sparkles by more than 4 levels per frame, worst at Main/Node/tile_0_-28/MeshInstance | 1 | [59.88, 4.49, -7015.19] | [shimmer](../../Handoff/renders/lab/d_11_shimmer.jpg) | `lab.py run --only app_day --shots drive` |

## Scores and comparison with real photographs

### app_day: the app's own drive, day, seed 992.0, hour 13.0, commit de51265
Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering.

- `app_day_drive`: 12 of 23 numbers outside the range of real photographs; worst: tiles without any texture, % 75.06 (real 0 to 8.769); local contrast (32 px pieces) 1.82 (real 5.98 to 16.577); bright parts (95 %) 184.84 (real 193.44 to 232.08); road detail, 8 px 0.02 (real 0.638 to 3.492)

### app_night: the app's own drive, night, seed 992.0, hour 21.5, commit de51265
Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering.

- `app_night_drive`: 16 of 23 numbers outside the range of real photographs; worst: bright parts (95 %) 61.51 (real 131.59 to 193.2); upper sky over road, stops 3.41 (real -3.73 to 0.61); middle brightness 27.76 (real 42.54 to 80.31); deep shadow (5 %) 1 (real 8.2 to 28.39)

### app_sunrise: the app's own drive, sunrise, seed 992.0, hour 7.3, commit 036c2ff
Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering.

- `app_sunrise_drive`: 14 of 23 numbers outside the range of real photographs; worst: tiles without any texture, % 80.12 (real 1 to 37.05); road detail, 1 px 0.26 (real 0.634 to 1.134); road detail, 2 px 0.13 (real 0.749 to 1.58); highlights (99 %) 163.93 (real 200.48 to 252.85)

### app_sunset: the app's own drive, sunset, seed 992.0, hour 17.4, commit 036c2ff
Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering.

- `app_sunset_drive`: 11 of 23 numbers outside the range of real photographs; worst: tiles without any texture, % 75.81 (real 1 to 37.05); colour strength, bright parts 34.51 (real 7.73 to 21.69); road detail, 2 px 0.13 (real 0.749 to 1.58); road detail, 1 px 0.26 (real 0.634 to 1.134)
