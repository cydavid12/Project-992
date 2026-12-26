# skyshow: hand-in (branch fin/skyshow)
READY PENDING

**First of all.** `Runtime/cast/godot/actor.gd` on main did not parse (stray indented line): people, events and sky did not start in the app at all. Repaired; `tests/run.gd` now loads every script of the cast.

**Plays by itself in Miami, by clock and weather (`cast/godot/heavens.gd`, `sky_plan.gd`; cast.gd calls it once a frame)**
- Thunderstorm: channel with branches or inside the cloud, lights cloud, street, bay; thunder by distance (343 m/s, `due()`, read by `sound.gd`). A warm cloudburst has a few strokes too. Never more than three bright moments a second.
- Heat lightning far out over the sea or the Everglades, about 100 evenings from May to October, no sound.
- Fireworks: 4 July 21:00 (20 min, four places) and New Year 00:00 (15 min, three places), the town's own rockets on those nights, smoke, light on the street, in the night mirror of the bay. A wedding or a game: one minute, whenever the events ask for `fireworks`.
- Double rainbow opposite the sun after a shower (angles and colours computed from drops of water).
- Moon with its place, phase and dark seas; stars; Venus, Mars, Jupiter, Saturn in their places; fans of light on some evenings.
- Airliners of the real runways by wind direction with lights; trails of high aircraft in winter evenings, behind the clouds. Drone show (300 drones, five own figures) when the events ask for it.
- Not mine: helicopters, seaplanes, airship and the days of drone shows and weddings come from job events.

**Cost, counted.** Nothing running: 0 draw calls, about 0.08 ms on one core here. Aircraft in view: 2 calls, 1,340 triangles at most. Storm: 1 call, about 2,000 triangles and one lamp without shadow, only while it flashes. Fireworks finale: 4 to 6 calls, 26,400 triangles, no particles of the engine; the mirror of the bay is asked for at each opening (at most twice as often as usual). Rainbow 1 call; far storm 1 call; trails 1 call, 72 triangles. No new pass, no new texture but one of 240 x 1. Sky shader: no read more; the flash's 4 rounds of sines only during a flash.

**Tests.** `tests/sky_play.gd` 14 shows, 0 failed (starts, stands where it should, ends, leaves nothing); the same script with `--world=miami` runs them in the app on the real drive. `tests/run.gd` 264 checks, 0 failed.
**Found by them.** The flash stayed in the sky shader for ever after a storm (its sines ran on); the second private display of a day never began.

**Not checked.** Mac: time, Metal, sound by ear. The built city (pictures are far skyline, sea and a plain road, software renderer). Drives shown for hours.
**Still fake.** The foot of a stroke does not light the ground round it; its sparkle on the water is grainy. Fireworks smoke is a few soft sprites. Flashes light all sides without shadow.
**Files of others.** `sky.gdshader` (flash, face of the moon), `cast.gd` (3 lines), `events.gd` (1), `actor.gd` (repair), `sound.gd` (2), `core/lab.gd` (weather `storm`), `run.gd`.
**For the merge with events.** Their `skyshow.gd` line with `c.look` is already in mine: take my file. Their test uses a paper rig, there my shows stay dark: give it a real `SkyRig` or leave out `fireworks_bay`, `heat_lightning`, `partial_rainbow` (they are in `sky_play.gd`).
**Off.** `--no-skyshow`.
**Pictures.** `Handoff/renders/skyshow`.
