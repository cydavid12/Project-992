# skyshow: hand-in (branch fin/skyshow)
READY 922575f

**Plays by itself in Miami, by clock and weather (`cast/godot/heavens.gd`, `sky_plan.gd`; cast.gd calls it once a frame)**
- Thunderstorm: channel with branches or inside the cloud, lights cloud, street, bay; thunder by distance (343 m/s, `due()`, read by `sound.gd`). A warm cloudburst has a few strokes too. Never more than three bright moments a second.
- Heat lightning far out over the sea or the Everglades, about 100 evenings from May to October, no sound.
- Fireworks: 4 July 21:00 (20 min, four places) and New Year 00:00 (15 min, three places), the town's own rockets on those nights, smoke, light on the street, in the night mirror of the bay. A wedding or a game: one minute, whenever the events ask for `fireworks`.
- Double rainbow opposite the sun after a shower (angles and colours computed from drops of water).
- Moon with its place, phase and dark seas; stars; Venus, Mars, Jupiter, Saturn in their places; fans of light on some evenings.
- Airliners of the real runways by wind direction with lights; trails of high aircraft in winter evenings, behind the clouds. Drone show (300 drones, five own figures) when the events ask for it.
- Not mine: helicopters, seaplanes, airship and the days of drone shows and weddings come from job events.

**Cost, counted.** Nothing running: 0 draw calls, about 0.08 ms on one core here. Aircraft in view: 2 calls, 1,340 triangles at most. Storm: 1 call, below 1,900 triangles and one lamp without shadow, only while it flashes. Fireworks finale: 4 to 6 calls, 26,400 triangles, no particles of the engine; the mirror of the bay is asked for at each opening (at most twice as often as usual). Rainbow 1 call; far storm 1 call; trails 1 call, 72 triangles. No new pass, no new texture but one of 240 x 1. Sky shader: no read more; the flash's 4 rounds of sines only during a flash.

**Tests, after the last merge (20e00da).** `tests/sky_play.gd` 14 shows and the shaders, 0 failed (7 minutes on the full machine, 22 s of processor); `tests/run.gd` 268 checks, 0 failed; `all_scripts.sh` 176, 0 do not load. In the app itself on the road graph, without built city, BEFORE the last two merges: 40 s each, 3 flashes in a storm, up to 45 fireworks at once on 4 July. `sky_play.gd -- --endurance --world=miami --world-root=<empty folder> --step=0.0333 --time=... --weather=...` repeats it.
**Found by them.** The flash stayed in the sky shader for ever after a storm (its sines ran on); the second private display of a day never began.

**Seen as pictures** (software renderer, far skyline, sea, a plain road; not the city): fireworks of 4 July, a stroke over the bay, the rainbow. The stroke is a little whiter since.
**NOT seen**: drone show, heat lightning, the moon's face, planets, fans of light, trails behind clouds (seen once in FRONT of them, then changed), wedding fireworks, aircraft from near, fireworks in windows. The drawing queue did not reach them. **NOT checked**: Mac time, Metal, sound by ear, the built city, the app after the last two merges, `events_play.gd` after my change to it.
**Still fake.** The foot of a stroke does not light the ground round it; its sparkle on the water is grainy. Fireworks smoke is a few soft sprites. Flashes light all sides without shadow.
**Files of others.** `sky.gdshader` (flash, face of the moon), `cast.gd` (3 lines), `events.gd` (1), `sound.gd` (2), `core/lab.gd` (weather `storm`), `run.gd`, `events_play.gd` (1).
**With events.** Merged; their shows keep their distance in mine too. Their test skips `fireworks_bay`, `new_year_fireworks`, `heat_lightning`, `partial_rainbow`: they are drawn by heavens.gd, which needs the real light; `sky_play.gd` plays them. How the scheduler starts them is thereby tested by nobody.
**Off.** `--no-skyshow`.
**Pictures.** `Handoff/renders/skyshow`.
