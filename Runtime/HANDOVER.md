# Handover: finish Project 992 (25 December 2026, evening UTC)
You take over the whole project as lead. This file is the owner's whole wish and the true state. Read it fully, then `Runtime/LOOK.md`, `Runtime/CONTRACT.md`, `Runtime/TEAM_B.md` (its job list, not its sharing rules: those applied to a second team; now you own `main`), and the last 40 lines of `Shared/STATE.md`. The first big prompt, with ten places and every feature, is written down row by row in `Runtime/FEATURES.csv` (467 rows).

## What the owner wants
- A private live 3D wallpaper for their Mac (Apple M5, 16 GB, 2940x1912, macOS): installed once, it starts and runs offline behind the icons. NO menu, no test app: the finished app only. Opening it a second time shows a tiny panel: Sound, Pause, Quit.
- A silver Porsche 911 GT3 RS (992, Weissach package), plate RXK 723, drives by itself, seen by a chase camera from behind. Nobody steers.
- VERSION ONE: the set 29.8 km Miami route, about one hour a lap: Ocean Drive, MacArthur Causeway, downtown, Brickell, Wynwood, Julia Tuttle Causeway, Collins. The real city: true streets, bridges, heights, trees, landmarks. Other nine places and the 90 to 110 km Miami route with I-95 come later as updates.
- Every lap different: light and time by the Mac's clock, weather in Miami's true proportions changing slowly, traffic, people, events, lanes, speed. Fast on the causeways (to about 70 mph), slow cruising in town.
- ALL features stay: events (rare exotic cars, police stops, boats, dolphins, planes, performers, thunderstorms, fireworks on their days and more), occasional crashes of OTHER cars with real physics; nothing passes through anything; the Porsche is never hit and never runs a red light; start show; birthday; reactions to battery, heat, sleep; sound. "Not one can be missing."
- THE LOOK, above everything: full realism, never a game, "nothing is done until it is insanely photorealistic". Never pixelated, never clay. The owner's lists are in LOOK.md: real shapes, base colour, texture, shading, light, weather; depth in asphalt, soft shadows on every car, pavement and house, edge wear, real clouds, reflections, ripples, god rays, heat haze, motion blur on moving things (the Porsche sharp), grading. The style target (a public driving video of an open-world Miami, eight points) is described there: match the feel, copy nothing.
- Only what the camera sees must be perfect; build nothing unseen. Live 3D stays (recorded laps only as a last fallback).
- 30 pictures per second, smooth first, then as sharp as the Mac allows.
- Tests: no long ones. Bar for version one: installs, starts, one full lap by day, dusk, night and rain without a crash, sleep and wake, quits cleanly, one night left running.
- Messages to the owner: short, plain words, honest; pictures full size; no questions that a sensible default answers. Estimated ready: 3 to 7 January 2027.

## Where it stands
Works: the whole route from open data and laser scans (600-tower skyline, 3,871 roof heights, true bridges, about 20,000 real trees), driving and traffic (0 contacts in weeks of simulation), app without menu, day, dusk, night, rain, 142 logic tests pass. The Mac's pictures `Handoff/renders/mac/r2_*.jpg` are the best yet and show the state BEFORE skyline, murals, new walls, glass, new bridges, contact shade and speed cuts.
Not good: SPEED (last table 8 to 14 pictures per second with timing marks on, 68 to 118 ms on the GPU, target 33); the Porsche smears while driving; streets under trees far too dark (exposure ignores shade at the car, about 1.5 stops); causeways flat and pale; asphalt even and sandy; few cars and people; towers at km 8 like white grids; landmarks missing at km 8.8 to 10; plants blinked in older builds, not proven gone; no score yet for the new build (last: 25 to 49 of 85, target 81).
Never tried together in the engine: everything merged on 25 December after 17:00 UTC. The Mac's ROUND 3 does that (`Runtime/mac/ORDERS.md`); its results arrive on branch `rt/mac` in `Handoff/renders/mac/profile_3/` and `r3_*.jpg`. The owner starts every Mac round by hand with a text you give them; do not build self-updating.

## Saved, not merged (branches on GitHub; look, test, then merge or drop)
| Branch | State |
|---|---|
| gk/water | finished, looks good by day: flow map round piers, rain on the bay, true puddle waves. Touches ocean_gpu.gd, which got the crash fix on main: merge by hand |
| gk/air | finished: sun shafts and heat haze in the lens pass; light tests not run |
| gk/surface | parallax road: hardly visible, costs time; probably drop |
| gk/grade | unfinished: contrast, exposure, clouds toward the target |
| gk/cheap | unfinished: cheaper house shaders, for speed |
| gk/wire | unfinished: trees, posts, rails, parked cars connected to `solids.gd` |
| gk/life | unfinished: real shapes for birds, boats, dolphins, planes (then switch ON in `Runtime/cast/godot/miami.gd`) |
| gk/street | unfinished: parked cars, traffic numbers, people, clutter |
| gk/traffic | unfinished: smoother traffic; two clean 7-day runs, then make it the default (`next_traffic`) |
| gk/ship | unfinished: installer and first start |
| gk/sharp | just begun: keep the Porsche sharp |
| gk/trees | only a film test tool for blinking plants |
Asphalt colour and wear: not begun; brief there. All briefs: `Runtime/teamb/briefs/`. Teams' own notes: `Runtime/app/OPEN.md`, `Runtime/worldgen/NEXT.md`, `Runtime/facades/NEXT.md`, `Runtime/light/NEXT.md`, `Runtime/streets/HANDOVER.md`, `Runtime/director/HANDOVER.md`, `Runtime/nature/API.md`, `Runtime/vehicle/API.md`, `Runtime/tech/LICENCES.md` (18 faults to clear before shipping), `Runtime/skyline/API.md` (must be plugged into res:// before packaging: `briefs/skyline_plug.txt`).

## Order that makes sense
1. Read the Mac's round 3: crash, speed, what looks wrong. Speed first: plants (pre-pass), opaque pass, lamps at night, full-size effects.
2. Sharp Porsche, exposure under trees, contrast and clouds; merge gk/water, gk/air, gk/cheap, gk/grade when good.
3. Asphalt, downtown and Brickell fronts, landmarks, cars seen close, calm plants, full streets, small life, solid world wired.
4. Every Miami row of FEATURES.csv proven or honestly open; sound; weather in motion; licence faults.
5. Independent score of all route views beside photographs; fix the ten worst; repeat until the look holds.
6. Package, install steps in plain words, the short test above, delivery.
A Mac round after each big merge; two rounds a day if the owner can.

## Tools and facts
- Build: `P992_MATS=1 Runtime/worldgen/build.sh miami all` (about 640 tiles), `Runtime/app/tools/plug_in.sh`, tests `godot --headless --path Runtime/app -s tests/run.gd` (plug in first: old plugged copies give false errors). Save with `Tools/checkpoint.sh "message"`.
- `Runtime/lab/features.py`, `Runtime/lab/same_spot.py` (real photograph for a view; needs a Mapillary key in the environment), `Runtime/reference/calibrate.py`, `likeness.py` (before and after only).
- `aerial.glsl` last imageStore must keep `imageLoad(img, px).a` (root of the old ghosting). Shader outputs on Metal must be initialised (green windows).
- Software-renderer pictures never prove speed or Metal.
- The first team kept seven agents going and burned a quarter of a week's limit in ten hours; long conversations are the costly part: one job, one fresh agent, short brief.

## Rules that never bend
Those at the end of `Runtime/TEAM_B.md`. In short: no purchases, credits or paid inference; no limit, filter or refusal worked around; only free licences, nothing from games, photographs never as textures; public repository, so nothing private in it; no invented results; no weakened tests; no change to macOS security; work only in this repository; no pull requests unless the owner asks; stop only what you started.
