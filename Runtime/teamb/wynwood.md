# wynwood: km 14 to 21, Wynwood and Midtown (branch fin/wynwood)
READY 7ae0724 (code, origin/main merged; this file comes after it). Needs a full city build: `state.pkl` is made again, because the houses change.

**Better** (real outlines and heights, km 15.4 to 15.9, 16.1 to 16.6 and 17.4 to 19.4 looked at)
- `Runtime/places/miami/wynwood.py`: 340 houses get a kit: warehouse, gallery, workshop, shops with awnings and invented names, metal shed; 11 to 46 m high: new flats with loggias, shop floor, garage and louvres on the sides. Real openings, roller doors, stepped parapets, pipes, meters, lamps, coolers, tags, bills.
- The blank wall at km 18.2 is five murals with doors in it. A wall over 12 m that the drive sees (up to 75 m off) has openings or paint: list over km 14 to 21, 4 exceptions, 3 of them farther than 70 m.
- Murals: nine crude ones replaced by our own new drawings (`mural_hands.py`); none twice within 300 m where there is a choice; lettering is never cut.
- Concrete block, brick, cast panels, patches over old tags; yard fences; wooden poles with cables, km 16.3 to 19.

**Cost, counted** (GPU time not known)
- One wall material for bare and painted: a mural used to lie over a wall (two layers), now it is the wall. Reads of a near pixel: as `wall`, plus one for the picture. Panes: one read more than `pane`.
- Triangles of the five tiles km 17.5 to 18.5, whole tile: level 0 164,282 before, 270,753 now; level 1 52,438 / 103,981; levels 2 and 3 the same. In a picture at km 18.2: 196,000. At km 15.6 level 0 is about 7 % more.
- Surfaces (draw calls if all 72 cells of the five tiles were in view): near 299 before, 394 now; far 218 / 288. About one more for each cell of 64 m in view.

**Tests**: `test_wynwood.py` 2896 checks, 0 failed (areas, holes, pickle, no bare wall); `bench/test_shaders.gd` 104 compiled, 0 failed; `test_deco.py` 0 failed; app tests 227 checks, 0 failed; `check_assets.py` passed.
**White murals**: `pack.gd` now names a shader that does not compile and ends with an error.
**New bench**: `bench/slice.py` builds half a kilometre of the real city in 2 minutes, `slice_view.py` shows it in 10 seconds, `slice.sh` draws it.

**NOT checked**: the full build with this; Metal, frame time, shimmer in motion; rain; km 14 to 15.4, 16.6 to 17.4 and 19.4 to 21 by eye; with trees, people and cars (the pictures have none). Shop rooms in the pictures are stand-ins.
**Still fake**: gallery panes burned out white in the one dusk picture; dimmed to a quarter afterwards, NOT drawn again; pavements in front are clean and empty; flats repeat one white palette; drum housings are plain boxes; side streets keep the old houses.
**Off**: `classify` in `style.py` without `wynwood()`, then build the city.
**Files of others**: `wg_buildings.py` (hooks `facade`, `built`), `wg_state.py`, `wg_tiles.py` (shadow of painted walls), `pack.gd`, `ASSETS.csv`.
Pictures, `Handoff/renders/wynwood/`: km18_2_before_after (above the owner's Mac, below this, software renderer, no plants, people or cars); km18_2_left_after; km17_6_after; one shape preview without materials.

# Second job: no bare walls, km 0 to 3.5 (beach)
READY 026982c (origin/main merged). Works on the kept state (`P992_KEEP_STATE=1`): no house moves. Only `places/miami/beach.py` changes houses.
- `beach.py` compared a list by identity; after `state.pkl` that was never true, so every ledge, portal, coping, balcony and stone foot was missing in real builds (d3a27d5, already in main).
- New: strip windows and ribs on low set-back floors; pavilions of one high storey (the curved house at km 2.22) get tall windows.
- Measure: `Runtime/facades/bench/bare.py [km0 km1] [--kept] [--list 20] [--max 60]`. A bent front counts as one wall. Bare = 6 m or more of a storey without opening or paint, or a storey with less than a quarter of openings; under 1 m wide does not count on walls over 8 m. Beach: 120 m of 7,203 m before the strip windows, 0 after. Houses replaced by Runtime/facades are NOT measured.
- Tests: `test_deco.py` (new: read back from the pickle, no bare wall) 0 failed; `test_wynwood.py` 2896, 0 failed; `test_collins.py` 0 failed; `test_fronts.py` all ok.
- Triangles, tiles 10_2, 10_3, 11_2, 11_3 (km 2.05 to 2.35) level 0 against the city of 11:22, before the tall windows: +5, +0, +0, +2 %.
- NOT checked: Metal, a picture with real materials, the tall windows by eye.

# Third part: the rest of the route
READY 4e713ec (origin/main merged). Houses at km 14 to 21 are classified anew: this part needs a full build, NOT the kept state.
Bare metres of long walls within 90 m of the drive (`bare.py`), only worldgen's houses:
| km | 0-2 | 3 | 4 | 5-6 | 7 | 8-13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21-23 | 24-29 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| before | 120 | 99 | 37 | 0 | 74 | 0 | 137 | 210 | 214 | 209 | 176 | 502 | 30 | 0 | 0 |
| now | 0 | 99 | 37 | 0 | 74 | 0 | 19 | 23 | 40 | 28 | 62 | 20 | 13 | 0 | 0 |
- Km 14 to 21: 1,478 m to 206 m of 12,900 m. Windows in every gap over 5.5 m, bands round curved fronts, wider windows on the flats, sheet sheds only when small. No murals outside km 16.5 to 19.7 any more.
- Fault found: an upper floor on the roof beside it counted as hidden by a rounding error and got no windows (`wg_buildings.py`, one line, whole city).
- Km 3 to 7 are left: two halls with a roller door every 9 m (km 3.9, 4.2), one villa with windows under 1 m (km 7.4).
- Km 8 to 13 and 24 to 29: most houses there come from Runtime/facades (802 replaced) and are NOT measured; only 61 m and 1,451 m of long walls were.
- Triangles against the city of 11:22: levels 0 and 1 at most 12 % more in any tile (counted before the last small change of window rows).
- Tests: `test_wynwood.py` 3340 checks (new: bare walls on the test street), `test_deco.py`, `test_collins.py`, `test_shaders.gd` 108: 0 failed; `test_fronts.py` ok.
- NOT checked: full build, app tests on this commit, Metal, a picture with real materials.
