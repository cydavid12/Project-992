# Cast (track rt/cast): people, parked cars, special moments, moving things
Everything of the earlier Blender libraries, live. Exported once, played by one node.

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
| people | `people.gd`, `crowd.gd` | 24 bodies per season (summer, autumn, winter by temperature), 16 sets of colours, 21 clips, 4 levels (9000, 3100, 900, 260 triangles), one MultiMesh per body and level, bone table in the shader. Walkers, couples, groups at doors, benches, crossings of the director, umbrellas in rain; number by hour, shops and rain. Nobody appears in view |
| parked cars | `parked.gd` | rt/vehicle's traffic scenes in the painted bays |
| actors | `actor.gd` | any recorded thing: `open(name)`, `at(seconds)`; matrices per piece, positions per point for bending bodies |
| moments | `events.gd` | table `SCENES`: every id of `director/events.json`, how it looks, where it may stand. `played`, `missed` (with the reason); group `event_player`, `showing()` = `[{id, t0}]` really in the picture |
| sky | `skyshow.gd`, `fx.gd` | fireworks, drone show, beams, meteors, rocket, lightning; smoke, spray, lights |
| movers | `movers.gd` | the director's trains, boats, aircraft, flocks |

A new actor: one line in `export/actors.py` (`capture.py` plays the library's own `pose(frame)` and records it), run install, one line in `SCENES`.

## Test
`Runtime/app/tools/play.sh res://cast/run.tscn 640x384 -- --world=miami --at=2850,-550 --time=16:00 --frames=30 --step=0.2 --shot=/abs/a.png --event=supercar_pass:60 --cast-stats` (`--event=all` with `--headless`: every scene at once, prints what played and why others did not).
Close look: `res://cast/view.tscn -- --out=/abs/a.png --people=summer` or `--sheet=dragon:9:90:5:5:1.4:-60,...`.

## State, 25 December 05:30 UTC (software rasteriser only, Miami only)
132 announced ids. **Seen in the Miami street:** supercar pass and convoy, convertible alongside, recovery truck with police and cones, helicopter, airship, balloons, bird flock, steam, roof-edge figure, fireworks, holiday light strings, searchlight.
**Start and run without errors, not judged by eye:** all other rows of `SCENES`, among them every scene of the other nine places; the crash scenes ran, but the contact itself was never caught in a picture.
**Off:** drone show and hologram fish (nothing visible), villain chase (dark blob). **Wait for `director.guests()`:** supercar spin, ticker parade. **Never found a place in Miami:** acrobat and both gliders (need tall houses on both sides); dolphins (no water near enough at the test spots).
**No scene:** elevated_sparks cab_gridlock_parts neon_flicker drift_coupe_idles drift_meet airboat neon_wave gondola ice_climbers alpenglow ibex aurora_surge aurora_corona wind_lifted_fall running_horses glacier_calves forest_pulse whale_cloud upward_fall.
Not built from the ambient library yet: flags, litter, awnings, laundry, insects. Cyclists (`people_ride.py`) are not exported.
