# downtown: Biscayne Boulevard, SE 2nd Street, Brickell Avenue, South Miami Avenue (branch fin/downtown, on fin/next)
READY c5a3c5a
## Better (km 8 to 14.5, by rule in the tower kit, so all 433 houses there)
- **Lowest storeys** (new `places/foot.py`): a side is a row of bays between piers and neighbours differ: shops with displays, cafes with tables, lobby behind a stone portal with glass doors, bank hall, louvres with the fire connection, steel service doors and meters, garage mouth, relief stone. Canvas, metal roofs, blade signs, hedges with seats, a canopy over the drive on posts, bollards, all only where the lot has room. Shop floors follow the real slope of the pavement; steps only where the drop is too big.
- **Garage decks:** louvres in uneven fields, upright blades, folded sheets, planted edges, or open.
- **Old houses:** piers, window frames or colour bands, sills, rain pipes, coolers, raised parapets. Flats: small bath windows in closed fields, tall plants over the rails near the road.
- **Roofs:** cooling towers with fans, window cleaners' arms, dishes, red lamps on opposite corners from 60 m.
## Faults found and cured
- A known tower at km 12.5 (812641422) hung 43 m above its lot: it took its foot from an upper volume of a neighbour (`known_near.py`).
- The bare-wall measure paired triangles wrongly on every wall that bends: true value before was **424 m, not 1,256** of 17,858 m. **Now 234 m.** It now also counts louvres built as geometry (tower_solid, louvre kind).
- Every sign lay in a pale box: clear parts of `neon.gdshader` had gloss (one line).
## Cost, counted
- Houses, levels 0 to 3 and near parts: 1,024,467 / 360,865 / 76,815 / 67,237 / 29,640 before, 1,091,893 / 370,737 / 82,757 / 68,235 / 26,649 now. With the ground tiles that is +1.8 % at level 0. No new texture read in any shader.
- **Over the 12 % limit:** tile (-11,1) +15 % at level 0. At level 1 (-11,-7) +22 %, (-15,3) +16 %, (-12,0) +14 %, (-13,0) +13 %: small tiles, no tile's level 1 grows by more than about 4,000 triangles. Shop glass, canvas, leaves and signs can add up to four draw calls to a tile near the car; not counted in the app.
## Checks
- In a road: 0 (`build.py` on all downtown tiles and known towers; all 781 houses once, before the last changes).
- Open walls, `wg_rays.py` km 8 to 14.5, 1,632 eyes: 0 holes, 0 under a house, 0 before the camera. 20 places show a back, 0.33 % of the picture at most; most, with the largest, are bridges, barriers and one house (e55ccbd3) that were in the list before this work. The old build on the machine had one of 60 % and one of 1.2 %. After the last change only km 10.8 to 11.5 was run again: 4 places, largest 0.14 % (a barrier).
- Feet, `wg_feet.py`: 15 mesh groups listed. Three long ones (km 10.92, 11.37, 12.12) at 1.3 to 1.6 m; the ones looked up were lintels, canopies and a pier end over high or deep ground, not wall feet, but they still count as faults. The other 12 are 0.2 to 10 m long. No "before" count was made.
- App `run.gd` 290, `steady.gd` 117, `all_scripts.sh` 210 scripts and 145 shaders, `check_assets.py`, `test_collins.py`: 0 failed (run before the last changes of `foot.py`; `test_towers.py` after them, 0 wrong).
## Needs
Full build (`build.py miami`, fronts pack, tiles as usual). The list of replaced houses is unchanged. A trial of the houses alone: `bench/downtown_view.py km0 km1`, then `godot/bench_towers.gd`.
## Pictures
`Handoff/renders/downtown/before_after.jpg` (left before, right after), `slope_day_night.jpg`. Real houses and ground heights on a bench: no plants, cars, people or street furniture, plain ground. The light differs between some pairs because the bench's sky light had not settled. The lower two "after" pictures were made before the shop floors followed the slope.
## NOT checked
The packed city, Metal, frame time, motion, rain; new tables and hedges against the city's own palms, benches and walkers (`ways.py` must run on the new city); roofs from the bridges and level changes were not looked at in pictures.
## Still fake
Lit garages are even sheets of light (needs `tower_face.gdshader`, left to surface). Shop interiors are flat drawings, a cafe can show shelves of goods and mannequins are simple. Cafe chairs are blocks. Upper office floors are little changed. No new building crane: only the ones of the known shell in Brickell.
## Off
`git checkout origin/fin/next -- Runtime/facades/places/tower.py` brings the old houses back (keep `known_near.py`, which needs `foot.py`).
## Files of others
`build.py`, `fx/roads.py` (shared lists), `known_near.py`, `neon.gdshader`, `bench/bare_fronts.py`, `bench_towers.gd`.
