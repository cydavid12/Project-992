# New York on the shared factory (rt/place-new-york)
`Runtime/worldgen/build.sh new-york first` (Times Square, tiles -2,-3 to 0,1); `all` adds the rest of the detail box and the skyline (about 6 minutes). Status: **Times Square and its side streets at full detail plus the skyline; the Porsche drives there in the real app.** Pictures in `Handoff/renders/new-york-live/`, all from a software rasteriser. Pictures: `shots.py out.json`, then `worldgen/godot/view.gd`.
| File | Does |
|---|---|
| `geodata.py` | city data to `cache/geo/wg-new-york` (1 min): 51,714 building volumes, 8,425 surveyed roadbed polygons, 61,598 trees, 10,598 hydrants, route |
| `style.py` | look by building class, year, height; cornices, fire escapes, window units, sheds, water tanks; screens, red steps, ball |
| `materials.json`, `shaders/`, `screens.py` | brick, stone, moving screens (32 own adverts), shop names |
Estimated, not surveyed: which house has which brick, cornice, fire escape or shed; setbacks of 794 towers (`steps: estimated`); screen sizes.

## Hooks added to the factory (Miami's first stretch compared file by file with main: only lane paint differs, through the streets track's own patch; it packs without errors)
`places/<slug>/geodata.py run(D)`; `style.py` (see `own()` in wg_buildings.py); `materials.json`; place.json `extra.roadbed`; district keys `real_openings_to`, `rest`, `pavement`, `promenades`, `utc`. The streets track's `worldgen.patch` is applied here.

## Next (one set path: route_real.json, in driving order from Times Square, side streets one block deep, the rest skyline)
1. Dirt and light: patched asphalt with steel plates, steam, gutter grit; screens should light the street; exposure in canyons (view.gd `ev` 1.6 is a stand-in); nights are far too dark (window and sign glow is still 1 to 2 nits under physical light, lamps give no pools).
2. South along Seventh Avenue (`garment`, `village`), then `soho`, `canyon`: extend `detail_box` and the director area `new-york-core`; the path file belongs in `Runtime/director/paths/new-york.json`.
3. 13 tiles over the memory or triangle budget; 121 m2 of open ground left; two raised corners.
4. The front kit of rt/facades fits only 10 of 76 street-front volumes here (steps, towers), so its ideas went into `style.py`: `storefront`, `piers`, `escape`, `cornice`. Use the kit itself for single landmarks.

Pictures: `python3 shots.py out.json [view ...] [--time=] [--wet]`, then `worldgen/godot/view.gd`. Real app: `play.sh -- --world=new-york --seed=5 --time=2026-06-21T13:30 --shot=...` (seed 5 is clear and starts on West 42nd Street).
