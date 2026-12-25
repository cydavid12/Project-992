# licence: hand-in (branch fin/licence)
All 18 faults of `Runtime/tech/LICENCES.md` are cleared; the check passes with 0. Details, rules and open points are in that file.

**Changed**
- `Runtime/ASSETS.csv`: six tables became one, 794 rows became 440 without losing a source; new rows for murals, skyline, fonts, weather, stars, sea floor, own work.
- `Runtime/tech/assets.py` (new): the only reader and writer. `nature/assets_csv.py`, `streets/assets_rows.py`, `scans/catalog.py` use it now, so the table cannot fall apart again.
- `Runtime/app/CREDITS.txt` (new): made from the table, inside the app as `res://CREDITS.txt` and beside it in the zip.
- `check_assets.py`: stricter (missing files, file counts, real names in labels and signs, held scans, stale credits). Changed on purpose: Copernicus, Sentinel and swisstopo pass, but only with their whole notice, as the old note asked; one free texture in two tracks passes if source, author and licence agree.
- 13 scans on licence hold (10 product names, 3 with other people's art). None was placed anywhere.

**Files of others, a few lines each**: `app/tools/package_mac.sh` (copies the credits, stops on a fault), `app/tests/run.gd` (9 checks), `app/README.md`, `tech/validate.py`, `tech/steps.json`, `worldgen/wg_textures.py` (one shop name), `World/stores_tex.py` (one word), `nature/refs.py`, `director/paths/*.json` and the app's copy (labels only; no route, graph or number changed).

**Cost**: no texture reads, passes, draw calls or triangles. 13 fewer scans to fetch and build, 71 MB less in `cache/scans`.

**For the merge**: other branches with rows for `ASSETS.csv` will conflict. Take this table, add their rows with `assets.put()`, then `check_assets.py --write`. A picture without a row now stops `package_mac.sh`.

**Tests**: `check_assets: PASSED (0)`; `test_assets.py`: `ASSETS CHECK PASSED` (24); `test_build.py`: `RUNNER PASSED`; app: `P992 tests: 151 checks, 0 failed` (142 before).

A test pack exported for macOS holds `CREDITS.txt` (21 kB); the whole `package_mac.sh` with signing was not run.

**Not checked**: the built city; model and data pages were not reachable, so `--online` was not run again; the nature writer (needs its cache) was only read, not run.

**Switch off**: take the `check_assets.py` line out of `package_mac.sh` and the call out of `validate.py`; the credits file stays.
