# Places: Tokyo and Dubai (rt/place-tokyo-dubai)
`Runtime/worldgen/build.sh tokyo first` (likewise `dubai`). District files: `Runtime/worldgen/districts/<slug>.json`.

**Hooks this branch added to the factory** (without a hook file or district key the common rules apply; Miami was not rebuilt to prove that)
- `places/<slug>/`: `importer.py run(D)`; `style.py` STYLES (`like` = common style it follows), `classify`, `dress` (True = wall done), `crown`; `marks.py extra`; `extra.py tile(G, K, mesh, box, lod)`, `props(G, K, PR)`; `textures.json`, `textures.py draw(out)`; `materials.json` {materials, change}; `shaders/`.
- District keys: `traffic_side`, `rules`, `marks`, `species`, `rest_class`, `ballast`, `rural_kinds`, `commercial_zones`, `front_reach`, `use_floors`, `carved: fronts`, `batch_floors`, `utc`.
- `survey` {road, walk, island} in place.json: official kerb lines replace the ones derived from lane counts (`wg_net.survey`).

**To reconcile first:** rt/place-new-york (4f84e6d and later) builds the same hooks under other names: `geodata.py`, `extra.roadbed`, `rest`, `style.classify -> (family, key)`, `finish`, `roof`, `tile`, another `materials.json` format. New York keeps those; this branch keeps `rules`, `marks`, `traffic_side`. Move ours to theirs when merging.

**State, 25 December 04:42 UTC**
- Tokyo: first build seen once (`Handoff/renders/runtime/tokyo_first.jpg`, tile viewer, software rasteriser). After that: PLATEAU kerbs and median (seen only as a plan drawing), larger windows, fuller sign stacks, fences, brighter asphalt, plants plugged in. That rebuild has not been looked at.
- Dubai: data, road graph, district, style, metro viaduct, highway lamps and barriers written; never built or looked at. Ground is assumed flat at 4 m; canal width and bridge ramps are estimates.
- Not tried in either city: director, Porsche, traffic, dusk, night, rain.

**Next:** look at Tokyo again by day and night; Yunika corner with its screens (round house near -640, 165); clipped hedge on the median; bicycles; darker fronts. Then Dubai's first picture, gantries with Arabic above English, haze.
**Traps:** PLATEAU writes 9999 for unknown floors. Pass negative tile ranges as `--only=-6,-3,0,0`. `signal_mast_jp` now reaches to the reader's right; its walk lamp and button were not checked.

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
