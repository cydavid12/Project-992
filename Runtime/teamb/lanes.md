READY c12c359

# lanes, part 4: cars in each other, more speed (new path, 30.64 km)

`lap.gd` now has the check `drawn`: every car shown by anybody (traffic, parked, visitors, scenes) against every other, over 0.2 m, with street and kilometre. Wrecks against the recovery lorry that loads them are left out.

Pairs, step 0.09 s (11 pictures a second), real parked bays, 8 km parts:
- Before (build eefa71e, seed 1): day part 14, one of them the same car twice (4th Street 4, Alton Road 3, Washington Avenue 4, MacArthur Causeway 2, Ocean Drive 1); dusk part 84 (Southeast 2nd Street, Brickell Plaza 14, South Miami Avenue, Southwest 3rd Street).
- After: seed 1, day 0; other quarter: dusk 0, rain 0, day 1 (parked vans, cured since by their true sizes). Seed 3: day 0/1/0 (three quarters), night 0/0/0/0, rain 1/0/0, dusk 2/0. The same car twice: 0 everywhere. Step 0.033 s, seed 2: day 1, night 0. Not finished at that step: rain, dusk (disk full).
- Still there: km 27.90, 15 m side road, 120 m away, 0.81 m, 1.3 s; km 30.43, 15th Street, 126 m, 0.51 m; km 14.06, side-street visitor and a parked car, 137 m, 1.05 m, 0.6 s (rule widened since, dusk not driven again); km 13.66, 253 m, 0.38 m; km 1.34, 116 m, 0.33 m, 21 s.

Causes: two painted bays showed one space of the director; bays in the way of long turns; visitors through traffic and parked cars; a scene took a car over one picture before the app hid it. Any two vehicles within 330 m are now kept apart whatever their lanes.

Speed (speed.gd, one lap each; 0 reds by the Porsche, 0 contacts, no other car seen on red):
| hour | median | a tenth over | top | bursts over 100 | MacArthur / Julia Tuttle median | longest stand |
|---|---|---|---|---|---|---|
| 2 | 41 | 105 | 167 | 14 | | 21 s |
| 3 | 41 | 96 | 167 | 15 | | 33 s |
| 8 | 39 | 72 | 120 | 5 | 66 / 66 | 62 s |
| 13 | 42 | 89 | 131 | 13 | 80 / 90 | 51 s |
| 17:30 | 38 | 68 | 127 | 6 | 56 / 68 | 66 s |
| 22 | 41 | 87 | 173 | 10 (16 before the last change of the night) | | 25 s |
| 13, rain | 34 | 67 | 103 | 1 | 64 / 74 | 105 s (test says FAULT over 100 s) |

These laps were driven before the last merge of fin/next. The night aim of 15 bursts is met at 3 h only. Hard braking up to 8.5 m/s2 at night (9 and 3 emergency brakings), when somebody pulls in. over.gd calm; run.gd 300 checks, 0 failed.

Not proven: tiles at 180 km/h (the route is asked for 45 s ahead, but no picture was drawn); the same on the Mac. lap.gd at 0.09 and 0.033 s says FAULT in most parts for a hop at the very start (km 0.00).

---

# lanes, part 3 (fin/lanes, on top of fin/next)
READY 4b25139

Path, graph, tilt unchanged: nothing to rebuild.

**1. Nothing touches the Porsche.** `lap.gd`, every quarter at day, dusk, night and rain, seeds 1, 2, 3: **47 of 48 good** (`cache/L_c`, before: 9 of 16). No contact with a visitor, a person or a car, no red light. The one: rain, seed 3, km 6.33, it stood 300 s behind a wreck scene; the same drive passed when repeated. Since then whoever stands 150 s is put on the drive again behind a short dark picture.
- Visitors of the cast (`cast/godot/events.gd`, `_run_car`): each looks four seconds ahead, for a Porsche that keeps its speed, pulls away or brakes; under 0.5 m it brakes or keeps to its side; it takes bends like a careful driver; a step nearer than 0.25 m is not taken. Other scenes that drive (crossing cars, riders, cabs, `crash.gd`) do NOT have this rule; they caused no contact in the 48 drives.
- After those 48 drives came: the merge of fin/next, the 150 s rule, a quicker glide of the eye. Tested since with `run.gd` 300 and `over.gd` only.

**2. Nobody touched on a crossing.** km 8.91: a slanted crossing, the Porsche stopped by the end of the lane and not by the line people walk on. km 10.42: a lamp set early gave green to people on foot. Both cured (`_before_people`, `_on_foot`).

**3. Avenues livelier.** Whole laps with traffic and lamps, one for each hour, no picture (km/h; avenues = Alton Road, Biscayne, 36th, 41st, Indian Creek, Collins)
| hour | lap min | median | 90 % | top | bursts over 100 | avenues by time | by distance | 90 % | longest stand s |
|---|---|---|---|---|---|---|---|---|---|
| 3 h | 37 | 43 | 92 | 146 | 7 | 50 | 66 | 88 | 47 |
| 8 h, rush | 45 | 42 | 73 | 121 | 4 | 43 | 60 | 75 | 60 |
| 13 h | 47 | 41 | 75 | 128 | 3 | 40 | 56 | 76 | 84 |
| 17:30, rush | 51 | 40 | 72 | 128 | 3 | 47 | 58 | 74 | 60 |
| 22 h | 38 | 43 | 80 | 140 | 3 | 44 | 56 | 78 | 21 |
| Sunday 9 h | 46 | 40 | 77 | 126 | 6 | 44 | 58 | 75 | 44 |
| 13 h, rain | 51 | 35 | 66 | 91 | 0 | 40 | 47 | 61 | 49 |
- **A median of 60 by time is NOT reached** (40 to 50). Half of the avenue's metres are driven faster than 56 to 66 in the dry (part 2: 48 to 58). What is left: pulling away, slower cars ahead, bends, blocks of 90 m.
- Lamps along the whole street ahead now work together (`_sensor`, `_ask`): the next ones stay green up to 30 s longer or change early, colours in their order.
- Price: other cars ran a red lamp 0 to 6 times a lap (before 0 to 3); not looked at where. Bursts over 100 are not more than in part 2.

**4. Objects left at quitting**: a tile still being made was never freed (`streamer.gd`); none left in the 48 drives.

**Cost**: the director's tick, ten a second, 2.2 to 3.0 ms in the middle on this busy machine against ce2e02d; measured before the last lamp work.

**Lane changes** (`over.gd`): sideways 1.1 m/s, 0.9 m/s2, yaw 2.4 degrees/s, lean 0.13 degrees in the middle of nine; a calm driver (general figures, not measured): 0.7 to 1.4 m/s, up to about 1 m/s2. Worst one 1.5 m/s2 and 7.5 degrees/s.
**Every lap different**: ported from 2007322: a plan for each lap (`lap_plan.gd`; off: `story_on = false`) and the sky over a restart. The app had never remembered it: the fresh start wrote over what was saved. Not ported: its changes to weather and events. How far two laps differ was NOT measured (`vary.gd -- laps=3` never finished).


**Open**: braking up to 7.4 m/s2 when a car moves in ahead. `steady.gd` ran into its time limit on the loaded machine after the merge: not confirmed. Not checked: the drive through the built city, any picture, Metal, the new path of job design.
**Files of others**: `events.gd`, `streamer.gd`, `chase_camera.gd` (eye at most 1.1 m beside the line driven, both sides, gliding).
