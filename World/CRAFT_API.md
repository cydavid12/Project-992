# Craft API (branch lib/craft): WORK IN PROGRESS, paused 2026-12-24, not ready to merge
Files: `craft_core.py` (mesh builder, materials, paths, `Wake`, `Plume`), `craft_rail.py`, `craft_water.py`, `craft_sheet.py` + `craft_sheet_water.py` (preview shots). Local frame +Y ahead, +X right. Pose depends only on the second t.

    import craft_core as K, craft_rail as R
    tr = R.commuter(scene.collection, K.Path([(0,-400,0),(0,0,0),(0,300,0)]), speed=17, start=335).set_lights(1)   # 0 day, 1 night
    K.animate(tr, fps=30)                      # frame 0 = second 0; for boats call it after water.animate

- Rail: `commuter, metro, freight, steam, tram(ghost=)`, plus `track(slab=, groove=, wires=)` and `viaduct(kind="concrete"/"stone")`. `path` may be a `K.Motion` with a speed table.
- Water: `fishing_boat, small_ferry, large_ferry, speedboat, yacht, sailboats, longship (coll, path, ocean, ocean_ob, ...)`, `seaplane(coll, touchdown, bearing, ocean, ocean_ob, t_touch)`. `ocean_ob` is the object from `ocean.build()`. The wake lowers the sea mesh under itself.
- Intended nearest distance: 25 m; small ferry and seaplane 40 m; large ferry 600 m. None is confirmed by a close render.
- Preview: `Tools/bl light World/craft_sheet.py -- <shot> [night] [back] t=5 w=640 s=12 out=<dir>`. `back` paints wrong-way faces red.

## State
Built and seen in small day stills (640-720 px, 12-16 samples): commuter, freight, steam, tram, fishing boat, both ferries, speedboat, longship, yachts, seaplane, slow wake from above. Metro on its concrete viaduct: seen in a back-face check and at night. Freight: also seen at night.
Measured: craft mesh 3-11 MB (three yachts 27 MB), peak process 0.67-0.85 GB, build 0.5-2 s rail and 6-16 s water including the sea, renders 20-80 s on 1 thread.

## Known faults, fix first
1. Speedboat, ferry and fishing boat: bow too blunt and square at the stem; fishing boat has a stray white triangle on the hull (cause not found).
2. Longship: sail stripes have saw-tooth edges (material chosen per triangle; cut along the stripe instead).
3. Speedboat and seaplane spray looks like smoke.
4. Steam: after the plume density change only the coaches were in frame, so chimney smoke is unconfirmed. Before it, smoke was far too thin.
5. Freight seed 2 showed mostly tank wagons; order odds changed since, not re-rendered.
6. Box-edge and roof face directions were corrected after the last rail renders; not re-rendered.

## Never checked
Any motion as a clip, 60 s loop closure, lights on boats, ghost tram, stone viaduct, fast (speedboat) wake (render timed out), foam drift against the wind, sails through a change of wind side, `apply_haze`, use inside a location scene.

## Next
Fix the faults, re-render rail, then mountain (cable car, cable, pylons), then air (helicopter, airliner, balloons, airship, delivery drones, drone show, rocket and plume, jet-wing smoke trail): **none of mountain or air is started**. Then the JPEG sheet in `Handoff/renders/craft/` and the final report.
