# Runtime contract (Operation 48, started 2026-12-25 01:40 UTC, deadline 2026-12-27 01:40 UTC)
The wallpaper becomes a REAL-TIME simulation. Prerecorded film is a fallback only. One engine: **Godot 4, latest stable**, Forward+ on Metal (MIT; can be exported to a macOS app from Linux; scripts run headless). Unreal is not used: it cannot be built for the Mac from these Linux machines. The Blender/Cycles pipeline stays as the offline asset factory and as the photographic reference.
Target: Apple M5 MacBook, 16 GB, 30 fps at the Balanced preset, about 100 GB storage.

- Units metres, Godot axes (Y up, -Z forward). Geographic data comes from `World/geo.py` (`geo.Place(slug)`), local metres, converted once by the worldgen tools.
- Folders and owners (one branch each, `rt/<name>`; edit only your own; main is merged by the coordinator):
  - `Runtime/app/` runtime: Godot project, scenes, presets, wallpaper window, export, performance capture. Entry scene `Runtime/app/main.tscn`.
  - `Runtime/worldgen/` city factory: geodata to streamed tiles (`Runtime/app/world/<slug>/tile_x_y.*` built into cache, not git), buildings, roads, furniture, vegetation, LODs.
  - `Runtime/director/` world director: road graph, route planner, traffic, weather, clock, persistence, headless long-run tests. Pure scripts under `Runtime/app/director/` at run time.
  - `Runtime/vehicle/` car: export of the Porsche from `Vehicle/` to glTF with baked PBR textures and LODs, paint shader, wheels, steering, suspension, lamps; traffic cars export.
  - `Runtime/ocean/` water: wave physics, shore, foam; also the offline ocean for Cycles.
  - `Runtime/lab/` visual quality lab: fixed cameras and seeds, captures, defect detection, scoring, comparison with photographs.
- Interfaces between tracks are plain files documented in `Runtime/<name>/API.md` (keep them short). If you need something from another track, write a stand-in behind the same interface and say so.
- Generated assets and downloads go to `cache/`, never into git. Every third-party asset gets a row in `Runtime/ASSETS.csv` (source, creator, licence, attribution, changes, texture size, triangles, LODs, size). Free and correctly licensed only; a paid asset needs the user's authorization through the coordinator.
- No placeholders presented as finished, no invented measurements. No GPU here: pictures come from a software rasteriser and frame times measured here mean nothing for the Mac; say so. Real performance is measured on the Mac only.
- Save with `Tools/checkpoint.sh` after every finished step (set P992_COAUTHOR and P992_SESSION_URL).

## Technical details (runtime track)
- Engine: Godot **4.8 stable** (10 December 2026), Forward+, Metal on the Mac. Install with `Runtime/app/tools/setup_linux.sh`; checksums are pinned there.
- How each track plugs in, how to run and take pictures here: `Runtime/app/API.md`. State of the Mac app: `Runtime/app/MAC.md`.
- Pictures here come from Mesa lavapipe under Xvfb (real Forward+ renderer on the processor). `--headless` runs logic only.
- World positions are 64-bit numbers in dictionaries; the app draws relative to a moving origin.
