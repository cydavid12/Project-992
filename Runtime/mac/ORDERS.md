# Orders for the Mac, newest first
The owner starts each round by hand in the Mac session. Round 3 (crash fix, speed cuts, cleared road, new bridges, skyline, murals, new walls, glass, contact shade):
1. Stop `Runtime/mac/worker.py` and every running copy of the app that this session started. On `rt/mac`: undo generated changes (`git checkout -- Runtime/director/paths Runtime/app/director/paths Runtime/facades/replace_miami.json`; remove only generated `.uid` files that block), then `git fetch origin && git merge origin/main`.
2. Rebuild, logs in `cache/log`: `Runtime/streets/prepare.sh bptc 2048`; `Runtime/nature/build_all.sh` (may take long; nothing else may draw); `Runtime/vehicle/install.sh`; `Runtime/venue/install.sh`; `P992_MATS=1 Runtime/worldgen/build.sh miami all` (about 40 minutes; makes Wynwood's murals too; stops with one STOP line when something is missing). Note the number of tiles. `Runtime/app/tools/plug_in.sh` until 0 parts are missing; `tests/run.gd` must say 0 failed.
3. Speed, nothing else drawing, power connected (note `pmset -g | grep lowpowermode` and `pmset -g therm`):
   - `godot --path Runtime/app --audio-driver Dummy -- --profile=passes --out="$PWD/cache/mac/p3_plain"` (this one counts: no timing marks)
   - `godot --gpu-profile --path Runtime/app --audio-driver Dummy -- --profile=passes --out="$PWD/cache/mac/p3_marks"`
   - `godot --path Runtime/app --audio-driver Dummy -- --profile --spots=ocean-day,ocean-night,brickell --switches=cut_speed,cut_dof,cut_finish,cut_glow,cut_contact,cut_ssr,cut_lamp_count,cut_far,cut_once,cut_leaves,skyline,plants,scale_067 --out="$PWD/cache/mac/p3_cuts"`
   Note the app's whole memory (`footprint`). Push all three to `Handoff/renders/mac/profile_3/` at once.
4. Drive: start the app in a window, let it drive 10 minutes, watch for a crash, a jump, blinking plants, things in the car's way; write what you saw and the log's last lines into REPORT.md. Close it.
5. Pictures: start `worker.py` from the merged code under `caffeinate -s`: it draws `Runtime/mac/shots_2.json` (names `r3_`). Push.
No personal data, nothing outside the project folder, one drawing job at a time.

Older, done: Round 2:
1. Stop `Runtime/mac/worker.py`. On `rt/mac`: `git fetch origin && git merge origin/main` (keep your repairs; ask nothing, write conflicts into REPORT.md).
2. Rebuild what changed, in this order, logs in `cache/log`:
   - `python3 -m pip install --user numba embreex` for the Python the build uses (without them no plant near the road is thinned out); GNU coreutils must be there (`timeout`).
   - Delete `cache/geo/wg-miami/place.npz` and `cache/worldgen/miami/plants.json` (always, both), so the city is made from today's data.
   - `Runtime/streets/prepare.sh bptc 2048` (before the city, else there is no street furniture); `Runtime/nature/build_all.sh`; `Runtime/vehicle/export/make.py final` and `Runtime/vehicle/install.sh`; `Runtime/cast/install.sh miami`; `Runtime/venue/install.sh --build`.
   - `P992_MATS=1 Runtime/worldgen/build.sh miami all`: does plants, tiles, road graph, plug_in, pack, fronts, sea bed and check by itself; expect up to 70 minutes. `replace_miami.json` and `points.json` then show as changed in git: expected, do not commit them. Then count the tiles: about 640 is right; around 440 means old data were used even though it ended with 0: write it into REPORT.md, delete both files again and build once more.
   - `Runtime/app/tools/plug_in.sh` until 0 parts are missing; `godot --headless --path Runtime/app -s tests/run.gd` must say 0 failed.
3. Speed first, with nothing else drawing: `godot --path Runtime/app --audio-driver Dummy -- --profile --switches=ssr,ssao,fog,glow,probes,sun_far,lamp_shadows,lamp_count,plants,plant_shadows,cast,parked,traffic,facade_parts,street_parts,clouds,ocean,city_shadows,cut_all,scale_067,upscaler --out="$PWD/cache/mac/profile_1"` (5 to 6 minutes, fills the screen, quits by itself), then `godot --gpu-profile --path Runtime/app --audio-driver Dummy -- --profile=passes --out="$PWD/cache/mac/passes_1"`. Also note the whole memory of the app while it runs (`footprint` or `ps -o rss`). Push `report.json`, `profile.md` and the spot pictures to `Handoff/renders/mac/profile_1/` at once, before anything else.
4. Pictures: start `worker.py` again from the merged code under `caffeinate -s`; it now draws every entry of `Runtime/mac/shots_2.json` (31 pictures, new names, `r2_`).
5. Mac-only behaviour, five minutes, then quit the app: start it once as the wallpaper from the build: does it sit behind the icons; does opening it a second time bring the small panel (Sound, Pause, Quit) to the front; does Quit give the desktop back. Do not leave it installed and switch its login item off again. Write what you saw into `Runtime/mac/REPORT.md`.
No personal data, nothing outside the project folder, one drawing job at a time.
