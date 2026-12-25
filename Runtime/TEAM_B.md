# Team B: brief for a second group of Claude agents
Changed on 25 December, evening: the owner finishes the whole project with this team. `Runtime/HANDOVER.md` leads; the job list and the rules below stay valid, the sharing with a Team A ends.
Project 992: a private live 3D wallpaper for the owner's Mac (Apple M5, 16 GB, 2940x1912). A silver Porsche 911 GT3 RS, plate RXK 723, drives itself along a true 29.8 km route through real Miami. Godot 4.8, Forward+, Metal. No menu: installed, it runs, behind the icons, by the Mac's clock, every lap different. Target for version one: 3 to 7 January 2027.
The bar: beside a real photograph or the owner's style target it must not look like a game. Never pixelated, never clay. AND 30 pictures per second on that Mac: today 8 to 14 by the timing tool.

## Read first, in this order
`Shared/STATE.md` (last 30 lines), `Runtime/LOOK.md`, `Runtime/lab/SCORE_miami.md`, `Runtime/mac/REPORT.md`, `Handoff/renders/mac/profile_1/profile.md`, the pictures `Handoff/renders/mac/r2_*.jpg`, `Runtime/app/OPEN.md`, then the API.md or NEXT.md of the part you change. `Runtime/CONTRACT.md` holds the shared rules.

## How the work is shared
Team A (the coordinator) owns `main`, the Mac rounds, every merge, and `Shared/STATE.md`. Team B never pushes to main, never merges into it, opens no pull request, and does not change `STATE.md`. Work on branches named `tb/<job>`; if your session may push only to its own branch, use that and one folder of commits per job. Merge `origin/main` in before you start and before you hand in.
Hand in by one file per job, `Runtime/teamb/<job>.md`, at most 40 lines: commit id, what changed, before and after pictures (JPG under 1.5 MB, same camera), cost before and after (texture reads, passes, draw calls, triangles), tests with their output, what was NOT checked, how to switch it off. Then push. Keep `Runtime/teamb/INDEX.md` on your lead branch up to date: job, branch, commit, state (running, ready, needs review again). Team A looks, tests and merges, and answers in `Runtime/teamb/REVIEW.md` on main: fetch it every hour or two.
Being changed by others now, do not touch without asking there: `road.gdshaderinc` and road wear, `Runtime/light` (grading, clouds, shafts, sharp car), house shaders in `Runtime/worldgen/godot/shaders`, traffic_sim files, `Runtime/cast` life and street placement, `solids.gd`, installer scripts.

## Jobs: a full swarm, up to TEN agents at once, each with one job, one branch and a short brief. Start 1 to 5 first, then 6 to 11 as soon as they run well
1. PLANTS: speed and calm. Plants cost most of the depth pre-pass (13 to 20 ms) and much of the opaque pass. Cheaper leaves (alpha tests, overdraw, closed far crowns, depth-only shaders without texture beyond 40 m, fewer layers), closed rows of trees as in the photographs, and no plant that blinks, pops or comes back while driving: film test with `Runtime/nature/godot/tools`. Owner's words: "trees are flashing, spawning and respawning".
2. DOWNTOWN AND BRICKELL FRONTS: `Runtime/facades/NEXT.md`: deep balconies with glass rails, blue-green glass, stone bases with entrances, no repeated window tile, towers at km 8 that look like white noisy grids. Then landmarks km 8.8 to 10 (`Runtime/worldgen/NEXT.md`): shapes from the laser heights, no logos.
3. CARS SEEN CLOSE: parked and passing cars look like plastic: panel gaps, rubber seals, glass with depth, lamps with reflectors, wheels, own badges, dirt by age, a pickup, true colour shares; cheaper far levels. Porsche: reflections with ragged borders on the haunches (`Runtime/vehicle/API.md`).
4. OPAQUE PASS: with the Mac's table: what each material costs, shader variants instead of branches, lights per pixel at night, draw calls, half-size effects, everything full-size joined into one pass. Proposals for files others own go into your hand-in as patches.
5. INDEPENDENT INSPECTOR: a fresh agent that has seen no opinion: scores the newest Mac pictures beside photographs with `Runtime/lab` rubric and `same_spot.py`, checks every hand-in of the others, names the ten worst faults with boxes.
6. PEOPLE SEEN CLOSE: walkers, cafe guests, joggers, police: faces, hair, cloth, hands, gait without sliding feet, variety, shade under them; cheap far levels (`Runtime/cast`, models and shaders only, placement belongs to others).
7. SHOPS, SIGNS AND NEON: shop fronts of the whole route with interiors, own names, awnings, menus, neon tubes that light wall, pavement and car (`Runtime/venue`, `Runtime/facades` signs).
8. WEATHER YOU CAN SEE: rain streaks and splashes, spray behind cars, wet car paint with drops, wipers of the traffic, storm light over the bay, mist in the morning, drying road (not `Runtime/light` files; hand in patches for them).
9. SOUND: engine by revs and load, tyres, wind, rain, surf, crowd, gulls, thunder, tunnel echo, quiet by default, all from free or own sources (`Runtime/venue` sound).
10. THE BAY: speed of the ocean pass, port, marinas, islands, bridges and shore as seen from both causeways (`Runtime/ocean`; Grok's flow map waits on branch gk/water at Team A: ask for it in your hand-in).
11. THE ROUTE, KILOMETRE BY KILOMETRE: from the Mac's pictures and the data: every 250 m, what stands wrong, is missing against the real place, floats, repeats or is empty; fix data and placement, hand the rest to its owner.
After that: open Miami rows of `Runtime/FEATURES.csv` (`python3 Runtime/lab/features.py open <owner>`).

## Rules that never bend
- No paid services, no purchases, no pay-per-use, no credits. No provider limit, filter or refusal is worked around.
- Free licences only (CC0, CC BY with credit, ODbL, public domain, permissive code), each new asset gets its row in `Runtime/ASSETS.csv`. Nothing taken from games. No real brand, hotel or artist names on signs (the Porsche itself and its plate stay). Photographs are for looking only: never committed, never a texture.
- The repository is public: no names, e-mail addresses, home paths, keys or where anybody lives.
- Never invent a test result, a picture or a number. A picture from the software renderer says so; only the Mac proves speed.
- Never weaken a test. Never touch system security of the Mac. Stop only what you started.
- Look at every picture yourself at full size beside a real photograph before you hand in; if it still looks like a game, say so and go on.
- Commands short; long builds in the background; one heavy Godot at a time per machine. Usage: this is a full swarm on the owner's wish. Hand in every finished step at once, so nothing is lost if a limit stops you. From 85 percent of the weekly limit start nothing new, finish and push what runs.
