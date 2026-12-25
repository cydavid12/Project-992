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

**Not checked:** sign names against a company register; most of the corner house; tile budgets (many of the 28 tiles are over).

**State, 25 December 08:20 UTC (paused by the coordinator):** `Handoff/renders/runtime/tokyo_shinjuku_2000_rain_2560.jpg` (real app, 2560x1440, ultra, scale 1, 48 frames, 27 minutes on the software rasteriser). Command: `play.sh 2560x1440 -- --world=tokyo --at=-307,-101 --time=2026-11-14T20:00 --weather=rain --preset=ultra --scale=1 --frames=48 --step=0.02 --shot=...`
**Next, worst first:** white signs still burn out; windows and curtains are flat beige panes, ground-floor glass shows blank panels instead of rooms; the same fascia stands twice on one front; hardly any traffic; people wear summer clothes in November; bus shelter poster in Latin letters; fence modules have one leg. Then on along the path, then Dubai.
**Shared fixes made here:** `people.gdshader` wrote SSS_STRENGTH (0), which made the engine blur signs, windows and plate over the whole picture; `light_rig.gd` see above.
