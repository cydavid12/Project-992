# Runtime contract (Operation 48, started 2026-12-25 01:40 UTC, deadline 2026-12-27 01:40 UTC)
The wallpaper becomes a REAL-TIME simulation. Prerecorded film is a fallback only. One engine: **Godot 4, latest stable**, Forward+ on Metal (MIT; can be exported to a macOS app from Linux; scripts run headless). Unreal is not used: it cannot be built for the Mac from these Linux machines. The Blender/Cycles pipeline stays as the offline asset factory and as the photographic reference.
Target: Apple M5 PRO MacBook Pro (user, 25 December; memory not stated, assume 24 GB and keep a 16 GB preset), 30 fps, about 100 GB storage. Visual level: at least a current top open-world game, as close to real life as possible. The WORLD has priority over the car. Plate: RXK 723.

- Units metres, Godot axes (Y up, -Z forward). Geographic data comes from `World/geo.py` (`geo.Place(slug)`), local metres, converted once by the worldgen tools.
- Folders and owners (one branch each, `rt/<name>`; edit only your own; main is merged by the coordinator):
  - `Runtime/app/` runtime: Godot project, scenes, presets, wallpaper window, export, performance capture. Entry scene `Runtime/app/main.tscn`.
  - `Runtime/worldgen/` city factory: geodata to streamed tiles (`Runtime/app/world/<slug>/tile_x_y.*` built into cache, not git), buildings, roads, furniture, vegetation, LODs.
  - `Runtime/director/` world director: road graph, route planner, traffic, weather, clock, persistence, headless long-run tests. Pure scripts under `Runtime/app/director/` at run time.
  - `Runtime/vehicle/` car: export of the Porsche from `Vehicle/` to glTF with baked PBR textures and LODs, paint shader, wheels, steering, suspension, lamps; traffic cars export.
  - `Runtime/ocean/` water: wave physics, shore, foam; also the offline ocean for Cycles.
  - `Runtime/streets/` road surfaces, markings, decals, kerbs, pavements and street furniture as assets and generators used by worldgen.
  - `Runtime/nature/` vegetation, ground cover, rock, sand, snow and wind, used by worldgen.
  - `Runtime/light/` sky, atmosphere, sun, clouds, night light, reflections, tone mapping: Godot environment and shaders used by runtime.
  - `Runtime/facades/` hand-finished front buildings of the reference stretch (Ocean Drive first), their windows, ground floors, signs and awnings, as replacements for worldgen's generated houses.
  - `Runtime/recon/` photographic references and reconstruction.
  - `Runtime/lab/` visual quality lab: fixed cameras and seeds, captures, defect detection, scoring, comparison with photographs.
- Interfaces between tracks are plain files documented in `Runtime/<name>/API.md` (keep them short). If you need something from another track, write a stand-in behind the same interface and say so.
- Generated assets and downloads go to `cache/`, never into git. Every third-party asset gets a row in `Runtime/ASSETS.csv` (source, creator, licence, attribution, changes, texture size, triangles, LODs, size). Free and correctly licensed only; a paid asset needs the user's authorization through the coordinator.
- No placeholders presented as finished, no invented measurements. No GPU here: pictures come from a software rasteriser and frame times measured here mean nothing for the Mac; say so. Real performance is measured on the Mac only.
- Save with `Tools/checkpoint.sh` after every finished step (set P992_COAUTHOR and P992_SESSION_URL).

## Quality enforcement (binding for every track; replaces weaker rules)
- Objective: genuine real-world automotive footage, one consistent physically believable world. Not ordinary game graphics.
- Rubric per place, out of 100: architecture and geometry 20, lighting and reflections 20, materials and textures 15, geographic authenticity 15, vehicle 10, natural movement 10, environmental detail 5, temporal stability 5. Goal 95 for EVERY place; never average places. A score needs captures, a reproducible test and a reviewer who did not make the work; an AI score alone proves nothing.
- Detail by distance (starting values, adapt to visibility, speed and frame time): 0-30 m full, 30-100 m detailed optimised, 100-500 m reduced, 500 m-2 km simple architecture, beyond that skyline and impostors. No visible pops, texture switches or streaming edges.
- Buildings are rejected for: floating or missing foundations, wrong proportions or floor heights, misplaced windows, stretched or repeated facades, missing materials, bad glass, wrong place relative to the street.
- Hybrid reconstruction is allowed: geodata, elevation, legally usable photogrammetry and Gaussian splats for scenery that is never driven on; roads, collision and navigation stay ordinary geometry; nothing that breaks at normal driving angles.
- Loop, without pause: build, capture fixed scenes and sequences, compare with photographs, list defects, repair, capture the same scenes again, keep before and after; roll back what makes quality or speed worse. Defects are ordered by visibility and effect on realism.
- Makers never approve their own work. The lab (rt/lab) and fresh reviewers judge.
- First 24 hours: real-time simulation, world factory, reference scenes. Second 24 hours: photorealism, more places, defects, optimisation, endurance, installation. No commercial or decorative work.
- No purchase and no paid computing without the user's authorization through the coordinator.

## Size of the world (user, 25 December: "live, but not totally endless")
Each place is a finite, connected area along its best real roads (the long drives in Shared/REAL_PLACES.md, about 30 to 75 minutes each), built well, not a whole endless city. The planner varies route, direction, stops, traffic, weather and events inside that corridor network and returns to roads only after a while. Build outward from the "Build first" stretch of each place; finished kilometres count, not size. Beyond the corridor: believable but undriveable surroundings, never a visible edge.

## Technical details (runtime track)
- Engine: Godot **4.8 stable** (10 December 2026), Forward+, Metal on the Mac. Install with `Runtime/app/tools/setup_linux.sh`; checksums are pinned there.
- How each track plugs in, how to run and take pictures here: `Runtime/app/API.md`. State of the Mac app: `Runtime/app/MAC.md`.
- Pictures here come from Mesa lavapipe under Xvfb (real Forward+ renderer on the processor). `--headless` runs logic only.
- World positions are 64-bit numbers in dictionaries; the app draws relative to a moving origin.

## Technology acquisition (binding)
- Track `rt/tech` (`Runtime/tech/`) evaluates tools and owns the reproducible build pipeline. Before building any major feature, check `Runtime/tech/VERDICTS.md` for a ready tool. Do not search for further tools: use only the user's lists and what the project already has (user, 25 December).
- Adopt only for a real gain in visible quality or time. Isolated environment, pinned version, checksum, licence recorded, third-party code read before it runs. Purchases, subscriptions, paid computing, accounts and raised system permissions go through the coordinator to the user.
- The engine stays Godot unless measured evidence shows that a switch is necessary and beneficial.
- Cache expensive results; never repeat an expensive step whose inputs have not changed.

## Saving usage without losing quality (user, 25 December)
Quality checks, tests and the number of repair rounds stay. Cut only waste:
- No subagents or workflows of your own unless a job truly splits into independent parts.
- Look at pictures small first (up to 1000 px, one sheet instead of many files); full size only for a crop that decides something. Never look at an unchanged picture twice.
- Keep command output short (tail, counts, filters); read parts of files, not whole ones; do not re-read what you know.
- Collect several edits before each render; one long job in the background and one wait, no polling. Waiting for another track: end your turn, the coordinator wakes you.
- No reports, documents or messages beyond the short API.md and the hand-in.
- Work that no visible picture or required function needs is dropped.

## Copy how the best games do it (user, 25 December)
Match the look and the publicly known techniques of the best open-world and driving games. Never take their files: no ripped models, textures, sounds or code, no logos or recognisable characters.
- **Streets are never empty:** parked cars along most kerbs, awnings, tables, bins, signs, cables, people in groups, different at every door. Density near the car, cheap copies farther off.
- **Windows:** interior mapping (rooms drawn in the shader), varied curtains, lamps and depth, with the street reflected over it.
- **Surfaces:** a few shared, scanned tiling materials, plus vertex or mask blending, trim sheets and decals for dirt, leaks, cracks and posters; a macro variation layer so that nothing repeats.
- **Wetness:** porous surfaces darken first, then puddles fill low spots, then streaks of reflected light; drying runs backwards, slower under cover.
- **Light:** one consistent sun and sky, probes relit by time of day, strong contact shadows under cars and at walls, haze that separates near, middle and far.
- **Night:** many cheap lights, each lamp with a visible source, pool and reflection; the far city as small warm and cold points, never a uniform grid.
- **Far view:** merged distant buildings and tree impostors keep the skyline full to the horizon.
- **Motion:** suspension, weight transfer, small steering corrections, camera with slight delay, shake and speed-dependent field of view; traffic brakes, hesitates and changes lanes for reasons.
- **Life:** wind in every plant, cloud shadows, birds, steam, litter, flags, blinking signals: something small always moves.

## Every place, same rules, same tools (user, 25 December)
- Miami is only first. Every place uses the same factory: `Runtime/worldgen/build.sh <slug>`, `Runtime/streets`, `Runtime/nature`, `Runtime/scans`, `Runtime/vehicle`, `Runtime/director`, `Runtime/light`, the lab and the same rubric. No second pipeline, nothing rebuilt that exists (`Runtime/tech/VERDICTS.md`).
- A place consists of data and style: `Runtime/worldgen/districts/<slug>.json`, `Runtime/places/<slug>/` (building style rules, street set, plant list, light notes, own landmarks). Shared code must not contain assumptions that hold only for Miami; owners of shared code accept such fixes quickly.
- Tracks `rt/place-<slug>` own their place folder and district file. Changes to shared code: small and general, on the owner's branch by message, or directly if the owner agrees.

## Everything built before stays in use (user, 25 December)
The earlier libraries are the content of the live world, in every place; they are exported, not rebuilt:
- `Runtime/cast/` (track rt/cast): supercars, original heroes and creatures, people, showpieces, incidents and crashes (other vehicles only, the Porsche is never damaged, nobody is hurt), celebrations, ambient life, from `World/*` to real-time assets with animation, and the event catalogue `Shared/EVENTS.md` wired to the director's event system.
- `Runtime/venue/` (track rt/venue): stocked stores and landmarks from `World/stores*`, `World/landmarks*`, tunnels between places from `World/tunnel*` as the live transition, the ten-place day (144 minutes each, `Sources/P992Core`), the sound library `Audio/` in the app, and the earlier app features (collection, world clock, settings).
- The six landscape and fictional places (Norway, Iceland, Swiss Alps, Amalfi, Nocturne, Elysium) reuse their layouts, materials and effects from `Locations/<slug>/` and `Effects/*` on the shared factory.

## Time (user, 25 December): quality decides, not the date
The user allows more time than the 48 hours. Do not cut a quality step to meet a date. Work place by place to the standard; a part is done when the lab and an independent reviewer pass it, not when time is up.

## One set path per place (owner's decision, 25 Dec 04:58 UTC)

Each place gets ONE set scenic path, the best drive that place offers, about an hour, closed as a loop or with a seamless tunnel join. The Porsche always follows it; it no longer chooses turns. This replaces the free-roaming corridor network as the thing to build and to judge.
- Still live, not a film: time of day, weather, traffic, people, events and the Porsche's lane and speed differ on every lap.
- rt/director owns the path: `Runtime/director/paths/<slug>.json` (ordered road ids and lane centre line in world metres, length, minutes, landmarks passed with their position, direction of travel). It picks the path from the place's road graph and `Runtime/recon/FACTS_<slug>.md`: the famous stretches, the best light and views, few stops, no dull blocks, no U-turns. New York keeps its 73-minute loop from `Runtime/data/new-york/route_real.json`.
- Everyone builds only what is seen from the path: tiles within sight of it at full detail, everything beyond as skyline. Side streets are built one block deep and carry cross traffic that comes and goes; the Porsche never enters them.
- Order of work follows the path from its start, so finished stretches join up. The lab judges views taken along the path, every 200 m, both day and night.
- Later, when a place passes, one or two side branches may be added for variety.

## Feature register: not one feature may be missing (owner, 25 December)
`Runtime/FEATURES.csv` lists every feature discussed: the original brief, Operation 48, all special events, crashes and the owner's requests. It is binding.
- Every track works through its rows: `python3 Runtime/lab/features.py open <owner>`. A new wish from the owner becomes a new row at once.
- `open` = not in the live world (code in the old film pipeline does not count); `built` = runs in the live app; `proven` = seen or measured in the live app, with the picture, capture or test file as evidence (paths in the repository, separated by `;`), confirmed by somebody other than its maker.
- No row is deleted, merged or weakened. `superseded` only when the owner decided something else, with that reason. If a feature cannot be done, it stays `open` and the coordinator is told.
- What needs a Mac stays `built` with "needs Mac" in the evidence column until it has been seen on one.
- `python3 Runtime/lab/features.py gate` must pass before the final delivery.

## No pixels, ever (owner, 25 December: "a lot still looks fake, it's literally pixels")
Cause found: review pictures were 800 to 960 pixels wide, drawn in the automatic preset at 67% scale (about 536 by 335 real pixels), and the governor may fall to 45%.
- **Pictures:** every picture for review or for the owner is one view, 2560x1440 or larger, `--preset=ultra --scale=1`, automatic quality off, at least 48 frames of temporal history on a steady or slowly moving view, saved as PNG or JPEG quality 92 or better. No collages below that size per view. A picture that does not meet this is a private working picture and is not shown. Judge edges at 100%: car outline, wing, light bar, plate, railings, palm fronds, lane paint, lamp heads.
- **App:** real pixels never fall below 67% of the display's own pixels per side in any preset, Battery Saver included (it saves with frame rate, distance, shadows, effects). The governor lowers effects first, resolution last and never below that floor. Preset High and Ultra aim at 77% to 100%. Text on plate and signs must be readable without stair steps.
- **Causes besides resolution** are faults as well: thin geometry without coverage (use alpha-to-coverage or MSAA for plants and railings), textures without mipmaps or anisotropic filtering, low texture density near the car (at least 512 px per metre within 10 m), noisy shadows and reflections, ghosting behind the car.
- The lab measures it: edge stair steps and shimmer over 60 frames at 2560x1440 are part of the temporal and material scores.

## Section 28: acceleration (owner, 25 December, 07:20 UTC)
- Milestone at the existing deadline, 27 December 01:30 UTC: an internal package of the present Miami path, checked here. The owner wants no test app: only the finished Miami app is handed over (target 10 January). Work goes on after it until every place meets the standard.
- Reuse first: `Runtime/tech/VERDICTS.md`, then a mature free library, then own code. New tools only when a named bottleneck needs one: licence, security and version pinned before use; paid ones need the owner.
- Closed loop for every visible change: build, start the app, take a full-size picture, inspect, fix, take it again. Reading code never proves a picture. Keep the before and after pair.
- Workers: Claude for look, architecture, integration; NVIDIA-hosted models (`Tools/nv/queue.py`, `run.sh`, the role the directive gives to Qwen) for features, tests, audits, repairs. Measured: 16 short calls at once, but only about 2 long jobs over hours (429 beyond that); pictures: NVIDIA's own safety screening of images was down on 25 December (503, "temporarily unavailable"), so try again later and never work round it.
- Independent inspection: `Tools/nv/inspect.py` names faults in any full-size picture; the lab measures; a second reviewer decides. No maker passes its own work, no inspector score is a pass by itself.
- Order of work: what the eye sees first around the Porsche, then what blocks a release, then the rest.

## Miami first, whole and long (owner, 25 December, 07:50 UTC)
Until Miami meets the standard, every session, helper and tool works on Miami. The other nine places keep their paths and finished parts and wait; none is dropped.
- One long set path through all of Greater Miami, about 90 to 110 km and 2 to 2.5 hours, closed: the present 30 km (Ocean Drive, South Pointe, both causeways, downtown, Brickell, Wynwood, Collins) plus highways (I-95, the Palmetto or Dolphin Expressway, long elevated ramps), Little Havana, Coral Gables, Coconut Grove, Key Biscayne over the Rickenbacker Causeway, Little Haiti and the Design District, Miami Beach north to Surfside and Bal Harbour, a harbour view, calm residential streets with old trees. Order for variety: city, water, highway, town.
- More random: the main path stays set, but six to ten short alternate branches (2 to 5 km, built to the same standard, rejoining the path) are chosen by the director per lap; lanes, speed, traffic, weather, light, people, events and stops differ every lap. No two laps alike, no jump.
- Every feature that can happen in Miami is in: weather and storms, sea and boats, supercars, events and crashes, people, stocked stores, city lights, sound, tunnel (PortMiami), Mac reactions, menu. Features that belong to other places stay open in the register.
- Build order: finish and prove the present 30 km first (first Mac test), then add districts in driving order; each new district must pass the same picture check before the next one starts.

## Version one: the 30 km Miami route (owner, 25 December, 08:40 UTC; replaces the order in "Miami first, whole and long")
- Version one = the present closed route (Runtime/director/paths/miami.json, 29.8 km, about an hour) at the full standard, with every feature that can happen in Miami. Target 4 January. The long route and the side branches are the first update after it; nobody works on them now.
- Speed is part of the show (row OWN31): each stretch has its own pace. Causeways and open boulevards: strong pulls through the gears, fast flowing driving, overtaking with room, wing and brakes working. Ocean Drive, Brickell and Wynwood: slow cruising, stops, idling at lights. Never a red light, never contact, never past people at speed; smooth enough for a desktop. The menu's speed choice scales it.
- Work order: 1. the picture (road, walls, light, plants, water) stretch by stretch in driving order, measured with Runtime/reference; 2. everything alive in it (traffic, people, events, crashes, shops, sound); 3. menu and Mac behaviour; 4. long runs and the independent review. A stretch is done when its full-size pictures by day, dusk, night and rain pass.

## Only what the camera sees, and no menu (owner, 25 December, 08:47 UTC)
- Quality counts for what the wallpaper shows: everything visible from the chase camera along the route, near and far, in every light, must be perfect. Nothing is modelled, textured, lit, checked or stored that the camera never sees: no back sides, no inner courtyards, no streets behind the first visible depth, no roofs unless seen from a bridge. `Runtime/director/paths/miami.json` plus the camera (Runtime/app/core/chase_camera.gd, both sides, look-ahead 1.5 km, skyline beyond) decides; rt/worldgen writes a visibility list (building sides, trees, ground) from it and everyone works from that list, largest share of the picture first.
- No menu, no menu bar icon, no Dock icon. The owner installs it and it starts; it starts again after a restart; all choices are automatic (hour, date, weather, speed, quality, Mac state). So that sound and quitting stay possible, opening the app a second time shows one small native panel with Sound, Pause and Quit.
- The route is a closed loop, the drive is not: every lap differs in light, weather, traffic, people, events, lanes and speed, and the seam is invisible.
