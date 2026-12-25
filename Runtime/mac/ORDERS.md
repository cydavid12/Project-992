# Orders for the Mac, newest first
The owner starts each round by hand in the Mac session. Round 2:
1. Stop `Runtime/mac/worker.py`. On `rt/mac`: `git fetch origin && git merge origin/main` (keep your repairs; ask nothing, write conflicts into REPORT.md).
2. Rebuild what changed, in this order, logs in `cache/log`:
   - `python3 -m pip install --user numba embreex` for the Python the build uses (without them no plant near the road is thinned out); GNU coreutils must be there (`timeout`).
   - Delete `cache/geo/wg-miami/place.npz` if it is older than 25 December 07:03 UTC; the build does not notice an old one.
   - `Runtime/streets/prepare.sh bptc 2048` (before the city, else there is no street furniture); `Runtime/nature/build_all.sh`; `Runtime/vehicle/export/make.py final` and `Runtime/vehicle/install.sh`; `Runtime/cast/install.sh miami`; `Runtime/venue/install.sh --build`.
   - `P992_MATS=1 Runtime/worldgen/build.sh miami all`: does plants, tiles, road graph, plug_in, pack, fronts, sea bed and check by itself; expect up to 70 minutes. `replace_miami.json` and `points.json` then show as changed in git: expected, do not commit them.
   - `Runtime/app/tools/plug_in.sh` until 0 parts are missing; `godot --headless --path Runtime/app -s tests/run.gd` must say 0 failed.
3. Speed first, with nothing else drawing: `godot --path Runtime/app --audio-driver Dummy -- --profile --switches=ssr,ssao,fog,glow,probes,sun_far,lamp_shadows,lamp_count,plants,plant_shadows,cast,parked,traffic,facade_parts,street_parts,clouds,ocean,city_shadows,cut_all,scale_067,upscaler --out="$PWD/cache/mac/profile_1"` (5 to 6 minutes, fills the screen, quits by itself), then `godot --gpu-profile --path Runtime/app --audio-driver Dummy -- --profile=passes --out="$PWD/cache/mac/passes_1"`. Push `report.json`, `profile.md` and the spot pictures to `Handoff/renders/mac/profile_1/` at once, before anything else.
4. Pictures: start `worker.py` again from the merged code under `caffeinate -s`; it now draws every entry of `Runtime/mac/shots_2.json` (31 pictures, new names, `r2_`).
5. Mac-only behaviour, five minutes, then quit the app: start it once as the wallpaper from the build: does it sit behind the icons; does opening it a second time bring the small panel (Sound, Pause, Quit) to the front; does Quit give the desktop back. Do not leave it installed and switch its login item off again. Write what you saw into `Runtime/mac/REPORT.md`.
No personal data, nothing outside the project folder, one drawing job at a time.
