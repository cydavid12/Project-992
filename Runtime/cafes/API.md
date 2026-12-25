# Cafe terraces
Parasols, tables, chairs, tableware, menus, chalk boards, heaters, planters on Ocean Drive, Collins Avenue and in front of worldgen's restaurants.
```
Runtime/facades/build.py      each front's list -> field "terrace" of cache/facades/<slug>/<id>.json (fx/street.py hands things to place.py instead of drawing triangles)
Runtime/worldgen (wg_tiles)   its own houses' parasol places -> field "cafes" of tiles/rec_*.json (Miami only; other places draw them as before)
Runtime/cafes/collect.py miami   both -> cache/worlds/miami/terraces.json (called by facades/install.sh and app/tools/plug_in.sh)
Runtime/app/cafes/            terraces.gd (the node), houses.gd (rules, plain data), kit.gd (models and patterns, drawn by code at start), 3 shaders
Runtime/app/tests/cafes.gd    godot --headless --path Runtime/app -s tests/cafes.gd        Runtime/cafes/test/shot.gd: pictures without the city
```
- Row: `[kind, x, y, z, yaw, width scale, height scale, colour, second colour, extra]`, see `place.py`. House: `{id, at: [x, y, z] world, items}`.
- States by house, hour, weekday and weather: open, half cleared (parasols folded, chairs turned over on bare tables), shut (tables in pairs head to head, chairs in stacks of 3 to 6).
  Opens 7:30 to 10:00, closes 23:00 to 0:30 (Friday and Saturday to 2:00). Wind over 10.5 m/s folds, over 14 m/s or a cloudburst shuts. Rain: tables in the open are cleared. Under 17 degrees: patio heaters, lit.
  A house changes only out of the picture (behind the camera or beyond 230 m), or at once after a jump.
- `terraces.seats(p, r)` -> `[{id, p, yaw, table}]`: chairs that guests can sit on now (world metres; the chair looks to its table). For Runtime/cast.
- Off: `--no-cafes` (nothing drawn), `--profile --switches=cafes` (its cost), `P992_BAKED_CAFES=1` for `build.py` (the old baked triangles).
- New kind: a function `_<kind>(level)` in kit.gd and a line in `KINDS`; new material class: a line in each table of cafe.gdshader.
