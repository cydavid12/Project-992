READY f045a8c (A, B); C: see the last commit of this branch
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
- **Needs:** `python3 Runtime/worldgen/wg_names.py miami` (seconds; `build.sh` does it), then the pack (`pack.gd`); no new tiles. The material is refreshed by itself. The plates of the own street on the stop-sign posts faced each other, so nobody ever saw them (`furniture.py`): `python3 Runtime/streets/furniture.py`, copy `cache/streets/furniture/street_names_*.glb` to `Runtime/streets/godot/streets/gen/furniture/`, plug in, then pack (`prepare.sh` does the first two).
- **Off:** delete `cache/worldgen/miami/tex/street_names.png` before the pack.

## C. Small things
All of them run in `tests/alive.gd`, which starts the real `main.tscn` with road graph, cast and car: 26 checks, 0 failed.
| what | how it is now |
|---|---|
| Idle shake (MOT17) | the body trembles by up to 0.8 mm at the slow beat of the idle (6.7 Hz), the wheels stay still; none with the Mac's Reduce Motion |
| Headlamp flash (XTR11) | the Porsche flashes twice, the oncoming sports car answers 1.1 s later. Before, its lamps were on already at night, so its flash could not be seen: now 2.5 times as bright |
| Black car (XTR02) | the condition had gone already with the accidents; proven that it comes and is black |
| Battery under 20 % (MAC03) | the helper reads the charge; slower and fewer extras. Unknown counts as full |
| Music (MAC05) | Core Audio's public list says that another app plays (macOS 14.2 and later), no question asked, no sound read. After 8 s ours goes to half; during a call quiet |
| Focus (MAC04) | **not possible without a permission question**: macOS answers "not allowed" until the person agrees. The app does not ask; nothing happens |
| Birthday (CAL08, XTR06) | `birthday.txt` in the app's own folder (`Runtime/app/MAC.md`): one evening between 19:00 and 23:00 the drones write a cake, HAPPY BIRTHDAY and the name. Never logged, not repeated after a restart |
| Hydrant (CRS05) | in Miami's list. Its actor was not built on this machine; built here in a minute (33.7 MB) and played on the real city: seen for 6.4 s, 14.9 m away. The app needs it from `Runtime/cast/install.sh` |
| Breath (WET07) | below 12 degrees, thick at a red lamp, gone at speed; made only when it is that cold (26 puffs, 1 draw) |
| Head (CAR14) | turns into the bend up to 22 degrees and leans a little |
| Exhaust rims (CAR09) | lit as true circles, dull burnt metal instead of bright (`exhaust_before_after.jpg`). A small difference: the outline itself keeps the corners of the reduced mesh |
| Carbon (CAR03) | tows of 3 mm close by; where these would be finer than the picture the same cloth in 7 mm, and nothing below 2.4 pixels a repeat. The wing's upper side lies so flat to the chase camera that no weave can be seen there without moire: only end plates, supports and diffuser show it (`carbon_after.jpg`) |
| Pace by hour (MOT06) | left to job lanes, as told |

**Cost of C:** car shader: a second weave only on carbon, no texture reads; breath only in the cold; everything else a few comparisons.
**Tests, last run:** alive 26, run 299, steady 117, panel 46, first start 45, start show 34, birthday 36, reactions 23, events hydrant, flash, black car, birthday, drones: 0 failed; all_scripts 208 load, 145 shaders compile; check_assets passed. `solids.gd` 71, 1 failed as on main: its limit of 0.3 ms (old and new code 0.34 to 0.59 side by side).
**Accidents with the solid world** (`crash_city.gd`, `--no-solids` runs the same without): 5 played and all passed (nearest 1.03 m); of the cases compared both ways as many find no place (recovery lorry, one or two of the bumps); none of the reasons given is a trunk or a wall. Without solids case 5 failed once: a wreck stood in a standing SUV of the traffic and the Porsche waited 71 s (km 23.63), so that is not from here; for job crash.
**Found, for the lead:** `cache/runtime/vehicle/traffic/traffic.json` (26 Dec, 18:26) has no `layers`: that export was cut short, and the newer `traffic.gd` then makes no car at all (error "layers"). `python3 Runtime/vehicle/export/lines.py` writes them in seconds, then `Runtime/vehicle/install.sh --no-build`.
**Not checked:** anything on a Mac (battery, sound list, Reduce Motion are written from documentation; the helper builds for arm64); the packed city with the new names as a picture; breath, flash and drones as pictures; the idle shake by eye.
**Still fake:** a wreck that hits a post does not bend it; crowns of trees do not move.
**Files of others:** `main.gd`, `wallpaper.gd`, `settings.gd`, `reactions.gd`, `start_show.gd`, `world_director.gd`, `events.json`, `events.gd`, `cast.gd`, `skyshow.gd`, `parked.gd`, `crash.gd`, `crash_plan.gd` (one line each), `traffic.gd`, `car.gd`, `body.gdshader`, `furniture.gdshader`, `furniture.py`, `pack.gd`, `wg_clear.py`, `build.sh`, `events_play.gd`.
