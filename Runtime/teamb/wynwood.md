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
