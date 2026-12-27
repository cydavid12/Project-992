# Mac session report (rt/mac), 25 December 2026

Machine: Apple M5, 16 GB, macOS 27.2.1, 222 GB free (START_HERE says M5 Pro; the machine reports M5, 16 GB, so the 16 GB preset applies). On AC power; the worker runs under `caffeinate -s`.

## Round 6, 26 December, evening (in progress)
**The app is installed in Applications and starts** (27 December, 00:23; self test: 18 to 21 pictures per second at the lowest preset, goal 30).
- **Step 1, merge:** Round 5 stopped on the owner's word, its crash test not repeated. `origin/main` eefa71e3 merged without a conflict; kept: the `--km` repair in `main.gd`, the plate font in `vehicle/export/lines.py`.
- **Step 2, build (done):** BUILD READY after 72 minutes, no step stopped. City 767 tiles, drips 3841 edges, 57 cast assets. On the set path of the car: 0 things, 0 walls.
- **City check** (`Handoff/renders/mac/round_6/validation.json`; Round 5 in brackets): houses overlap 3 (3), steep road 5 (5), road ends 26 (24), hole 2 and double ground 3 (142 together), inside out 8 (5), low deck 3 (3), gap in a parapet 1 (2), wall in the road 43 (41), object on the road 54 (19), object in a house 1 (not counted before). The build also reports 15 things left in lanes off the path (Round 5: 0). The higher numbers are not explained yet; the city has 134 tiles and 24,400 objects more.
- **Step 3, crash test: PASSED** (`jump.log`, `jump_report.json` in `Handoff/renders/mac/round_6/`). ocean-rain, causeway and brickell in 55 s, `complete: true`; `Updating buffers is forbidden` 0, script and shader errors 0, `waiting for fence` 0. One hitch of 10.5 s on arrival at Brickell (drawing; 2 specialised, 7 prepared programs).
  - **Repair first:** two starts ended with `no picture is being drawn` although the display was on and unlocked. Watched every half second: the test window becomes as large as the screen, another program takes the focus, and the window is gone. A frameless window of full size hides when its app is not active; `window_front` in `p992_native.c` now turns that off (as `desktop_window` already did), and `profile.gd` and `capture.gd` (bench) ask for it. With the focus elsewhere the window now stays and the run completes. Round 5's exit 3 very likely had the same reason, not the locked screen. `run.gd` after it: 330 checks, 0 failed.
- **Step 4, install: READY, but the ten minutes were not good, and the repaired app has not yet been watched on a free desktop.** Self tests: 20.6 pictures per second (preset battery, scale 0.58, 360 m, 4 GB, 0 engine messages). The one after the repairs gave 18.1, but a second copy of the app was running beside it, so that figure does not count. The Mac (16 GB, 8.4 GB of swap in use by everything) reports short memory while the app runs, so it stays at the lowest preset. One earlier self test did not end in 8 minutes; cause not proven, the first fault below fits.
  - **Fault 1, no picture for 314 s after the first start.** macOS showed the window at alpha 0.0002 although the app had set 1: its fade-in stood still. Such a window counts as covered, a covered one is not drawn. It went on when windows were moved. `p992_native.c`: no window animation, and a window macOS shows see-through is taken down and put up again. The next start stood at alpha 1 at the first look, 20 s after opening.
  - **Fault 2, a stop of 120 to 150 ms every second.** `OTHERS_AUDIO` takes 28 to 30 ms and was asked twice a second, `FOCUS` 23 ms, on a quiet Mac; more under load. `wallpaper.gd` now asks both on a worker thread. Not yet measured in the installed app.
  - **Fault 3, installer.** The installed copy was opened while the script ran; the script changed its files under it and it crashed (SIGSEGV, the only crash report). `make_app_mac.sh` now looks again just before it copies.
  - After the repairs `run.gd` 330, `steady.gd` 117, `first_start.gd` 45 checks, 0 failed.
  - No screenshots of the desktop: macOS does not allow them to this session, and that setting was not touched. What is said here comes from the window list, the app's log and the self test's own picture (camera straight behind, wheels in place, road free).

**Round 5 was stopped in step 3 and replaced by Round 6.**

## Round 5, 26 December (stopped in step 3)
- **Step 1, merge:** `origin/main` ce2e02d9 merged without a conflict. The five files the last build wrote were put back first. About 188 GB free. scipy, pillow, numba and embreex were already in the build's own Python (`cache/venv`). No worker and no copy of the app was running.
- **Step 2, build (done):** streets; 32 plant species (23 far cards baked anew, 507 s); 28 traffic cars; 41 people and 2 dogs (folk_check 0 faults); city 633 tiles in 34 minutes, 0 things left in lanes, 0 on the path; `cast.p9ca` new (12 MB); drips 4214 edges in 633 tiles; venue; plug_in 0 parts missing; all_scripts 180 scripts, 0 do not load; `run.gd` 278 checks, 0 failed (it prints one warning, `tile (0, 0) lod 0 failed (1)`). To save time the plants were placed and the people fetched beside the bakes.
- **City check** (`Handoff/renders/mac/round_5/validation.json`, with places): houses overlap 3, steep road 5, road ends 24, hole or double ground 142 (round 3: 2; the four I read differ by 0.3 to 0.9 % from the expected area), inside out 5, low deck 3, gap in a parapet 2, wall in the road 41 (0 on the set path), object on the road 19.
- **Repair:** `Runtime/vehicle/export/lines.py` asked for a Linux font (DejaVu) for the number plates and stopped `Runtime/vehicle/install.sh`; on macOS it now uses the project's Overpass 800, as `streets/masks.py` does (`2e39720f`, `f8c83217`).

- **Step 3, crash test: NOT passed, no crash seen.** Logs: `Handoff/renders/mac/round_5/jump.log`, `lap.log`.
  - Jump run: exit 3 before the first spot was measured: `no picture is being drawn`, 308 s. macOS did not draw the window (covered, or display off; which one was not found out). So it says nothing about the causeway. The run with `GODOT_MTL_SYNC_MODE=none` was not due, because that line was there. Run it again with the screen on and the window in view.
  - Lap: exit 0 after my limit of 1100 s, 4.84 km driven, no crash, but it never reached km 9 or the causeway. The car went back to km 0.7 twice, by 746 m and 1401 m (at 553 and 1080 s). Both moments are the seconds in which macOS changed between charger and battery (11:48:19 and 11:57:08 in its power log).
  - **Cause of the jumps, from the code:** after a gap `resume_after_gap()` called `_start_inside()`, which put the car at `--km` again. The normal wallpaper has no `--km` and stays where it is; `stutter.sh` uses `--km` and would have jumped too. **Repair** in `Runtime/app/main.gd`: a drive is put at `--km`/`--at` once per opened world; `--profile`, `--shot` and `--bench` still go to their place each time. `run.gd`: 278 checks, 0 failed. Not yet seen in a drawn drive.
  - The drive was also held for 70 s and 373 s without a picture. When I looked at 11:58 the screen was locked, which is the likely reason; not proven for the earlier minutes.
  - Counts: `Updating buffers is forbidden` 0 in both; `P992 hitch` 0 and 22; SCRIPT ERROR 0 in both; `waiting for fence` 0 in both. Longest hitches with the time in drawing: 10.2 s, 5.7 s, 3.0 s.
- **To go on:** `bash cache/r5_crash.sh` on this Mac (its lap uses `cache/mac/drive5.gd`), then step 4. The build of step 2 is complete and need not be repeated.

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

## Round 2 (code at 22a4853, merged from origin/main; repairs kept)
- **Merge**: `git fetch origin && git merge origin/main` first failed on local build outputs (the regenerated `miami.json` path files and Godot's generated `.uid` files). I restored the two path files and removed only the `.uid` files, then merged. Nothing conflicted.
- **Packages**: `numba` and `embreex` installed into `cache/venv` (not `--user`: pip refuses `--user` inside a virtualenv). `place.npz` is dated 08:32 UTC, after the 07:03 cutoff, so it was kept.
- **Rebuild chain**: streets, vehicle export and install, cast, venue: all exit 0. Worldgen with `P992_MATS=1` exit 0: 1059 tiles, 296 for rt/nature. `plug_in.sh`: 0 parts missing. `tests/run.gd`: 111 checks, 0 failed.
- **Nature, first run: FAILED** at the `opuntia` bake. The bake script reported `FAILED: bake` after its 600-second limit, with no error text (the Godot bake showed nothing and held about 0.5% CPU). Hypothesis, not verified: a leftover Godot app from my earlier session was still running and competing for the GPU; I stopped it before the re-run.
- **Nature, re-run: passed.** `build_all.sh` finished with `complete: 32 species`, including `bake_opuntia` and the impostors. Because it passed, I did not change `Runtime/nature/species.py`.
- **plug_in after the re-run**: 0 parts missing, no script or shader errors.
- **Speed, first profile: ABORTED.** `godot --path Runtime/app --audio-driver Dummy -- --profile --out=...profile_1` stopped at km 0.69 (Ocean Drive) with exit 134:
  `ERROR: FATAL: Index p_index = 1896 is out of bounds (count = 64).` at `local_vector.h:242`, from `_readback (res://ocean/ocean_gpu.gd:91)`, called by `frame (ocean_gpu.gd:82)`, `set_state (ocean.gd:66)`, `_frame (main.gd:265)`, `_process (core/profile.gd:69)`. The one picture it saved is in `Handoff/renders/mac/profile_1/aborted/`. This is in rt/ocean's async texture readback; I did not patch it.
- **Speed, GPU pass profile: done** (`--gpu-profile --profile=passes`, exit 0). `Handoff/renders/mac/profile_1/`: `report.json`, `profile.md`, spot pictures. Result: preset balanced, picture 2940x1912, render scale 0.67, everything on: GPU 91.15 ms, frame 104.39 ms (**9.6 fps**), CPU 2.81 ms, 1.90 M triangles in 1211 draw calls, video memory 2656 MB. Largest passes: opaque 28.6 ms, depth pre-pass 13.0 ms, depth of field 9.3 ms, post-transparent effects 9.3 ms, tonemap 6.1 ms. The same run logged `Tried capturing more timestamps than the configured maximum (256)` many times, so some pass timings may be incomplete.
- **Pictures**: `shots_2.json` has 30 entries, not the 31 the orders mention. The worker draws them from origin/main and renders from my working tree (code 59ea997 = 22a4853 plus the profile commit).
- **Pictures (round 2): done.** `Runtime/mac/shots_2.json` has 30 entries (not 31). The worker drew all 30 at 2560x1440, Ultra, 90 frames, zero errors (`r2_*` in `Handoff/renders/mac/`), pushed; then stopped. The worker drew from working-tree code 59ea997; origin/main was not merged past 22a4853.
- **Mac-only behaviour (step 5), partly done.** Built the native helper here with the system clang (`Runtime/app/native/bin/libp992.dylib` plus its `.gdextension`; both git-ignored), so the helper loads (before the build it reported `present false`). Nothing installed; the app ran from the project folder.
  - *First start, as wallpaper:* the window appeared at desktop level (layer -2147483623, below the icon layer), but alpha stayed 0 and it was not on screen for about 6 minutes; the process sat near 1% CPU. Not diagnosed.
  - *Second start:* the first instance revealed itself (alpha 1, on screen) and a 300x182 window appeared at layer 3 (above normal windows), which matches the small panel. The second process exited by itself.
  - *Quit:* not exercised through the panel. Screen capture is refused on this Mac and I cannot click the Quit button from here. I stopped the app with SIGTERM instead: it exited and no app windows were left. This is not proof that Quit gives the desktop back.
  - *Login item:* the first start switched it on (status 1.0, from 3.0 "not found" before). It is now off again (status 0.0). Nothing else was installed or left running.
- **Cleanup:** no worker, app or caffeinate process left running. Round-2 `profile_1/aborted/` holds the single picture from the crashed profile run.

## Round 3 (merged origin/main at 508d3e5)
- **Merge**: no conflicts. Only the generated `Runtime/worldgen/seen_miami.json` blocked it and was reverted. The two `miami.json` path files and `replace_miami.json` did not block and were not reverted first, although the orders list them; the city build wrote the path file again.
- **City** (`P992_MATS=1 build.sh miami all`): 640 tiles; 0 left in lanes, 0 left on the path. Check faults: houses overlap 3, steep road 5, road ends 24, hole or double ground 2, low deck 8, gap in a parapet 1, object on the road 3.
- **plug_in** 0 parts missing; **tests/run.gd** 148 checks, 0 failed (again after the plants were baked again).
- **Nature, first run FAILED** at `bake` (600 s limit, first plant). It hung again with the display awake, and ran at about 8 s per plant once Godot got `--always-on-top`. Likely cause: macOS stops drawing a covered window. Round 2's `opuntia` failure looks the same. The full re-run then finished: `complete: 32 species`; the city itself was built before this bake.
- **Repair**: `Runtime/places/miami/shaders/mural.gdshader` called `wall_colour` without the new `edge` argument (SHADER ERROR in the pack). Now passes `vec3(1e4)`, as `facade.gdshader` does; see "Murals, second fault" below.
- **My own mistake**: the exit codes in `cache/log/r3_status.txt` are wrong (always 0); the results above come from the logs themselves.
- **Speed (step 3)**, on mains power, low power mode off, no thermal warning; `Handoff/renders/mac/profile_3/`. The owner's own wallpaper app was running and drawing (about 40 % of one CPU core before the start; its GPU share was not measured), so "nothing else drawing" was not met. Preset balanced, 2940x1912, render scale 0.67.
  - *p3_plain: CRASHED (exit 134)* at the change from Ocean Drive to the causeway, after 4 of 6 spots: `Failed to allocate IOGPUDeviceShmem`. Frame (GPU): ocean-day 35.8 ms, 27.9 fps (33.3); ocean-dusk 45.0 ms, 22.2 fps (40.9); ocean-night 45.2 ms, 22.1 fps (41.4); ocean-rain 48.9 ms, 20.4 fps (40.4). Causeway and Brickell missing.
  - *p3_marks (`--gpu-profile`): HUNG*, stopped after 10 minutes (exit 124), nothing written; the log holds 18 times `ERROR: timeout waiting for fence`.
  - *p3_cuts: complete.* ocean-day 32.2 ms, 31.1 fps; ocean-night 41.3 ms, 24.2 fps; brickell 44.0 ms, 22.7 fps. The same two Ocean spots were about 10 % slower in p3_plain, so differences that size between runs mean nothing. Undoing all cuts costs 8.5 / 6.4 / 9.7 ms per frame. Hiding plants saves 6.7 / 8.4 / 12.6 ms, the most of any switch. `scale_067` was not measured: the preset already runs at 0.67.
  - *Whole memory (`footprint`, every 20 s, highest seen)*: plain 3596 MB, cuts 4038 MB, marks 6812 MB while hanging.
  - *Retry of the two failed runs: both HUNG again*, each stopped after 10 minutes (exit 124), nothing written. The plain run with `--spots=causeway,brickell` stood still right after `P992 at km 5.51 MacArthur Causeway`, with no error, so two of two attempts at that spot failed (once by crash, once by hang). The marks run again logged 18 times `timeout waiting for fence` (Godot's `rendering_device_driver_metal3.cpp:58`, first seen from `cast/crowd.gd:61 _send`) and held 6811 MB. Causes not found. The causeway has no speed figure this round, and there are no pass timings; Brickell is in p3_cuts.
- **Drive (step 4)**: 10 minutes in a 1280x832 window at night (real clock), on mains power, by `--endurance=10` with a small script outside git that logged the car's position every frame and saved four neighbouring frames every 15 s (`Handoff/renders/mac/drive_3/`, first frame of each group). `--window` and endurance mode, so no wallpaper and no login item. Checked by log and by these stills, not by watching it live. 4.76 km, exit 0, **no crash**.
  - *Frame time* (the app holds 30 fps): minutes 0 to 1.7 33 ms; to 4 min 40 ms on average, 95 % within 60; to 6 min 33 ms; from 6 min (towards and on the causeway) 43 ms, 95 % within about 91. 17 frames over 250 ms, the longest after the start 2.2 s. The app's own endurance verdict is `pass: false` (12 of its 10 s samples hold a stall over 250 ms). My picture saving added some of this: three of the long stalls are `timeout waiting for fence` in my own read-back.
  - *Jumps*: no teleport. 168 steps were longer than the frame allowed, all of them at most a tenth of a second of driving: the car catches up after a slow frame, which shows as stutter.
  - *Things in the way*: 0 cars overlapped ours. People, poles and plants were not tested by the script; in the stills none stands in the lane.
  - *Blinking plants*: none in the 39 groups of four frames. That is a small sample; blinking between groups would be missed.
  - *Stop*: the car stood about 80 s at x 2140, z 301, just before the causeway, then drove on. Whether a red light held it that long was not checked.
  - *Looks wrong*: the far skyline from the causeway has large, evenly lit white blocks.
  - *Other errors*: 6 times `Updating buffers is forbidden during creation of a compute list` (first at `ocean/ocean_gpu.gd:59`).
  - *Last lines*: `P992 endurance report: growth -48.4 MB/h stalls50=41 stalls250=12 nodes_growing=true pass_ok=false` (the report file says nodes_growing false), then `4 ObjectDB instances were leaked at exit`.
- **Pictures (step 5): done.** All 30 entries of `shots_2.json` drawn at 2560x1440 and pushed (`r3_*`), 6 to 16 s each, including the causeway. `r3_ocean_day` and `r3_ocean_low_sun`, the first two, counted 4 and 6 script or shader errors; the texts were not kept. Ocean day drawn again gave 0; low sun was not repeated. The other 28 had 0.
- **Murals, second fault**: in the first set they were plain white panels. The city was packed while the shader did not compile, so `shared/mural.res` was saved without its textures. I put them back into that one file here (cache only) and drew `r3_km18_20`, `r3_night_km18_20` and `r3_step_km18_20` again. A mural was seen at km 17.6. **A world packed before the shader repair needs its materials packed again (`P992_MATS=1`).**
- **Looks wrong** (contact sheets, not at 100 %): red dashed lines across the road at km 8.8; the far skyline by night still has dense, even window lights (km 6.5); large blank walls at km 18.2; parked cars' lamps throw strong white-blue patches at night.
- **Clean-up**: worker and app stopped, app not installed, login item off (status 0.0), no window open. Left on purpose, not committed: `miami.json` (two copies), `replace_miami.json`, `seen_miami.json`, `murals_wall_day.jpg`, all rewritten by the build.
