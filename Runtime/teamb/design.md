READY 6778269
# design: the drive goes through the Miami Design District (branch fin/design; fin/lanes part 2 and fin/next of 03:37 merged)
**Route: 30.64 km, 995 m longer** (73 signals for 69, 130 tiles for 127), real streets: NE 36th Street, left at the signal onto North Miami Avenue (km 19.40), under I-195, right into NE 40th Street (19.71), right onto NE 2nd Avenue (20.10), right at the signal into NE 39th Street (20.18), left onto NE 1st Avenue (20.37), past the parking house, under I-195, left at the signal onto NE 36th Street (20.61). Up to km 19.3 the drive is the old one, after 20.61 it is the old one 0.995 km further on.
- No road twice, no U-turn, no lane change without room, tightest bend 9.7 m. The railway is crossed at the same place, straight on (now km 20.81).
- Two right turns were missing in the graph: the map says "none" (no arrow) for the kerb lane and netconvert reads that as straight only; OpenStreetMap has no turn ban there. New list `right_turns` in points.json. I did not see the street signs themselves.
- `network.json`, graph and drive fit each other: made in turn until none of them changed any more.

**Place** (`places/miami/design.py`, `dd_skin.gdshader`): 116 houses with ten kinds of skin (fins, perforated sheet in white, copper and ink, folds, glass bubbles, mirror panes, fluted concrete, stone), 64 invented names cut as letters, calm shop windows lit all night, a court with a dome of round tinted panes and three figures, a parking house in three prints, stone beds, palms, valets' stands, pale paving. Rare cars at the kerb: one in six is wanted there (`rare.gd`), not counted.
- **Not as in reality:** low houses under 6.2 m are drawn 7.4 to 10.6 m high; one low house on 40th Street is left out for the court.

**FAULT IN MAIN, cured here (42db302):** in 12 Wynwood tiles every house vanished at level 1, because yard fences took the place of the node "houses" (`wg_tiles.py`). Checked on two rebuilt tiles: 23,454 and 29,350 triangles of houses instead of 30 and 646.

**Cost.** Tiles of the district at level 0, WITHOUT the visibility list: 104,000 to 156,000 triangles (the tile south of 36th Street 202,000); neighbours in the built city, WITH the list, up to 108,000. So not proved equal; count again after the build. District alone, 110 houses near the drive: 194,000 / 70,000 / 23,000 at levels 0 / 1 / 2, things 11,800. One wall material, one texture read; shop windows use `shopglass`. Paving: no read more.

**Kilometres that now follow by place:** events.json and the cast's lists count from the END of the drive when below zero; wynwood.py, crash_city.gd, street.py; shots_2.json has x,z after km 19.4 and seven new pictures; holiday.json, spots/miami.json and rails.json are moved by calculation, not made anew.

**Tests**
- test_design.py (new) 0 failed; test_wynwood 3342 checks, test_deco, test_collins, test_lines: 0 failed. run.gd 300, steady.gd 117, street_life.gd 660: 0 failed. all_scripts 210 and 146 shaders, 0 bad. check_assets passed. rail.gd 47, 0 failed. wg_rail check: no fault.
- **stands.gd**, km 18.9 to 21.4, three hours and seeds: 4 or 5 stands each, longest 63 s, never left the drive, no red light.
- **lap.gd**, four drives of 8 km, all through the district except dusk: dusk and rain good. Night: a car of the cast touches the Porsche at km 18.81. Day: a standing sedan 0.03 m from the camera at km 20.95. Both lie outside the new part; both kinds are open in lanes.md.
- exotics.gd 245, 0 failed. **miami_show.gd** fails, on main as well (sea life is switched off there).
- **Way clear, measured on the built tiles, km 19.3 to 20.74:** no house outline within 4 m of the middle of the drive, nothing drawn within 2.6 m to either side up to 4.2 m high except the I-195 deck over NE 1st Avenue, 4.17 m above the road. Both wheel tracks lie on the carriageway for every metre. This check found a house corner 1.96 m from the drive at the turn into 40th Street; it is cut back. The parasols of the valets stay off the road.
- Tiles of km 19.3 to 20.75: rays 0 holes; six small "open walls", those I looked at are valets' parasols. Feet: 0 in the district, 163 m at older houses round it, partly for want of neighbouring tiles. wg_clear: 2 bins on the path, moved by its normal run, then 0. Bare walls (preview data): 310 m.

**Open**
- **Road and drive differ by up to 19 cm at km 19.48 to 19.52** (the street leans there, under I-195): the Porsche is set right by the new tilt file (step 3), which is a must; other cars may sink on one side.
- tight.py: two lane pairs beside North Miami Avenue only 1.97 and 2.09 m apart (km 19.44, 19.59); long vehicles may overlap there.
- NOT checked: full build, visibility list, palms and hedges (never placed or drawn; the pictures have none, the beds are empty), people, parked cars, rain, Metal, frame time. The last changes (brass tone, house corner, parasols) are not in the pictures.
- Still fake: large shop rooms look alike; the lots beside 1st Avenue are bare floors with palms.

**To rebuild, in this order**
1. Delete `cache/worldgen/miami/plants.json`, then `SEEN=1 P992_MATS=1 Runtime/worldgen/build.sh miami all`: state (7 minutes here), visibility list, plants, ALL tiles, fronts, pack, graph. The new materials `dd_skin`, `shopglass` and the paving shader need P992_MATS=1.
2. `cd Runtime/director && python3 bays.py miami && python3 make_path.py miami` (after the graph; the drive must come out unchanged).
3. `python3 Runtime/director/tests/wheels_on_road.py miami write=1`: the old tilt file belongs to the old graph and is ignored.
4. `Runtime/cast/install.sh miami` (walkers' ways), `events_play.gd -- --scan` (spots/miami.json), `python3 Runtime/facades/holiday.py cache`, then `Runtime/app/tools/plug_in.sh`.

**Off:** the place: take `design()` out of `classify` in style.py. The route: the six new points in points.json, delete paths/miami.json, make graph and drive again.
**Files of others:** wg_tiles, wg_buildings (`open_ground`), wg_ground (`plazas`, `fine`), wg_nature, wg_settle, wg_state, wg_feet, pave shaders, shopglass (one line), build_graph.py, world_events.gd, world_director.gd (one key), busy.gd, rare.gd, cast events.gd and miami.gd, slice.py, bare.py, ORDERS.md.
**Pictures:** `Handoff/renders/design/`: software renderer, district tiles alone, no plants, people or cars. No "before": the drive never went there.
