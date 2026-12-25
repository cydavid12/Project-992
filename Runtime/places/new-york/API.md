# New York on the shared factory (rt/place-new-york)
`Runtime/worldgen/build.sh new-york first` (Times Square, tiles -2,-3 to 0,1). Status: **data, network, style rules and landmarks run in Python; no tile packed, no picture taken yet.**
| File | Does |
|---|---|
| `geodata.py` | city data to `cache/geo/wg-new-york` (1 min): 51,714 building volumes, 8,425 surveyed roadbed polygons, 61,598 trees, 10,598 hydrants, route |
| `style.py` | look by building class, year, height; cornices, fire escapes, window units, sheds, water tanks; screens, red steps, ball |
| `materials.json`, `shaders/`, `screens.py` | brick, stone, moving screens (32 own adverts), shop names |
Estimated, not surveyed: which house has which brick, cornice, fire escape or shed; setbacks of 794 towers (`steps: estimated`); screen sizes.

## Hooks added to the factory (Miami should be unchanged: NOT yet checked)
`places/<slug>/geodata.py run(D)`; `style.py` (see `own()` in wg_buildings.py); `materials.json`; place.json `extra.roadbed`; district keys `real_openings_to`, `rest`, `pavement`, `promenades`, `utc`. The streets track's `worldgen.patch` is applied here.

## Next
1. Run build.sh, first picture, three worst faults to the coordinator. 2. Compare Miami's tiles before and after the hooks. 3. ASSETS.csv rows (NYC Open Data, USGS, red_brick_03, large_sandstone_blocks_01, fonts).
4. `wg_state` takes 67 s because all 51,000 volumes are prepared: limit to the detail box plus the skyline. 5. Director graph `new-york` against the new network.json. 6. Trees and hydrants from `extra`, signals; dark patched asphalt, steam. 7. Detail box along the route, chapter by chapter.
