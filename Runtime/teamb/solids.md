READY A and B (C follows below when its last tests have run)
# Job solids (branch fin/solids, origin/main with walls merged in)
Read before starting: fin/wire (solid world) and fin/react (Mac reactions). Kept from wire: the idea of rows from the built city, heights, and spreading over pictures. Dropped: the change of `pack.gd` and `street_tile.gd` (it needed a new pack and a look into every tile), shaking trees and leaning posts (a new comparison for every plant corner), its crumple shader (crash has a better one). Kept from react: battery and sound query in the helper, birthday file, the rule for a second evening. Its banner plane, palm lights and crowd rules were not taken.

## A. Solid world (OWN37)
- **Better:** 159,000 trunks, posts, rails, parapets and house walls of the real city stop cars, and so do the parked cars the cast draws. Accidents (`crash_plan.gd`) see them. `Runtime/director/SOLIDS.md`.
- **Found on the way:** traffic drove through palms at km 5.8 (MacArthur Causeway). `wg_clear.py` knew only the lanes of the network; the road graph rounds where roads join. It now also looks at the lanes and turns as they are driven: furniture that only a turn cuts steps back up to 1.6 m, otherwise it goes; a signal stays. Tried on a copy of the city: 281 pieces of furniture, 11 signals left in a truck's turn. And `present()` would have swept a car from where it changed lane minutes ago: `leave()`.
- **Cost:** one file of 5.8 MB, read once. Per picture 0.001 ms in the middle, 99 of 100 under 0.26 ms on this busy machine (single peaks to 24 ms: the machine). 1,700 to 3,900 solids at a time. Graphics: nothing.
- **Tests** (`tests/solid_city.gd`, 12 stretches of the real city): Porsche touches nothing; 15,895 looks at cars within 160 m: none stands in a solid; a car driven at 15 m/s against every 97th solid is stopped or turned aside.
- **Needs:** `python3 Runtime/worldgen/wg_solids.py miami` (half a minute of processor time) for the city that stands: no new pack. `build.sh` does it from now on. The moved furniture and the palms at km 5.8 need the next build.
- **Off:** remove `solids.p9s`, or `world_director.solid_world = false`.

## B. Street names (LIV22)
- **Better:** `wg_names.py`: every mast carries the street that is crossed there, in the way of the place (NE 2nd Ave, SW 8th St, Collins Ave, Biscayne Blvd), from the public map data. 492 of 504 masts and 451 of 475 posts have a name; the others (private drives, unnamed ramps) carry no plate. Where a street changes its name at the junction (E and W Flagler St) the right hand counts, where the mast stands. Names of car parks and hotels are not used.
- Picture: `Handoff/renders/solids/names_before_after.jpg`; the letters are drawn from their outline, so they stay sharp close up.
- **Cost:** one texture read as before, other picture; 4.0 MB more (369 names).
- **Needs:** `python3 Runtime/worldgen/wg_names.py miami` (seconds; `build.sh` does it), then the pack (`pack.gd`); no new tiles. The material is refreshed by itself.
- **Off:** delete `cache/worldgen/miami/tex/street_names.png` before the pack.
