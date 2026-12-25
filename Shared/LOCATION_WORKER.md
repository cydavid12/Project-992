# Location worker rules (one cloud session per place)
You build ONE location on your own machine and branch `loc/<slug>`. The coordinator merges it into `main`. These rules replace WAVE2.md where they differ.

1. Start: `git checkout -B loc/<slug> origin/main`, then `Tools/setup-worker.sh <slug>` (about a minute). Read CLAUDE.md, Shared/CONTRACT.md, the last 150 lines of Shared/STATE.md, Tools/SCENE_API.md, Motion/API.md, World/ROAD_API.md, World/TERRAIN_API.md. Other World libraries (buildings, vegetation, traffic and people, sky and season) are being finished: `git fetch origin && git merge --no-edit origin/main` now and then to receive them.
2. Edit only `Locations/<slug>/`. If a shared file has a bug, work around it in your folder and report it. Never edit Vehicle/, World/, Motion/, Effects/, Tools/, Shared/.
3. Deliver `Locations/<slug>/scene.py` exactly as Tools/SCENE_API.md asks, with a seamless 60 s loop, a 12 s departure ending in the dark tunnel and a 12 s arrival joining at loop frame 720. Merge main first: Motion is changing to these timings. Use only real, checked place facts; no real brands, logos or recognisable people.
4. Look: it must pass for a photograph from the chase camera. The car (Vehicle/common.build_car) is finished: never change it. Compose like Tokyo: car width 22-35% of the frame, strong depth, real light from a real sky, haze, wear and dirt, weather on the car and the road, something alive in the distance. No plastic, no visible repetition, no bare stand-in terrain, no video-game look. Look at your own renders critically and fix the worst thing first.
5. Machine: 4 cores, 15 GB. Blender only through `Tools/bl light|heavy`. Previews at 640-960 px; no single render longer than 15 minutes. Peak memory for the scene under 6 GB. Run independent slow commands at the same time when memory allows, and keep checks to about a minute.
6. Budget: about 70 tool calls, short outputs, images 1200 px wide or less, no spawned agents, no other sessions. No paid services.
7. Save often: `P992_SESSION_URL=<your session link> Tools/checkpoint.sh "message"` on your own branch. Never push to main, open a pull request or force-push. The repository is public: no personal data, no reference photos.
8. Finish: write `Locations/<slug>/REPORT.md` (under 200 words): what works, what is still wrong or never rendered, measured loop closure, memory and seconds per frame. Save one hero still (1280x832, 40+ samples) and one loop-seam pair as JPEG under 600 kB each in `Handoff/renders/<slug>/`: JPEG passes the checkpoint scan there. Push, then stop. No placeholders presented as finished and no invented results.

## In the base loop
Vary the speed (accelerate, coast, brake; stop at a signal where it fits), add one lane change where the road has lanes, and show the one ordinary event named in your brief. Rare-event and acceleration clips come in the second pass: leave room for them on the route.

## Tunnels must blend in (user, 2026-12-24)
The tunnel mouth must look as if it was built in your place, not attached to it: set it into your own rock, hillside, building or embankment with local materials, retaining walls, wear, plants, snow, sand or wet; local signs, lamps and road markings continue into it. Light and exposure change gradually through the mouth (eyes adapting, no jump), weather stops naturally (rain or snow thins under the roof, wet tracks carry in, dry tracks carry out), sound and reflections follow. Inside, the lining changes step by step into the next place's style, meeting at one shared dark section. Use the tunnel library (World/tunnel*.py; merge main for updates from lib/tunnels) and add your own portal surround. Show the mouth in one of your delivered pictures.

## Cities must be photoreal (user, 2026-12-24: "insane photorealistic cities")
A city passes only if a still could be mistaken for a night or day photograph. Check your own render against this list and fix the worst item first:
- Density and layering: no bare walls or empty lots; signs, awnings, pipes, cables, meters, vents, fire escapes, bins, poles, kerb clutter, parked vehicles, street furniture, all at real sizes.
- Windows: real depth, frames and reveals, rooms behind them with furniture, blinds half drawn, curtains, different lamp colours and brightness, some dark. Never a flat lit panel.
- Materials: wear, stains under sills, patched asphalt, oil marks, gum, puddles in real low spots, dirty glass with reflections of the opposite side, chipped paint, rust. Nothing uniformly clean or uniformly glossy.
- Light: many small real sources with correct colour and falloff, shop light spilling on pavement, bounce light, haze around lamps in rain, a sky that is never pure black, no flat ambient fill.
- Scale and depth: at least four layers from kerb to skyline, far towers softened by air, landmarks at believable sizes.
- Life: traffic with lamps, people in groups at a distance, steam, flags or trees moving, lit vehicles interiors.
- Camera: real lens look: slight depth of field, restrained bloom on bright signs, motion blur, mild grain; no over-sharp edges.
Deliver a second still at street detail (10 to 30 m from the camera) to prove the near range.
- Tools/checkpoint.sh: set P992_COAUTHOR and P992_SESSION_URL to your own session's attribution.
- Never leave tools, packages or downloads in the repository: `git status` before each checkpoint.
- SCENE["weather"] words: broken-cloud clear dust heavy-rain mist overcast rain snow storm wet. SCENE["light"] words: day golden night twilight. Run `python3 Tools/prepare_scenes.py`: your place must say "ready". Events: Tools/SCENE_API.md (patch and branch); scenes with prepare() write spec.json for branch events.

## Shared fixes on main since 22:35 UTC (merge main, then remove your workarounds)
- Headlamps now light the road (dipped beam, set_state head=1): remove own beam lamps; check exposure where head=1 was already used.
- road.Surface.frame() is finite past segment ends; no slit where a lane closes; bridges no longer trench distant land; ground-cover tint is stable over laps; far mountains smoother (24 s build); aurora has folded curtains; setup fetches all skies and scanned plants.
- Buildings second pass is on main (22:42): tower floor plates, dressed shops, wear, theatre, gothic, courthouse, station. Call set_env(pixel=36/lens_mm/picture_width); gain about .3 by day; clutter=False where people walk within 1.3 m of fronts. Re-check your stills. Rebuilt people (lib/people2) are on main too.
- Traffic second pass is on main (22:55): 26 kinds incl. scooters, motorcycles, three-wheeler, ski bus; regional mixes changed, re-check your stills.

## Big saving on main since 23:15 UTC: merge it now
sky_blender.apply_haze now takes surfaces without light of their own out of Cycles light sampling (the haze emission had put every triangle into the light tree). Dubai measured 6.05 to 3.43 GB in a draft frame; a test scene rendered 2.5 times faster with the same picture. Merge main, then check: (1) no hazed material without own light is still "AUTO", also materials you haze yourself or copy later; (2) things that must light their surroundings (lamps, signs, lit windows near the camera) still do; (3) the same trap applies to any other emission you add to many triangles. Remove own workarounds.
- Redesigned supercars (wedge, hyper, GT, roadster) plus the classic racer are on main: allowed as passing cars and convoys from about 5 m, best moving. Damage and SpinOut available (World/SUPERCARS_API.md).

## Hero stores and landmarks on main since 23:55 UTC (World/STORES_API.md)
34 stocked shops with staff and customers (Tokyo, New York, Miami, Dubai, Amalfi, Nocturne, Alps, Norway) and landmarks (stone-tower suspension bridge, stepped tower with spire, screen corner buildings, tiled dome church, harbour rack houses, drying racks). Put them where the camera passes at 5 to 20 m, at least three per city lap: `st = stores.Street(name); s = st.add("deli", at, yaw); st.over(kit, style, s, floors=5)` BEFORE `st.build()`; `st.pose(frame)` before every frame. Watch memory; do not repeat a shop within a lap.
- CarWeather must be created while the body stands unturned (before Motion apply): it raises an "empty Crust" error if the car is already turned at frame 1. Fix pending in Effects/car_weather_geo.py.
- Memory: an object-level material override makes Cycles copy the whole mesh for every object. Share one mesh per material combination (share_slots in Locations/tokyo/loop.py): Tokyo's peak fell from 6.6 to 5.6 GB.

## Living-world details and camera look on main since 00:30 UTC 25 December
World/ambient*.py (39 effects: cloud shadows, drifting snow and sand, leaves, litter, steam, pigeons, flags, washing, window lights that change, blue light on facades, road wear) and Effects/camera_look.py. Add `ambient_places.dress(s, slug, clip, track_dir)` after building; sets exist for swiss-alps and dubai, so write a small set for your place in your own folder: 4 to 8 effects that belong there, subtle, viewed in place. Use the shared camera look so that all ten places feel shot with one camera; do not add your own grain (the pipeline adds it after interpolation).
- Tunnels: a straight link can leave its hill and run through open ground or be blocked by rock, which looks like an ordinary dark tunnel. Render a few frames between mouth and join in both clips and check that tail light and lamps stay visible.
- Heroes and creatures second pass on main since 00:40 UTC 25 December (World/HEROES_API.md has staging distances): acrobat, cape partner, watcher, hologram fish, colossus, dragon-like creature, giant glider, stone giant, falcon. Haze the event materials named there; transparent_max_bounces >= 32.
- Far mountains rebuilt on main since 00:50 UTC 25 December (World/TERRAIN_API.md section 5): `far_ring(...)` now erodes real ridges, gullies, beds and snow (Norway and Iceland looks are best). For a fixed Terrain it is opt in: `land.far_detail = True`. First bake 1 to 2 minutes and 2 to 2.4 GB, then cached. Compare with your present look before switching; `terrain_far.build` makes standing peaks above a cloud sea.
- Headlamps: every place uses head=1.0 at night and in tunnels, so that the shared dark tunnel sections match (Nocturne's first version used 0.3).

## FIRST PRIORITY since 00:50 UTC 25 December: REAL LIFE (user: "you're not done until they look like real life")
Events, extra stores and extra features wait. Work only on what makes your place look computer-made, worst first, until a stranger would take a crop for a photograph.
1. Look at your own hero at full size, in crops: near road, car, roadside, middle distance, far distance, sky. For each, name what gives it away and fix the worst. Compare with real photographs (Poly Haven panoramas are real photographs), not with your last version.
2. Usual suspects: flat grey road; even light without bounce and contact shadow; everything clean, new, straight and equally spaced; repeated plants, windows and people; soft smeared texture from too few samples or a strong denoiser; plain walls; flat lit windows; missing small clutter; wrong scale; over-strong blur.
3. Render your check crops at final sampling and 2560 px scale (use a border render), not small previews.
4. The car, the road surface and the camera look are being fixed centrally right now: merge main when they land; do not redo them.
5. In REPORT.md list the giveaways that remain. Never call a place finished because it looks good; say what still looks fake.

## Shared fixes, round 2, on main since 01:20 UTC 25 December (remove your workarounds)
- Link lamps exist for every lap (do not repeat them yourself: they would double); `build_link(match=loop_surf)` and per-frame `reveal()` keep a distant mouth the same in loop and link; `OUTSIDE` light of norway, new-york, iceland, dubai corrected.
- CarWeather works on a turned car; snow stays off the exhaust tips. Wet lane paint is no longer a mirror. Open coats no longer show black patches (8 of 52 cases remain). Cedars are dense; Elysium's full_cedars can go.
- Since 01:30 UTC 25 December: render time and memory are no longer limits (user's decision). Use the samples, detail, volumes and texture sizes that look most real; just keep each test render short enough to iterate.

## Real places on main since 01:50 UTC 25 December
Shared/REAL_PLACES.md has one page per real place (chosen real stretch, direction, what is seen, what locals would miss); World/GEO_API.md has the loader `geo.Place(slug)` (terrain, buildings with heights, roads, coast). Run `python3 World/geo_fetch.py <place>` first (needs osmium-tool and the pip packages listed there). Lay your route, terrain and buildings out from it. Known corrections: Amalfi drives WEST with the sea on the left and the domed church low by the beach; Tokyo is a wide divided road with a planted median; Ocean Drive runs south. Every string in Place.credits must reach sources.json.
