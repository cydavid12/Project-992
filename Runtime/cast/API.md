# Cast (track rt/cast): people, parked cars, special moments, moving things
Everything of the earlier Blender libraries, live; the people are a free avatar library. Exported once, played by one node.

## Install
`Runtime/cast/install.sh miami` (any built place; first run about 15 min). Assets: `cache/runtime/cast` -> `Runtime/app/cast/assets` (about 0.4 GB). `cache/worlds/<slug>/cast.p9ca` holds the place's pavements, doors, benches, parking bays, open water and roof edges: it must ship beside `world.json`.

## In the app: one line
```gdscript
var cast := Cast.new(); cast.main = self; add_child(cast)      # at the end of main._ready(), only if ResourceLoader.exists("res://cast/cast.gd")
```
Its `_process` runs after main's. It reads `main.director` (`ego traffic people events movers route_ahead`, `core.graph`), `origin`, `cam`, `tiles.source`, `rig`/`_clock()`, `weather_fixed`, `preset_name`, `place`, `elapsed`. It never moves the Porsche or the traffic. `cast.people.density`, `cast.parked.fill` thin things out; presets do it by themselves.
**Traffic reacts** through `director.guests(list)` (optional; format in `events.gd`, `guests`). Without it, scenes that block our lane are not played.

## What there is
| Part | File | How |
|---|---|---|
| people | `people.gd`, `crowd.gd` | 41 avatars and 2 dogs (Rocketbox, MIT; `export/folk*.py`), 16 outfits each (top, trousers or shorts, long or short sleeves, tone of skin, hair), recorded walks and idles with pinned feet, 4 levels (7400, 2700, 900, 260 triangles); near: one MultiMesh per body, beyond 24 m ONE for everybody. Walkers, couples, families, groups that talk, benches, phones, cups, bags, dogs on a lead, umbrellas; number by hour, shops and rain. Nobody appears in view. `add(... key ...)`: always give a key, or the picture smears |
| parked cars | `parked.gd` | rt/vehicle's traffic scenes in the painted bays |
| actors | `actor.gd` | any recorded thing: `open(name)`, `at(seconds)`; matrices per piece, positions per point for bending bodies |
| moments | `events.gd` | table `SCENES`: every id of `director/events.json`, how it looks, where it may stand. `played`, `missed` (with the reason); group `event_player`, `showing()` = `[{id, t0}]` really in the picture |
| sky | `skyshow.gd`, `fx.gd` | fireworks, drone show, beams, meteors, rocket, lightning; smoke, spray, lights |
| movers | `movers.gd` | the director's trains, boats, aircraft, flocks |

**Nobody in a wall.** `places.py` plans on the map, then `ways.py` lays every line, standing place, bench and stage through the real triangles of the built city (`walls.py`) and leaves out what does not fit. At run time `people.gd` never leaves the free strip of a line (`_at`), goes from line to line only by steps that were tried (`link`), and `foot(p)` answers for shows and crossings where a body can stand and how high. Run `places.py` (or only `python3 Runtime/cast/export/ways.py miami` on a file that has not been through it) after every new build of tiles, fronts or plants. Test: `python3 Runtime/app/tests/walls.py`.

A new actor: one line in `export/actors.py` (`capture.py` plays the library's own `pose(frame)` and records it), run install, one line in `SCENES`.

## Test
`godot --headless --path Runtime/app -s tests/crowd.gd`: rows, jumps, families, shadows.
`Runtime/app/tools/play.sh res://cast/run.tscn 640x384 -- --world=miami --at=2850,-550 --time=16:00 --frames=30 --step=0.2 --shot=/abs/a.png --event=supercar_pass:60 --cast-stats` (`--event=all` with `--headless`: every scene at once, prints what played and why others did not).
Close look: `res://cast/view.tscn -- --out=/abs/a.png --people=summer` or `--sheet=dragon:9:90:5:5:1.4:-60,...`.

## Where and when events play
`spots/<place>.json`: stretches of the set path by kind: `lane` traffic towards us, `two` two such lanes, `road` a lane beside ours, `spin` 96 m as straight as a ruler with one, `cross`, `tall` houses of 16 m on both sides, `sea`, `water`, `wreck` room for an accident of other cars, and the kinds of street (`ocean`, `collins`, `wynwood`, `avenue`, `brickell_side`, `causeway`, `town`). It carries the number of the drive it was made for. `tools/plug_in.sh` makes it anew when the drive has changed; by hand: `tests/events_play.gd -- --scan=<file>` (10 s). With a file of another drive every scene looks for its place by itself.
`NEEDS` in `events.gd` says which kind of place a scene wants, `WHERE` which kind of street; no kilometres anywhere. The scheduler asks `can` before it announces; an announced event waits 40 to 130 s for its place (an accident five minutes), otherwise it goes back with the reason in `missed`.
Tests: `tests/events_play.gd` each one by hand, `tests/events_lap.gd` whole laps as they come by themselves, `director/tests/events_rate.gd` how often, `tests/crash_city.gd` accidents, `tests/pairs.gd` people who stand in each other.
Crashes report the real position and angle of each wreck to `director.guests()`; people and parked cars keep out of the area. `--headless --trial=<id>:<seconds> --from=<metre> --seed=N` measures the smallest gap to the Porsche.
`--reel=<id>:<distance>@<seconds>,... --from=<metre>` photographs scenes; the time between is simulated without drawing. On this renderer the app needs 9 to 14 GB: add swap, one run at a time.

## State, 25 December 08:20 UTC (software rasteriser; Miami and Manhattan tiles; never on a Mac)
**Gap to the Porsche** in the trials after the last correction of the staging: 1.8 m or more to every wreck in the last batch (10 scenes started of 12); the parade 1.3 m. Earlier versions overlapped on a slight bend; such stretches are now refused. Hard braking (5 to 9.5 m/s2) appears only in the last metre before a standstill.
**Seen and good:** supercar pass and convoy, convertible, spin at the barrier, two cars touching, shed load, lemon truck, recovery truck, cab gridlock, acrobat (New York), pigeons, fireworks, light strings, searchlight, helicopter, airship and balloons (Miami), people, cyclists (viewer only), hologram fish and drone show (Ocean Drive at night).
**Runs, but does not read in the picture yet:** airboat, flamingos and seaplane until their actors are installed (recipes only; this tree has no `cast/assets`), villain chase, steam in New York, seated figure, caped partner. Dolphins leap and a speedboat throws spray (`events.gd`) so a 2.6 m wall does not hide them once the actor exists.
**Constant Miami life** (`miami.gd`, procedural boxes, no textures): gulls, pelicans, dolphins, speedboats, a skiff, a far storm bolt, an approach, scooters, joggers, a police stop, a performer, flamingos, beach shade. `const ON := false` removes that layer only. The scheduler, neon, the leap and the plume stay.
**Neon:** no longer off. Roof-ledge tubes when the fronts are loaded; otherwise 16 unshaded signs along the street, dimmed, never a strobe. Night only, Ocean Drive kilometres.
**Not judged:** all scenes of the other eight places; they need those places. `wind_lifted_fall` and `upward_fall` need a waterfall marked in `SPOTS`.

## Resume here
1. `Runtime/cast/install.sh <built places>` (captures are cached), then `run.tscn -- --scan=...` for every place whose path or world changed: `spots/` of Miami and New York belong to the world of 25 December, 08:30 UTC.
2. Next in order: the roof edges of rt/facades' hotels for the neon wave; dolphins and boats again once the causeway walls are low; edge light on the seated figure and the caped partner (built, not looked at); villain chase; flags and litter in a picture; then the other eight places.
3. Never seen moving: watch each kind as a sequence before calling it proven.
