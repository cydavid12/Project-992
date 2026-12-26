# fronts: km 2.2 Art Deco houses, downtown and Brickell towers
READY 3006845 (code, with origin/main merged; this file comes after it). For the lead's merge and a city build; not yet seen in the real city.
## Changes
- km 0 to 3.5 (`Runtime/places/miami/beach.py`, begun by fin/deco, reviewed, merged and carried on): the white blocks become stepped Art Deco on the same laser-scan outlines. Bleached pastels, eyebrows and coping round every corner, windows 0.30 m deep instead of 0.17, fluted panels, balconies, stone foot and stone portal, shop fronts with awnings (km 1.56 to 2.7), rails on terraces, caps and louvres on lift rooms, coolers, pipes, pergola. The two houses at km 2.2 are pink and butter.
- New stone surface "keystone": scan Coral Stone Wall (Poly Haven, CC0), row in ASSETS.csv.
- km 8.4 to 14.1 (`Runtime/facades/places/tower.py`, `downtown.py`, shaders `tower_*`): condominiums with deep balconies and glass rails, offices, stone and painted houses, parking decks, stone bases with lobbies and shops, roof machines. Windows, reveals, panes and rooms are worked out in the shader, no repeated picture.
- Found and fixed by looking: with more than about 5,000 kinds of wall some houses lost their windows (16-bit numbers). Now two bytes, texture 64 wide, with a test.
- fin/collins (km 25 to 30) was looked at but NOT taken over: other streets, unreviewed.
## Lines changed in other people's files
`Runtime/facades/build.py` (site hook, rows, keep/paint), `places/miami.py`, `godot/pack.gd` (three materials, rows texture), `Runtime/worldgen/wg_buildings.py` (reveal, faces: 3 lines), `wg_tiles.py`, `build.sh` (keep/paint, from fin/deco), `places/miami/style.py`, `materials.json`.
## Cost
- Beach test street, 16 houses with 25 upper volumes: triangles level 0 216,461 before, 415,221 now; level 1 18,977 / 39,467; level 2 9,597 / 9,557. One more surface a tile.
- Towers, 349 houses round three places: levels 901,011 / 901,011 / 155,185 / 59,753, near parts 42,564. In view at km 10.2 about 180,000 triangles. The old city's figure there was not measured.
- GPU time unknown: only software rendering here.
## Tests
- `Runtime/facades/bench/test_deco.py`: 0 failed. `Runtime/facades/bench/test_towers.py` (after `bench_towers.py 8.8 10.2 11.8`): 136016 corners of walls, 0 wrong.
- App tests: 151 checks, 0 failed.
## Pictures (`Handoff/renders/fronts/`; benches: real outlines, real sky, empty ground)
km02_2_before_after, km02_25_shops, km10_2_day, km11_8_day, km11_8_night. Low houses downtown are invented stand-ins on the bench; towers are real outlines.
## NOT checked
- No built city on this machine: `Runtime/facades/build.py miami` and `pack.gd` have not run with these houses. Build first, then look at km 2.2, 8.8, 10.2, 11.8, 13.4.
- Metal, frame time, shimmer in motion, wet streets, shop rooms and sign names on the beach houses (stand-in textures in the bench), km 13.4. No side-by-side with a real photo was made.
## Still looks fake
Long plain walls between windows on the beach; shop glass is dark by day; some white offices are only bands; far glass a little too blue under a clear sky.
## Note
Before the host rule was clear I probed overpass-api.de, download.geofabrik.de and the Overture bucket; nothing from them is used.
## Switch off
Beach: `beach.classify` returns None. Towers: remove `out.update(_downtown...)` in `places/miami.py auto()`. Then build the city again.
