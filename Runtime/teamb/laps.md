# laps (fin/laps)
READY COMMIT0

**Faults of the 12:48 run, cured at the cause**
| fault | cause | cure |
|---|---|---|
| Porsche touches a bus, 0.01 m | a body was drawn 1 % of its length ahead of where the traffic counts with it (bus: 12 cm), and a vehicle taken back from a touch was still drawn up to v/20 m past it, then hopped back | `director.gd` 0.56 for 0.58; `traffic_sim.gd` `shown()` |
| van 0.20 m inside a bus | long vehicles swing wide where two lanes turn side by side; only the Porsche was guarded | `traffic_sim.gd` `_long_ones()`: that step is taken back, for ten seconds at most, so nothing locks |
| eye inside a lorry, too near a van | a lorry crept up to 4.8 m behind us although 6.2 m were wished; an overtaking SUV was noticed one second before | nobody moves up nearer than 5.8 m to the Porsche's tail; nobody enters a junction without that room; `chase_camera.gd`: makes way three seconds before one that comes up, and comes nearer (5.0 m at the least) when a tall one stands right behind |
| lamp posts km 2.24, 10.48, 12.50, barrier 26.61 | in a bend the eye, turning a little late, was carried out of the lane | **the camera was wrong, the city need not be built again**: the eye stays within 1.75 m of the line driven (`LANE`). `wg_camera.py` knows it: 0 places in the whole city |
| 2 to 4 objects left at quitting | recorded actors were asked for again and again and fetched once: they also stayed in memory for good | new `core/loads.gd`, used by cast and venue. The old exception for "1 instance" in `lap.gd` is gone |
| few stops at red | not run. The test only counted a stand within 12 m of the lamp | lamps are now counted by their own colour as they are passed, and red is a fault |

**Found besides**
- The drive was left at km 14.91: whoever starts or resumes on a short road stood in the wrong lane for four minutes and then took another turn. Now it begins in the lane its next turn leaves from.
- A visitor (overtaking car, cyclists, runner, oncoming cars of the cast) hopped a whole lane sideways the moment the Porsche began to change lanes, once into the Porsche (km 7.43). `events.gd` `_slip()`.
- Parked SUV in the Porsche's lane, km 10.77: `bays.py` checks the place where the app really draws the car. **The city needs new bays, no new build:** `cd Runtime/director && python3 bays.py miami`, then copy `cache/director/miami.ambient.json` to `cache/worlds/miami/director.ambient.json` (graph and drive stay).
- Every picture over 0.1 s lost time; after 5 s of it all cars within sight vanished at once. Now caught up unseen (`follow()`).
- The sky over Miami was an hour ahead of the clock from March to November (`main.gd` `_clock()`): summer pictures at a given `--time` change.

**Tests:** TESTS0

**Old fin/laps (25 December):** it held three commits, not one. 2007322 is a finished piece that never reached main: a plan for every lap, weather that remembers over a restart. Taken from it: `follow()`, summer time, crossings on the traffic's clock. The rest is dropped here because weather and events have been rewritten since; the merge commit lists it.
