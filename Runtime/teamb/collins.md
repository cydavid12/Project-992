# collins: 41st Street, Indian Creek Drive, Collins Avenue (km 24.3 to 29.7)
READY da8d5e8 (origin/main merged). Needs a city build: `Runtime/facades/replace_miami.json` changed, so all tiles there and downtown change. NOT seen in the finished city.
## FIRST: a crash of the city build is fixed here
`places/tower.py: cheek()` on origin/main stops `build.py miami` with the real map (downtown office with one storey), and `build.sh` stops with it. With this branch the full facade build passes (349 pieces, 5.5 min).
## Changes
- 252 more real houses leave the plain boxes: 140 beside the drive in the Mid-Beach kit (`fx/coast.py`, `places/collins.py`, begun in the unreviewed fin/collins, reviewed and carried on), the rows behind in fin/fronts' tower kit with two new kinds (low flats with eyebrows and balcony stacks; resort slabs with ribbon windows, ledges, stone end walls). Real outlines and heights.
- Shops now have frames, pierced block screens, metal blades, sign towers with upright letters, stepped parapets; flats have eyebrows round corners, fins, motel walks, hedges; hotels have ribbons or balconies, porte-cocheres, planters. Curved fronts are one side (the long hotel at km 28.2).
- Neighbours never share colour and kind of front (tested). Shop names are invented; no two shops share a name and trade.
- Towers that the map and the scan both held stood inside each other: built once.
- The old `_collins` slabs with coloured pylons and the strip of awnings remain only where neither kit takes a house.
## Cost (counted, no times; only software rendering here)
- The 252 houses as city boxes: triangles levels 0 to 3 722,000 / 134,000 / 68,000 / 38,000. New, 275 houses: 729,000 / 534,000 / 305,000 / 247,000, plus 550,000 of near parts, drawn only within 85 m. So level 0 is even, the far levels are HEAVIER.
- Draw calls: rows behind and all of downtown are now one mesh a tile and material (587 houses in 135 pieces). Beside the drive still one mesh a house. Whole bench view km 28.2: 807 draws, 632,000 triangles, balanced (no plants, cars, Porsche).
- Texture reads: wall `coast` 2 far, 5 near (stucco 12); shop glass 1; tower walls 1 to 2.
## Tests
- `Runtime/facades/bench/test_collins.py`: 0 failed. App `tests/run.gd` (after the merge): 227 checks, 0 failed. Full `build.py miami` on the real map: no error. All 466 downtown houses, 4 levels: 0 bad.
## Pictures
`Handoff/renders/collins/before_after_km28_km26.jpg`: left the Mac (round 3), right real tiles of this stretch on this machine, software, 1152x648. Plants, cars, people and the tiles east of x 3840 are missing there.
## NOT checked
Metal, frame time, night, rain, shimmer in motion, the merged downtown mesh in a picture, km 24.3 to 25.3 and 29 to 29.7 (geometry preview only at 25.75, 26.05, 27.0, 27.6, 28.65, 29.05).
## Still looks fake
Openings behind balconies are very dark by day; long hotels repeat one bay; no real shop interiors.
## Lines in others' files
`places/tower.py` (crash), `places/miami.py` auto(), `build.py` (`also`, `--list`, local outline), `godot/pack.gd` (3 materials), `fx/street.py` (font weight), `bench/preview.py`, `API.md`.
## Switch off
`places/miami.py auto()`: `mid = {}` brings the city houses back; drop `collins.grouped(...)` round `_downtown` for single downtown houses. Then build again.
