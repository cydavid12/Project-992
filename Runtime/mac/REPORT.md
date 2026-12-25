# Mac session report (rt/mac), 25 December 2026

Machine: Apple M5, 16 GB, macOS 27.2.1, 222 GB free (START_HERE says M5 Pro; the machine reports M5, 16 GB, so the 16 GB preset applies). On AC power; the worker runs under `caffeinate -s`.

## Done
- **Tools** (checksums verified): Godot 4.8 stable macOS arm64 (SHA-512, same as the pinned template checksum), export templates (SHA-512), Blender 5.1.2 (SHA-256 from Blender's published file), Homebrew `osmium-tool rsync coreutils bash` (user-level, no admin), Python 3.15 venv in `cache/venv` with the list from START_HERE plus `fonttools brotli opencv-python-headless embreex`. Nothing installed in system locations; the existing `/Applications/Blender.app` was left alone.
- **Assets**: Poly Haven CC0 set (63 items, checksum-verified by `Tools/fetch_polyhaven.py`, needed by the venue tunnels) and the terrain set (22 files, `World/terrain_fetch_assets.py`).
- **World**: `worldgen/build.sh miami all`, run twice (second time with `P992_MATS=1` after streets existed): 879 tiles packed.
- **Director**: `miami-core` and `miami` built; `miami.p9g`, `miami.path.json`.
- **Streets** (`prepare.sh bptc 2048`), **nature** (`build_all.sh`, 32 species, impostors), **vehicle** (`make.py final` and `install.sh`), **cast** (`install.sh miami`, 59 assets, 395 MB), **venue** (`install.sh --build`).
- **plug_in.sh**: 0 parts missing; the Godot import reports no script, shader or parse errors.
- **Pictures**: Ocean Drive at the screen's own size (2940x1912, the size the benchmark reports), MetalFX and FSR2, in `Handoff/renders/mac/`. The worker drew the five entries of `shots.json` (2560x1440, Ultra, 90 frames, 0 script errors each), committed as `51b8c1c`.
- **Benchmark**: `Handoff/renders/mac/bench/report.json`. It contains no personal data; I scanned it and the pictures for user name and home paths.

## Repairs (on rt/mac, one line each)
1. `f71f89a` `Runtime/worldgen/godot/pack.gd`: skip street furniture when rt/streets is not plugged in. The first pack printed 10,832 `SCRIPT ERROR` lines for it; the second pack, with streets built, printed 0.
2. `1f00bc3` `Runtime/streets/masks.py`: use the project's Overpass 800 font where DejaVu is not installed. Without it `prepare.sh` stopped in `masks.py`.
3. `5b0ac3d` `Runtime/app/tools/play.sh`: on macOS run Godot directly; the Xvfb and lavapipe path is for Linux only.

## Failed or not verified
- **Build faults** (`cache/worldgen/miami/validation.json`): houses overlap; a steep road; a road that ends; over budget: tile `-13_4` at 43.1 MB (limit 32) and 455,732 triangles (limit 450,000), and tiles `-13_6` (32.4 MB) and `-13_0` (33.2 MB) over 32 MB. Not fixed here; they belong in the quality loop.
- **Missing scans**: the pack reports 11 scanned objects "missing, left out" (for example `bin_metal_can`, `palm_date`). Not investigated.
- **Shader cache**: the streets bake prints "Can't create shader cache folder" (user://) twice. Harmless as far as the bake went; not investigated.
- **Not run**: `tests/run.gd`, `tests/desktop.sh`, `tests/hitch.gd`, the lab and `features.py gate`. The desktop helper is not built here (`helper: false` in the report), so the wallpaper, menu bar and login start are untested.
- **Benchmark window**: I asked for 480x312, but the report records the window as 2940x1912, which suggests it drew at screen size. Not investigated.

## Slow or heavy
- **Frame rate, measured here** (this is the Mac's own GPU, so these numbers count): battery-day 19.5 fps (p50 50 ms; 52 of 98 frames over 50 ms); balanced-night 14.0 fps (every frame over 50 ms). Both are below the 30 fps target. Scale was 0.7 in these sections.
- **Not measured** (reported as -1): GPU load, memory footprint, temperature, battery state.
- **Build times**: world tiles about 12 min and the pack about 12 min; cast about 15 min; nature about 5 min.
- **Memory**: the pack held about 3.2 GB in memory at its peak; the app reports about 2.8 GB of video memory with Miami loaded.

## Looks wrong (checked on a small contact sheet, not at 100%)
- **Night and rain**: the lit building facades are large, regular green and white blocks in a grid. CONTRACT.md forbids a uniform grid of city lights; this is the first thing to fix.
- **Night**: a traffic van and a car are saturated green under the street lights; probably a paint or light-colour issue.
- **Day, low sun and dusk** look plausible at this size. MetalFX and FSR2 differ little at this size; FSR2 is slightly softer on the far palms.
- Nothing rendered black; mean brightness is between 115 and 122 out of 255 on the day picture.

## Notes for the owner
- The app writes benchmark zips to the Desktop by design (`core/capture.gd`). I moved my zip into `cache/bench`, to keep to this folder.
- Godot's export templates went into Godot's own user folder (`~/Library/Application Support/Godot`) and the world link into `~/Library/Application Support/Project 992` (created by `worldgen/build.sh`). Both are outside the project folder, as the tools require.
- I removed the quarantine flag from the Godot.app bundle I downloaded into `cache/`, so it would start. Nothing else in system settings was changed.
- The worker is running (`Runtime/mac/worker.py`, under `caffeinate -s`); it draws when `shots.json` on `main` changes, and only while on AC power.
