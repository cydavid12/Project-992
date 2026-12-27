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
