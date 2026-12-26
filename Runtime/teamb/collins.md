# collins: 41st Street, Indian Creek Drive, Collins Avenue (km 24.3 to 29.7)
READY 0d3e363 (second step: far levels; origin/main with grime and wynwood merged). Needs a city build: `Runtime/facades/replace_miami.json` changed, so all tiles there and downtown change. NOT seen in the finished city.
## FIRST: a crash of the city build is fixed here
`places/tower.py: cheek()` on origin/main stops `build.py miami` with the real map (downtown office with one storey), and `build.sh` stops with it. With this branch the full facade build passes (349 pieces, 5.5 min).
## Changes
- 252 more real houses leave the plain boxes: 140 beside the drive in the Mid-Beach kit (`fx/coast.py`, `places/collins.py`, begun in the unreviewed fin/collins, reviewed and carried on), the rows behind in fin/fronts' tower kit with two new kinds (low flats with eyebrows and balcony stacks; resort slabs with ribbon windows, ledges, stone end walls). Real outlines and heights.
- Shops now have frames, pierced block screens, metal blades, sign towers with upright letters, stepped parapets; flats have eyebrows round corners, fins, motel walks, hedges; hotels have ribbons or balconies, porte-cocheres, planters. Curved fronts are one side (the long hotel at km 28.2).
- Neighbours never share colour and kind of front (tested). By day curtains now show behind the panes (all windows of the hotel kit, stronger behind balconies), walls behind balconies are lighter. Shop names are invented; no two shops share a name and trade.
- Towers that the map and the scan both held stood inside each other: built once.
- The old `_collins` slabs with coloured pylons and the strip of awnings remain only where neither kit takes a house.
## Cost (counted, no times; only software rendering here)
Triangles of all houses of a kit, levels 0 to 3 (0 to 170, 620, 1500 m, beyond); boxes = the same houses as the city's plain ones:
| | new | boxes |
|---|---|---|
| Mid-Beach, 393 volumes | 776,000 / 71,000 / 46,000 / 38,000, small parts to 85 m 550,000 | 931,000 / 171,000 / 87,000 / 47,000 |
| Downtown and Brickell, 466 houses | 900,000 / 233,000 / 73,000 / 61,000 (before 901,000 / 901,000 / 155,000 / 60,000) | 2,147,000 / 430,000 / 272,000 / 66,000 |
| Hotels of Ocean Drive and lower Collins | 711,000 / 160,000 / 700 / 700, small parts 700,000 (before 711,000 / 659,000 / 280,000 / 124,000) | 281,000 / 16,000 / 9,000 / 9,000 |
| all three | 2,387,000 / 464,000 / 120,000 / 99,000 | 3,359,000 / 617,000 / 368,000 / 122,000 |
- In view (62 degrees wide, house kits only, levels by the tile's distance): km 28.2 160,000 (boxes 196,000), km 11.8 138,000 (boxes 460,000).
- From 170 m reveals, ledges, rails, dividers and shop windows are worked out by `tower_face` on one flat sheet a side; geometry stays for the outline, set-backs, balconies deeper than 1 m (one slab with its rail), canopies, crowns, sign towers and roof machines; from 1500 m the bare volume.
- Draw calls: rows behind and all of downtown are one mesh a tile and material (587 houses in 135 pieces). Beside the drive one mesh a house. Bench view km 28.2 before this step: 807 draws.
- Texture reads: wall `coast` 2 far, 5 near (stucco 12); shop glass 1; painted walls 1 to 2 and the row in the vertex step. The far ledge adds two short sums, no read.
## Tests
- `Runtime/facades/bench/test_collins.py`: 0 failed. App `tests/run.gd` (after the merge): 227 checks, 0 failed. Full `build.py miami` on the real map: no error. All 466 downtown houses, 4 levels: 0 bad.
## Pictures
`Handoff/renders/collins/before_after_km28_km26.jpg`: left the Mac (round 3), right real tiles of this stretch on this machine, software, 1152x648. Plants, cars, people and the tiles east of x 3840 are missing there.
`level0_level1.jpg`: left level 0, right level 1 of the same houses at km 28.2 and 11.8, both at 60 to 600 m, so nearer than the real change at 170 m. Differences left: on Mid-Beach balcony hotels the light slab edges and dividers are fainter, shop fronts lose their coloured foot, garage louvres become a plain wall. Downtown nearly the same.
## NOT checked
Levels 2 and 3 in a picture at their real distance, hotels of Ocean Drive at levels 1 to 3 (now a painted box from 620 m), the change in motion, Metal, frame time, night, rain, shimmer in motion, the merged downtown mesh in a picture, km 24.3 to 25.3 and 29 to 29.7 (geometry preview only at 25.75, 26.05, 27.0, 27.6, 28.65, 29.05).
## Still looks fake
Long hotels repeat one bay; no real shop interiors.
## Lines in others' files
`places/tower.py` (crash), `places/miami.py` auto(), `build.py` (`also`, `--list`, local outline), `godot/pack.gd` (3 materials), `fx/street.py` (font weight), `bench/preview.py`, `API.md`.
## Switch off
`places/miami.py auto()`: `mid = {}` brings the city houses back; drop `collins.grouped(...)` round `_downtown` for single downtown houses. Then build again.
