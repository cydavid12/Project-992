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
