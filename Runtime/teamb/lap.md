# lap (fin/lap)
READY 575fa29
**First, for the build that is running now:** `wg_check.py` `read()` stops with KeyError `TEXCOORD_0` on the new house cells (their shadow bodies have no texture coordinates). `wg_clear.py` uses it for the walls beside the path, so `build.sh` should end at "STOP: something stands on the path". Mended on this branch (one line in `Runtime/worldgen/wg_check.py`).

**After every merge:** `godot --headless --path Runtime/app -s tests/lap.gd` (after `plug_in.sh`). Exit 0 good, 1 fault, 2 could not run. Four quarters of the lap (hour and weather differ) and the camera check of the built city run side by side.
Time: 190 s on the wall at load 20; the longest part needs 72 s of processor, so about 75 s on four free cores (reckoned, not measured). `turn=1..3` moves the hours on by a quarter each; `full=1` whole lap at each hour (before a release, not run); `prove=1` seven faults made on purpose, 7 of 7 noticed.

**Checks:** error lines; Porsche against cars, parked cars, guests, people, solids; cars through each other; place, height and heading continuous; tile and road under the car and ahead; every road in its order; red lights (stops counted); no stand of five minutes; camera: inside, too near, behind something, jumping.
`Runtime/worldgen/wg_camera.py miami` (20 s, `--test` 8 of 8): the eye along the path against walls, houses, posts and crowns of `cache/worldgen`.

**Built**
- `core/chase_camera.gd`: vans, SUVs, buses at the left kerb or in the next lane: the eye glides inwards (from 1.7 m left to 0.2 m at the least) from 30 m before, stays while the row lasts, goes back after two clear seconds. Measured at most 0.49 m/s, no overshoot, same at 10 and 60 Hz (new check in `tests/run.gd`). Script only: no draw call, no texture read. Off: `make_room := false`.
- `director/world_director.gd`, `way_ahead`: after the piece already chosen it left out one whole road and every turn (gaps of 74 to 762 m); lamps, shade and tiles looked at the wrong place. Mended.
- Also changed: `main.gd` (one line), `tests/run.gd`, `worldgen/wg_check.py` (one line).

**Tested on:** the city was not finished. Of its tiles `wg_camera.py` read 23 of the 128 along the path, with street furniture: nothing in the way. The drives ran on stand-ins: road graph of 03:58 from the traffic job, bridge and ground tiles of the bridges bench (invented ground, 127 tiles, one missing at km 5.6), stand-in cars. The last run, after merging main at 06:00, had no tiles. `tests/run.gd` 204 checks, 0 failed (6 parts missing).

**Faults found**
| km | what | state |
|---|---|---|
| 16.80-17.42 | eye inside parked vans and SUVs (left kerb), up to 0.07 m deep | cured |
| 8.82-8.85, 27.72-27.84, 27.96 | parked cars or a bus nearer than the lens can draw | cured |
| 4.53 | the Porsche stands for good (24 minutes seen; "room" for road 6550), day drive | open, traffic job; its branch has a change to `sim_room` for such a stand, not tried here |
| 10.77 | a parked SUV stands inside the Porsche: a parking bay hangs on the wrong road (`bays`, edge 4796, over 10 m from its lane); the eye is in it at 10.81 | open, traffic or street job |
| 10.51 | one lorry 0.16 m inside another, 23 m away | open |
| 12.37, 14.20, 17.17, 17.30 (before the last merge 8.02, 8.73, 8.80) | a car queueing right behind hides part of the Porsche, 187 s in the last lap, the stand at 10.78 included | open; proposal: whatever follows the Porsche stops 6 m behind it (traffic job) |
| 26.62 | eye touches the parapet beside the bend, or is within 0.2 m of it | open; look again in the real city |
| at lane ends, all four quarters (191 steps of one lap) | **the graph of fin/traffic makes the Porsche jerk at lane ends** (0.1 to 2.2 m of road per metre driven): `build_graph.py` there cuts lanes at the stop line and leaves uneven points, `road_graph.gd` `pos()` needs even ones. Resample after the cut. The graph of 25 December has none of it | open, traffic job |
| 13.94-14.01 | Porsche 0.6 to 1.45 m below the Brickell bridge deck; graph and decks come from different builds here | check in the real city |

**Not covered:** a drive through the real city; the current main's own road graph (its build did not finish in 10 minutes); real car models, cast, plants (for plants the code in `wg_camera.py` has never run); houses only by map outline: the view crosses the outline of Brickell City Centre (km 13.72-13.75) and one house at km 16.52, not looked into; picture, Metal, speed. One `ObjectDB` object left at quitting is let pass, cause unknown.
