# Tokyo and Dubai on the shared factory (rt/place-tokyo-dubai)
`Runtime/worldgen/build.sh tokyo first` (28 tiles: Yasukuni-dori to Nishi-Shinjuku, about 1.5 of the path's 31 km), then `Runtime/director/build_all.sh tokyo`, `Runtime/cast/install.sh tokyo`, `Runtime/app/tools/plug_in.sh`. Run them one after another: together they need more than 16 GB.
| File in `places/tokyo/` | Does |
|---|---|
| `geodata.py` | PLATEAU buildings, surveyed carriageway (`extra.roadbed`), planted islands (`extra.islands`), GSI terrain, OpenStreetMap |
| `style.py` | tiled fronts, sign stacks, shops, side walls, corner house with screens, trees, median hedge |
| `extra.py` | railway bridges, walkways, cables |
| `marks.py` | stop letters, speed numbers, diamonds |
| `textures.py`, `materials.json`, `shaders/`, `light.json` | signs in invented names (8192 px atlas), rooms 36 nits, signs 120 to 400 nits |

`places/dubai/` has the same parts (viaduct, highway lamps, barriers); moved to these hooks but never built or looked at since.

**District keys added:** `traffic_side`, `rules`, `marks`, `rural_kinds`, `rural_edge`, `commercial_zones`, `use_floors`, `ballast`; `materials.json: change` alters common materials. Hooks: `marks.py extra()`, `style.props()`. Miami's first stretch: 183 tile files byte-identical to main when compared at e525962; not repeated after later edits.

**Traps**
- PLATEAU writes 9999 for unknown floors.
- The committed Tokyo path does not fit a graph rebuilt on our lanes: run build_all.sh; do not commit the result (rt/director owns it).
- `view.gd` shows signs and paint black; judge in the app only.
- Lamps, signs and windows went out in rain because the rig took the city's glow for daylight: fixed in `light_rig.gd` (`natural`), checked in Tokyo only.
- A 2560x1440 picture needs swap space on a 16 GB machine.

# New York (rt/place-new-york): resume note, 25 December, after the full-size picture, PAUSED until the coordinator wakes it
**Built:** 535 tiles, Times Square and side streets in full detail, rest skyline; trees from the city's survey, scanned bag heaps, parked cars, people, screens, shop fronts. Files and hooks: `new-york/API.md`.
**Rebuild from an empty container (about 1 hour), in this order; check each step's own exit code, a failed step can leave the next one waiting for ever:**
1. Plants: `Runtime/nature/API.md` (species for the bake: plane,locust,ginkgo,zelkova; the `--import` line is needed). 2. Scans: `Runtime/scans/setup.sh`, `find.py index`, `build.py make` with the ids in `streets/scans_use.json`. 3. `Runtime/cast/install.sh`.
4. `GODOT=gdr Runtime/streets/prepare.sh raw 1024`, `python3 Runtime/streets/scans.py`, `Runtime/app/tools/plug_in.sh`. 5. `Runtime/worldgen/build.sh new-york all` (9 min). 6. `Runtime/director/build_all.sh new-york-core`, `Runtime/cast/install.sh new-york`, `plug_in.sh`.
7. `cp cache/director/new-york-core.p9g cache/worlds/new-york/director.p9g` (and `.ambient.json`): the app looks for the graph under the place's name; without it the stand-in director puts the car under the city.
**Rebuilt city:** if the road or facade materials changed, `build.sh` alone does not pack them again: run `godot/pack.gd` with `--mats` afterwards.
**Picture handed in:** `Handoff/renders/new-york-live/05_west_42nd_bryant_park_2560.jpg` = West 42nd Street at Bryant Park, looking west, 21 June 13:30, clear. Real app, 2560x1440, ultra, scale 1, 48 frames, software renderer, light level `test` (default of `play.sh`), 21 minutes. Needs swap on a 16 GB machine.
`Runtime/app/tools/play.sh 2560x1440 -- --world=new-york --seed=3 --warm=113.6 --time=2026-06-21T13:30 --weather=clear --preset=ultra --upscaler=fsr2 --scale=1 --frames=48 --shot=...` (`--warm` drives that many seconds before the first frame; the moment shifts whenever the director or the graph changes). The program may hang after "P992 shot": stop it then. With only 24 frames the shade can stay pitch black, because the street probes are still fading in: use 48.
**New York exposure:** `light.json: day_lift` 1.3 stops, by day only (`app_rig.gd`); judged at 13:30 only.
**Open faults, worst first:**
- Bryant Park is not recognisable from the park side: an open lawn and a brick hut with blinds stand where the stone balustrade, terrace and library belong.
- The Porsche overshoots the turn into 42nd Street by about 24 degrees and swings back; in the picture it sits on the double yellow line (rt/director). Cabs drive without anybody inside. The Porsche's mirrors are drawn as hollow outlines (rt/vehicle).
- A car close behind the Porsche can stand inside the camera and fill the picture (seed 8, second 410): the camera has no rule for it (rt/runtime, rt/director).
- Traffic is thin for Midtown at midday: 1.4 cars ahead within 55 m and a cab in view 25 % of the time (24 simulated drives of 10 minutes; `DENSITY`, rt/director).
- The set path (`director/paths/new-york.json`) needs the full New York graph; only the core graph is installed, so the car picks its own way and logs "belongs to another road graph". Build the full graph and extend `detail_box` along the path, in driving order.
- City check: 6 overlapping houses, 9 tiles over budget, 4 objects in a house, 4 storey heights, 2 steep roads, 2 road ends, and the bus terminal ramp only 1.72 m above Dyer Avenue.
- One drive showed the Porsche waiting past the stop line (older graph). Crossing paint is worn in hard dark blotches. Road is pale, near concrete.
- Dusk, night and rain not looked at since the light merges; steam, posters and bag heaps not judged at full size; no comparison with photographs.
- Miami has NOT been rebuilt with the shared factory code of this branch: do that before merging it.
