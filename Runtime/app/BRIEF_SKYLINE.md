# Brief: the far skyline of Miami (not started)

**Fault.** From km 3.95 of the Miami drive the towers of downtown should stand across the bay. They are missing: the app loads tiles only
to `radius` in `Runtime/app/core/presets.gd` (battery 900 m, balanced 1400 m, high 1900 m, ultra 2600 m).
The camera is not the limit (`chase_camera.gd`: far plane 12 km).

**Wanted.** Tall buildings visible to about 9 km in every preset, at almost no cost, with no visible jump when the real tile takes over.

**What exists**
- `Runtime/worldgen/API.md`, "Tile scene": level 3 is "beyond 1500 m, large houses only"; "Scenery tiles" are far tiles without roads.
  Check first whether level 3 can be thinned instead of making a new level.
- `buildings.json` of the built city: footprint, base, roof, top, storeys and style per building; setbacks are entries of their own.
- `Runtime/worldgen/godot/pack.gd` writes each tile's levels (`file`, `max_distance`, `bytes`, `triangles`).
- `Runtime/app/core/streamer.gd` loads and drops tiles by distance; `world_source.gd` answers `wanted()` and `lods()`.
- rt/light draws the air by depth after the sky, so far things should fade into it without any extra fog (check in the picture).

- Seen in the build of 25 December: `world.json` lists far scenery tiles whose level 3 already has `max_distance` 9000 (example: 61 triangles, 4 KB).
  So the data may already be there and only the app's `radius` keeps it out. Test that first; it could make step 1 unnecessary.

**Proposal**
1. Worldgen: per tile that has a tall building (start with top above 40 m) one mesh, one material, under 2,000 triangles. Outline and setbacks from
   `buildings.json`; windows as a texture, lit windows at night from the same random choice as the near level, so the pattern does not change.
2. App: a separate small list beside the streamer, not a larger `radius` (that would load streets and trees too). Loaded once at the start,
   kept for the whole drive, moved with the floating origin (`streamer.rebase` shows how), not counted against tiles near the car.
3. Hide a tile's far mesh while any level of the same tile is loaded that shows those buildings; fade by dither over a short distance.
4. No shadows, no probes at first; collision is not needed. Its own switch in `core/profile.gd`, so the Mac can measure it.

**Done when**
- Before/after pictures of the same view, day and night, at km 3.95 and from a causeway; compare the skyline with a free reference photograph.
- A drive past the change-over distance shows no jump, no double walls, no flicker (successive frames).
- Counts from `--profile` with and without it: triangles, draw calls, memory. Mac time only from the Mac.
- `godot --headless --path Runtime/app -s tests/run.gd` passes, with a test for the loading and the change-over.

**Owners.** Mesh and packing: worldgen. Loading and switch: app. Haze: light. Commands and `--km` / `--at`: `Runtime/app/API.md`.
