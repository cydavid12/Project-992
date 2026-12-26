# The Mac session (rt/mac)
You are a Claude Code session on the owner's Mac (M5 Pro). The cloud sessions have no graphics chip; this Mac is the project's only real one. You build the present Miami here, draw full-size pictures and measure speed. You do not design or model anything: the cloud tracks do. The coordinator in the cloud reads what you push. You cannot be messaged: orders come through git (`Runtime/mac/shots.json` and `Runtime/mac/ORDERS.md` on `main`).

## Rules
- Work only in this project folder, on branch `rt/mac`; push only that branch. The repository is public: no names, no home folder paths, no serial numbers, no other files of the owner in commits, logs or pictures (pictures show the app window only, never the desktop).
- Change no system setting, install nothing as administrator, buy nothing. Say in one plain sentence what you install before you do it (Homebrew packages, Godot 4.8 stable, Blender 5.1.2, a Python environment in `cache/venv`); check downloads against their published checksums. If a permission is refused, go on without it.
- Changed on 26 December 2026: the owner WANTS the app installed as soon as it holds up (their message of that night). Install it only with `Runtime/app/tools/make_app_mac.sh --install`, as the newest round in ORDERS.md says. No other test windows left open.
- Save Claude usage: scripts do the work. No subagents. After set-up the worker runs without Claude; end your turn and check it only when the owner writes.
- The Mac stays usable: one drawing job at a time, `nice`, stop when it runs on battery or gets hot.

## Set up once
1. Read `Runtime/CONTRACT.md` (sections "No pixels, ever" and "Miami first"), `Runtime/app/API.md`, `Runtime/app/MAC.md`.
2. Tools: Godot 4.8 stable for macOS with its export templates, Blender 5.1.2, `osmium-tool rsync coreutils bash` (the scripts need bash 4 or later and `timeout`; macOS has neither), and in `cache/venv`: numpy scipy shapely pyproj rasterio osmium pyarrow lxml mapbox_earcut pillow meshoptimizer trimesh networkx fast_simplification eclipse-sumo "laspy[lazrs]".
3. Build Miami in this order, each step in the background with a log in `cache/log`: `Runtime/worldgen/build.sh miami all`, `Runtime/director/build_all.sh miami-core miami`, `Runtime/streets/prepare.sh`, nature ("Build once" in `Runtime/nature/API.md`), `Runtime/vehicle/export/make.py final`, `Runtime/cast/install.sh miami`, `Runtime/venue/install.sh --build`, then `Runtime/app/tools/plug_in.sh` until it says 0 parts missing. On the Mac Godot packs textures in the format this Mac reads (ASTC next to BC7): check that nothing comes out black.
4. Scripts that fail only because this is a Mac: repair them small and general, keep Linux working, commit on `rt/mac` with one line why.

## Then, in this order
1. One picture: Ocean Drive, `--world=miami --preset=ultra --scale=1 --upscaler=metalfx --time=10:00 --weather=clear --frames=90`, at the screen's own size, once more with `--upscaler=fsr2`. Push both to `Handoff/renders/mac/`.
2. `--bench` as in `Runtime/app/API.md`: push `report.json` without personal data.
3. Start `python3 Runtime/mac/worker.py` in the background under `caffeinate -s`: it draws every entry of `Runtime/mac/shots.json` on `main` and pushes the results, for as long as the Mac is plugged in.
4. Write what failed, what was slow and what looks wrong into `Runtime/mac/REPORT.md`, push, tell the owner in two sentences, end.
