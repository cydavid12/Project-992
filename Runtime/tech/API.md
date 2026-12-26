# Pipeline and tools (track rt/tech)
Which tools we use and why: `VERDICTS.md`.

## One command
```
Runtime/tech/build.sh miami                       # fetch, build, install, check, capture, compare, package; does only what changed
Runtime/tech/build.sh miami --list                # steps, owners, last time and size
Runtime/tech/build.sh miami --until install       # this step and what it needs
Runtime/tech/build.sh miami --only streets,car    # these steps only      --force world: again even if unchanged      --jobs 2
Runtime/tech/build.sh miami --accept "reviewer"   # the newest pictures become the accepted result; never by the maker of the work
```
Linux x86-64; the first start installs everything pinned (`setup.sh`). Settings: `P992_PART=all` (worldgen: whole district), `P992_RUNS=ocean_day` and `P992_LAB=--quick` (fewer lab pictures).
Results: `Runtime/app/build/Project-992-mac.zip`, `cache/tech/<place>/Project-992-world-<place>.zip`, logs and `lab/before_after.jpg` in `cache/tech/<place>/`.

## For every track
- Your step is one row in `steps.json`: command, inputs, outputs. Send changes to rt/tech. A step runs again when the **content** of its inputs or of an earlier step's outputs changes, not when a file is only newer.
- Your command must end with an exit code other than 0 when something failed, and must write the files it promises. Both are checked.
- Python packages: add the name to `requirements.in`, then `setup.sh --relock`. `gdr` = Godot with the real renderer on the processor.
- `python3 Runtime/tech/test_build.py` proves the runner itself.

## rt/streets: `python3 Runtime/tech/fuzz_junctions.py [examples]`
Invents junctions and prints the smallest one that `streetmesh.junction` builds wrongly. Start with a right-angled crossing at 3 m radius: the pavement (3.76 m) is wider than the radius and folds over itself.
Tried from outside: the exact trim `(half_b + half_a cos t + r (1 + cos t)) / sin t` with r at least the pavement width. It cut pavement folds at 3 m from 282 to 23 of 290 but raised them at 9 m from 141 to 185 of 309, so it is **not** a finished repair.

## Faults the clean-machine run found (owners please)
- **nature**: `textures.py` and `species.py` need `cache/nature/tex` and `cache/nature/built`, which nobody creates on a new machine; `build.sh` ends with success although `species.py` failed. The pipeline makes the folders for now.
- **licences**: `Runtime/ASSETS.csv` is one table; write rows only with `Runtime/tech/assets.py put(track, rows)`. After a change `python3 Runtime/tech/check_assets.py --write` makes `Runtime/app/CREDITS.txt` again; `validate.py` and `package_mac.sh` stop on a fault.
- **worldgen**: tile 12,-5 has 412,553 triangles at level 0; its own budget is 350,000.
- **runtime / light**: `rt/light` does not merge into `rt/runtime` (`Runtime/app/core/environment.gd` deleted against changed, `main.gd`), seen 04:16 UTC. `Runtime/app/tools/package_mac.sh` refuses zips over 100 MB, while the installed parts are 709 MB before compression: not yet seen to fail, but likely.

## State of the pipeline (25 December, 04:21 UTC): NOT yet proven end to end
Miami on a merge of all tracks (without the newest rt/light). Worked, from nothing, 4 cores: geo 28 s, textures 12 s, director 119 s, streets 158 s, nature 171 s, world (21 tiles) 151 s, car 423 s, install 231 s, validate 3 s (65 app tests pass). A repeat skips what did not change.
Not worked yet: **capture** (Godot crashed after an error in `ocean.gdshader`; the newer shader no longer reports it, but its picture had not finished after 100 s) and **package** (Godot aborted during `--import`; cause unknown). **compare** never ran on real pictures and nothing is accepted.
Next: `build.sh miami --until start`, look at `cache/tech/miami/start.png`, find the import abort, then one full run and a second one that must skip everything.
