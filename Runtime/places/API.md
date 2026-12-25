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

# New York (rt/place-new-york): resume note, 25 December 08:05 UTC, PAUSED until the coordinator wakes it
**Built:** 535 tiles, Times Square and side streets in full detail, rest skyline; trees from the city's survey, scanned bag heaps, parked cars, people, screens, shop fronts. Files and hooks: `new-york/API.md`.
**Rebuild from an empty container (about 1 hour), in this order; check each step's own exit code, a failed step can leave the next one waiting for ever:**
1. Plants: `Runtime/nature/API.md` (species for the bake: plane,locust,ginkgo,zelkova; the `--import` line is needed). 2. Scans: `Runtime/scans/setup.sh`, `find.py index`, `build.py make` with the ids in `streets/scans_use.json`. 3. `Runtime/cast/install.sh`.
4. `GODOT=gdr Runtime/streets/prepare.sh raw 1024`, `python3 Runtime/streets/scans.py`, `Runtime/app/tools/plug_in.sh`. 5. `Runtime/worldgen/build.sh new-york all` (9 min). 6. `Runtime/director/build_all.sh new-york-core`, `Runtime/cast/install.sh new-york`, `plug_in.sh`.
7. `cp cache/director/new-york-core.p9g cache/worlds/new-york/director.p9g` (and `.ambient.json`): the app looks for the graph under the place's name; without it the stand-in director puts the car under the city.
**Pictures:** 14 GB of memory with the software renderer, so add swap first. `play.sh 2560x1440 -- --world=new-york --seed=23 --warm=65.5 --time=2026-06-21T13:30 --weather=clear --preset=ultra --upscaler=fsr2 --scale=1 --shot=...` = West 42nd Street beside Bryant Park behind two cabs. `--warm` is new.
**Open faults:**
- The set path (`director/paths/new-york.json`) needs the full New York graph; only the core graph is installed, so the car picks its own way. Build the full graph and extend `detail_box` along the path, in driving order.
- City check: 22 of 4,542 houses overlap (13 before the last rebuild), 9 tiles over budget, 4 objects inside a house.
- Traffic, simulated without drawing (40 drives of 10 minutes round Times Square, 13:30): 1.5 cars ahead within 55 m on average, a cab in view 30 % of the time. Thin for Midtown at midday (rt/director: `DENSITY`).
- One drive showed the Porsche waiting with its nose over the crossing, past the stop line (seed 27, second 113).
- Canyon shade is very dark by day; night not looked at since the last rt/light merge. Dusk and wet night never captured. No comparison with photographs since the rebuild.
- Crossing paint is worn in hard black blotches; steam, posters and bag heaps not yet confirmed in a picture.
- Miami has NOT been rebuilt with the present shared factory code of this branch: do that before merging it.

**Not checked:** sign names against a company register; most of the corner house; tile budgets (many of the 28 tiles are over).

**State, 25 December 08:20 UTC (paused by the coordinator):** `Handoff/renders/runtime/tokyo_shinjuku_2000_rain_2560.jpg` (real app, 2560x1440, ultra, scale 1, 48 frames, 27 minutes on the software rasteriser). Command: `play.sh 2560x1440 -- --world=tokyo --at=-307,-101 --time=2026-11-14T20:00 --weather=rain --preset=ultra --scale=1 --frames=48 --step=0.02 --shot=...`
**Next, worst first:** white signs still burn out; windows and curtains are flat beige panes, ground-floor glass shows blank panels instead of rooms; the same fascia stands twice on one front; hardly any traffic; people wear summer clothes in November; bus shelter poster in Latin letters; fence modules have one leg. Then on along the path, then Dubai.
**Shared fixes made here:** `people.gdshader` wrote SSS_STRENGTH (0), which made the engine blur signs, windows and plate over the whole picture; `light_rig.gd` see above.
