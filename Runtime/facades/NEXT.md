# Fronts: what is left (hand-over, 25 Dec 2026)

Paused on the coordinator's order. This is a cold-start brief. Read `API.md` in this folder first
(kit, hook with worldgen, budgets, known faults), then `Runtime/CONTRACT.md` ("No pixels, ever").

## How to build and look
- Fronts: `python3 Runtime/facades/build.py miami` then
  `GODOT=$PWD/Runtime/worldgen/godot/draw.sh Runtime/facades/install.sh miami` (never plain headless Godot for tiles).
- World round it: streets `Runtime/streets/prepare.sh`, nature `Runtime/nature/build_all.sh`,
  `Runtime/app/tools/plug_in.sh`, `P992_MATS=1 Runtime/worldgen/build.sh miami first`.
  Python modules needed: fonttools, brotli, trimesh, fast_simplification, scikit-image, opencv-python-headless.
- Picture: `godot/shot.gd` (see `view.sh`, `shots.py`). Review rule: one view, 2560x1440, preset ultra,
  scale 1, 48 or more frames, full light (`env -u P992_LIGHT`; `P992_LIGHT=test` is the cheap level).
  Day and night in separate runs. Compare with the real picture of the same spot
  (`Runtime/reference/mapillary.csv`, `calibrate.py check --json`); photographs never enter git.
- Save: `Runtime/facades/save.sh "message"`. Pictures under `Handoff/renders/calibration` and reports under
  `Runtime/reference/reports` need `Tools/checkpoint.sh` directly (save.sh reverts them).
- Rules: all names, signs and artwork invented; no real hotel names, logos or copied works.

## Order of work (points from `Runtime/lab/SCORE_miami.md`)
1. **Wynwood murals (km 17 to 19.5 of the set path, 11 points).** Not started. There is not one painted wall.
   About 25 large murals of our own design (no copies of real works, no artist names), painted on real
   wall sizes taken from the map footprints, some worn and sun-faded, with street-art clutter
   (tags, paste-ups, stickers on doors and shutters), roller shutters, low one- and two-storey warehouses.
   Suggested way: a new place file `places/wynwood.py` with a `warehouse` kit (parapet, loading doors,
   shutters, roof units), murals drawn by code into a mural sheet like the sign sheet (`fx/street.py: Signs`),
   one new shader `mural.gdshader` (paint over the stucco relief, wear and peeling by a mask, dirt at the foot).
   Only the side the car sees along `Runtime/director/paths/miami.json`.
2. **Downtown and Brickell fronts (12 points).** Not started. Worldgen's towers repeat one flat window tile.
   Wanted: deep balconies with glass rails, blue-green glass that mirrors sky and neighbours, stone bases with
   steps and entrances, along the side the camera sees. `places/mimo.py: mimo_slab` (faces ribbon, balcony,
   grid; `side_front`) is the nearest start; a tower kit needs podium, entrance canopy and curtain wall.
3. **White side wall on Ocean Drive** (`ocean_day.jpg`, right): give it what the photograph shows there.
   `side_front` exists since the 12th Street work; use it on that building.
4. **Umbrellas** (`fx/street.py: umbrella`, `cafe_rows`): canvas with seams, sag and light shining through;
   tables' shade on the paving.
5. **Ground rising along a front** (Collins bridge approach): the ground floor is cut by the slope; step the
   base per bay.
6. **Collins Avenue 26th to 41st Street**: worldgen's box now covers it; `places/miami.py: _collins` stops at
   y 2600; extend, and check canopy, pylon and roof sign of `mimo_slab` from the front.

## State of the last job (dusk faults)
See "Known faults" in `API.md` for what was finished and what was only seen in a cheap test shot:
string lights on palms, light pools per hotel on the pavement, sign sheet that grows, night check of the glass.
Also open: the block across the street with a chessboard of lit panes is worldgen's house; who gives it
rooms was to be agreed with rt/worldgen and has not been.

## Do first: fronts against the merged worldgen
Main's worldgen now has laser heights and splits houses into `#1`/`#2` parts. That changes 13 hand-specified
fronts (for example HALCYON 15 to 9.5 m, ALCIONA 31 to 16 m plus parts). The specs in `places/miami.py` and
`replace_miami.json` are still the 98-front state from before that merge, and all pictures are from that world.
With the new `buildings.json`, `build.py miami` builds 103 fronts without error, but heights, storeys and
the parts were not looked at and the tiles were not rebuilt. Rebuild worldgen's buildings, check each hand
spec against its new height, then install and look.
The full-light dusk picture of the present state is owed too: `dusk_12th.jpg` is one commit behind
(bulbs still circle off the leaning palm trunks there; fixed since, seen only in the cheap test shot).
