# laps (fin/laps)
READY e704f9c

**Faults of the 12:48 run, cured at the cause**
| fault | cause | cure |
|---|---|---|
| Porsche touches a bus, 0.01 m | a body was drawn 1 % of its length ahead of where the traffic counts with it (bus: 12 cm), and a vehicle taken back from a touch was still drawn up to v/20 m past it, then hopped back | `director.gd` 0.56 for 0.58; `traffic_sim.gd` `shown()` |
| van 0.20 m inside a bus | long vehicles swing wide where two lanes turn side by side; only the Porsche was guarded | **better, not cured:** `traffic_sim.gd` `_long_ones()` takes that step back (see Open) |
| eye inside a lorry, too near a van | a lorry crept up to 4.8 m behind us although 6.2 m were wished; an overtaking SUV was noticed one second before | nobody moves up nearer than 5.8 m to the Porsche's tail; nobody enters a junction without that room; `chase_camera.gd`: makes way three seconds before one that comes up, and comes nearer (5.0 m at the least) when a tall one stands right behind |
| lamp posts km 2.24, 10.48, 12.50, barrier 26.61 | in a bend the eye, turning a little late, was carried out of the lane | **the camera was wrong, the city need not be built again**: the eye stays within 1.75 m of the line driven (`LANE`). `wg_camera.py` knows it: 0 places in the whole city |
| 2 to 4 objects left at quitting | recorded actors were asked for again and again and fetched once: they also stayed in memory for good | new `core/loads.gd`, used by cast and venue. The old exception for "1 instance" in `lap.gd` is gone |
| few stops at red | not run. The test only counted a stand within 12 m of the lamp | lamps are now counted by their own colour as they are passed, and red is a fault |

**Found besides**
- The drive was left at km 14.91: whoever starts or resumes on a short road stood in the wrong lane for four minutes and then took another turn. Now it begins in the lane its next turn leaves from.
- A visitor (overtaking car, cyclists, runner, oncoming cars of the cast) hopped a whole lane sideways the moment the Porsche began to change lanes, once into the Porsche (km 7.43). `events.gd` `_slip()`.
- Every lane change was drawn in ten steps a second (up to 13 cm sideways each), and the Porsche slid over without pointing there, 51 degrees off at walking pace. Now even in every picture and at most 0.2 degrees off (`drawn_at`, `moves_over()`); slow lane changes of the Porsche take 30 m. **Never seen in a picture.**
- Parked SUV in the Porsche's lane, km 10.77: `bays.py` checks the place where the app really draws the car. **The city needs new bays, no new build:** `cd Runtime/director && python3 bays.py miami`, then copy `cache/director/miami.ambient.json` to `cache/worlds/miami/director.ambient.json` (graph and drive stay).
- Every picture over 0.1 s lost time; after 5 s of it all cars within sight vanished at once. Now caught up unseen (`follow()`).
- The sky over Miami was an hour ahead of the clock from March to November (`main.gd` `_clock()`): summer pictures at a given `--time` change.

**Tests** (graph of 07:25, no renderer)
- `lap.gd`, final code: turn 0 day and rain good; turn 1 with seed 2 day, night and rain good, dusk one fault (Open, km 5.85). Built city against the eye: good, 0 places. The 12:48 run had 0 of 5 parts good.
- Earlier code of this branch: turn 0 dusk and night good, turn 1 4 of 4, turn 2 4 of 4, turn 3 2 of 4, twice (dusk and rain: Open). So every quarter was driven at every hour, but **turns 2 and 3 not again with the final code, seeds 1 and 3 not at all**.
- Lamps: `lamps.gd` 1500 approaches, 0 on red. In the drives 0 to 9 stops a quarter, 10 to 28 lamps, every one passed on green or yellow.
- New `Runtime/director/tests/near.gd`, 40 minutes, main against this branch: long vehicles through others 3 pairs, deepest 1.42 m, to 0; nearest one behind us 4.91 to 5.75 m. `_long_ones()` never had to act in that run, so it is **not proved** to be the cause.
- New `slow.gd`, final code, 0 failed: slow Mac 0 cuts, 98 short roads all begun in the right lane; lane change sideways 8.1 to 1.3 m/s, off its heading 50.9 to 0.2 degrees (one lane change of the Porsche in ten minutes).
- `lap.gd -- prove=1` 7 of 7 noticed. `run.gd` 278, `steady.gd` 100, `all_scripts.sh` 180: 0 failed. `events_play.gd`: only 4 of 61 moments, all pass, before `_slip()` had its last form.
- When the machine ran out of memory single pictures took 43 s and the app cut to the present as after sleep: four false faults in a drive. `lap.gd` keeps that apart now (`Awake`).

**Not checked:** a drive through the built city (stopped: it needs 0.8 GB and swap was full; `lap.gd -- worlds=<repo>/cache/worlds jobs=1`), any picture, Metal.

**Open**
- Two lanes run only 2.27 m apart where turns 16940 and 16942 enter road 5426 (km 5.8), and another pair at km 19.94: lorry and van side by side there still overlap by 0.05 to 0.11 m, 23 to 90 m from the Porsche. `lap.gd` turn=3 names it, rightly. At km 5.85 a car merging beside us also hides part of the Porsche for a moment (turn 1, seed 2, dusk). Cure: the lanes in `build_graph.py`.
- km 10.77: stands of up to 202 s behind a car that waits for a gap at a junction without a lamp (turn 20641 against 21822).
- `traffic_sim_next.gd` got only what it needs to run.

**Old fin/laps (25 December):** it held three commits, not one. 2007322 is a finished piece that never reached main: a plan for every lap, weather that remembers over a restart. Taken from it: `follow()`, summer time, crossings on the traffic's clock. The rest is dropped here because weather and events have been rewritten since; the merge commit lists it.
