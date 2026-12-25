# Visual quality lab
Finds what is still wrong with the pictures. Start: `Runtime/lab/DEFECTS.md` (worst first, one owner each).
```
python3 Runtime/lab/lab.py run [--only miami_day] [--shots skyline] [--quick]   # capture + find faults; same command on the Mac
python3 Runtime/lab/lab.py report                                              # DEFECTS.md, trend, blind sheets
python3 Runtime/lab/lab.py run --project <copy of the app> --trial NAME      # try a change without touching the reports
python3 Runtime/lab/lab.py selftest                                            # the detectors on planted faults, about 50 s
```
Needs `pip install numpy pillow scipy opencv-python-headless trimesh embreex`, Godot (`$GODOT` or `cache/godot/`); on Linux also `mesa-vulkan-drivers xvfb`. Results: `cache/lab/<stamp>_<run>/` (pictures, `run.json`, `defects.json`, `crops/`).

## Hooks (track runtime, please offer these)
`capture.gd` starts the project's main scene and looks for a node in group **`lab`** (or the root node) with any of these methods. All are optional; without them the lab only sees the default view, and says so in the report.

| Method | Meaning |
|---|---|
| `lab_setup(cfg: Dictionary)` | Before anything else. `cfg`: `slug` (miami), `condition`, `seed`, `hour` (0-24, local), `weather` (clear, rain, fog, overcast), `wetness` 0-1. The same cfg must give the same world. |
| `lab_ready() -> bool` | True when the tiles around the current camera are loaded. Also asked again after every camera change. |
| `lab_route(s: float) -> Transform3D` | Point on the driven lane `s` metres from the start of the drive, -Z = direction of travel, on the road surface. |
| `lab_state() -> Dictionary` | `{"time": s, "agents": [{"id", "kind", "pos":[x,y,z], "yaw": degrees clockwise from north, "speed", "wants": wished speed, "waiting": true at a red light, "half":[x,y,z]}]}` in m and m/s. |
| `lab_origin() -> Vector3` | Only with a moving origin: world position of the scene's zero. |

- Vehicles and people: group **`agents`** (they are left out of ground checks).
- For the frozen sequences the lab sets `paused = true` and `Engine.time_scale = 0` and moves only its own camera: streaming, LOD and exposure code must keep running then (`PROCESS_MODE_ALWAYS`).
- Geodata frame to Godot: x = east, y = up, z = -north.

## What is checked
Material missing or one flat colour; holes, back faces; camera inside something; z-fighting; texture stretched, blurry or visibly repeated; floating or intersecting pieces; steps and gaps on the driving line; LOD pops, flicker, shimmer; flat areas; burnt out, crushed, banding; vehicles that collide, stand still or jump. Every check is proved on planted faults in `selftest/`.
**"No pixels, ever":** every scored view is drawn at 2560x1440, `--preset=ultra --scale=1`, automatic quality off, 60 frames of slow travel (3 cm each) as history (about 38 s per frame on four processor cores without a graphics chip, whatever the effects). Over these the lab measures, for wing, car, car lamps, street lamps, railings, palms, lane paint, signs, traffic and buildings on their own: the share of edges that jump within one pixel (no smoothing 99 %, 4 samples 33 %, limit 55 %), the wobble of straight edges (limit 0.21 px) and shimmer, single-frame jumps as a share of the edge's contrast (no smoothing 2.0 %, 4 samples 0.5 %, limit 1 %). `report.py` neither scores nor shows a capture below these settings and says why.
**Blind spots:** vertex shaders (wind, waves) and skinned meshes are traced at rest; cut-out leaves count as solid; a fault behind a wall is not seen; mirrors and shadows are only judged by eye.

## Performance on the Mac
The runtime writes one CSV line per frame (format in the head of `perf.py`); `python3 Runtime/lab/perf.py log.csv --out Runtime/lab/PERFORMANCE.md` turns it into percentiles, memory growth, thermal state and a pass or miss against 30 fps. A log without machine data, or from a software rasteriser, is marked as unusable.

## Judging
Rubric and goal (95 per place, never averaged): `Runtime/CONTRACT.md`. `verdicts.json` holds the written review of one exact capture, in twelve separate views; a new capture needs a new review. Faults found by the checks cap the score. `eye.json` holds faults found by looking. `REGRESSIONS.md` compares each run with the one before and shows picture pairs.
`buildings.py` inspects every building near the camera against its real map footprint, from outside: missing, wrong height, hanging foot, no windows, wrong storey height, windows cut or in the roof edge, matt glass, stretched, no material, flat, cloned. Windows that only a shader draws are checked in the street camera's picture, straightened onto the wall: none visible, or rows at an impossible storey height. This needs a wall over 6 m wide and 6 m high seen at more than 4 pixels per metre; other walls are not checked, and rows more than half the wall's height apart cannot be measured.

## What the lab leaves out on purpose
- Trunk and crown, or two detail levels, of plants; far and near part of one house front; parts of one parked car: overlapping there is by design (`detect.by_design`).
- Loose plant and car parts that touch nothing are not reported, because the test cannot tell a leaf from a fault. A tree that really hovers must be seen by eye.
- Movement and traffic are only judged from a run with `sim` frames; the full-size runs freeze the street and count movement as 0.
