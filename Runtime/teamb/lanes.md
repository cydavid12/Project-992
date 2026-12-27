# lanes (fin/lanes)
READY 0b43fd7

Path, graph, tilt and blocked list are those of 89015f7: unchanged, nothing to rebuild for this part.

**Speed by hour** (whole laps with traffic and lamps, no picture, `Runtime/director/tests/speed.gd`; one lap for each hour, 23 December and Sunday 27; km/h)
| hour | lap min | median | 90 % | top | bursts over 100 | avenues: median by time | by distance | code |
|---|---|---|---|---|---|---|---|---|
| 3 h, two laps | 38, 38 | 43, 47 | 74, 102 | 132, 148 | 2, 9 | 47, 56 | - | after the lane cure |
| 8 h, rush | 56 | 38 | 74 | 118 | 8 | 40 | 49 | before it |
| 13 h | 51 | 41 | 78 | 128 | 8 | 38 | - | after |
| 17:30, rush | 55 | 39 | 69 | 116 | 5 | 44 | 52 | before |
| 22 h | 41 | 42 | 87 | 136 | 4 | 48 | 57 | before |
| Sunday 9 h | 53 | 38 | 77 | 126 | 7 | 41 | 51 | before |
| 13 h, rain | 59 | 35 | 64 | 94 | 0 | 34 | - | after |
| old code, 14:24 and 23:30 | 63, 58 | 34, 34 | 74, 73 | 110, 110 | 6, 4 | - | - | ce2e02d |

- **60 to 80 on the avenues is NOT reached as a median** (34 to 56): short blocks, bends, slower cars. Peaks there are 65 to 102.
- The hour shows in lap time, top speed and stands; the overall median hardly moves. One lap is one sample: two laps at 3 h had 2 and 9 bursts.
- `TEMPO` in `world_director.gd` holds the hours. Lamps ahead are set unseen for a green arrival (`_wave`), and a red one notices the Porsche (`_sensor`), colours in their order. Off: `wave_on = false`.

**Long stands**: in the last four laps 17, 65, 66 and 58 s at most (before: 148 to 230 s). Causes cured: it stood half way between two lanes at a line (km 7.78); a car half way round a wreck blocked the street for good (km 6.3); two streams had green at once; a needless merge at km 5.8. Whoever is stuck at a line in the wrong lane for 50 s is put on the drive again behind a short dark picture (`core/back_on_way.gd`).
**Lane changes** (`over.gd`): sideways 1.1 m/s, 0.9 m/s2, yaw 2.4 degrees/s, lean 0.13 degrees in the middle of nine; a calm driver (general figures, not measured): 0.7 to 1.4 m/s, up to about 1 m/s2. Worst one 1.5 m/s2 and 7.5 degrees/s.
**Every lap different**: ported from 2007322: a plan for each lap (`lap_plan.gd`; off: `story_on = false`) and the sky over a restart. The app had never remembered it: the fresh start wrote over what was saved. Not ported: its changes to weather and events. How far two laps differ was NOT measured (`vary.gd -- laps=3` never finished).

**Tests**: `run.gd` 300, `steady.gd` 117, `check_assets.py`: 0 failed. `slow.gd`, `vary.gd`, `back.gd`, `wheels.gd`, `over.gd` passed earlier tonight, before the last small changes. Two checks were made more exact, not only passed: `slow.gd` now counts cars gone IN SIGHT and measures sideways at the rear axle; `vary.gd` allows for ten seconds of rain.
`all_scripts.sh`: scripts load; 1 FAIL in `skyline/facade.gdshader` (PROJECTION_MATRIX sign), not from here.
`lap.gd`, all four quarters at day, dusk, night, rain, one seed: 9 of 16 good. No red light, no jump. The seven:

**Open**
- **Cars of the cast touch the Porsche**: km 1.49 (night, a visitor at 57 km/h meets it turning), km 2.64 (`police_passes_on_call` pulls in beside it), km 12.69 (rain). A cure tried in `traffic_sim.gd` did not help and was taken out.
- A person on a crossing touched at 2.7 m/s, km 10.42, rain: lamps now wait for people on foot; that place was not reached again, so NOT proved.
- Two large SUVs 0.11 m in each other, km 13.88. Eye 0.05 m from an SUV right behind, km 1.41.
- 1 or 2 objects left at quitting in 4 of 16 drives; source not looked for.
- Seeds 2 and 3, the drive through the built city, any picture of all this, Metal: not checked.
- Emergency braking up to 9.5 m/s2 when a car moves in ahead of a burst.

**Files of others**: `chase_camera.gd` (lens 6 degrees wider at 140 km/h, eye at most 1.1 m off the line driven, up to 4.3 m near), `wg_camera.py`, `main.gd` (three lines), `Runtime/facades/build.py`.
