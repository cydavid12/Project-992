# skyline: far towers from MacArthur, Venetian side and Julia Tuttle
READY 1ef54eb

**Changed.** New `model.py`: own shapes on real outlines and heights (setbacks, crowns, roof plant, masts), 12 facade pictures, lit rooms by floor, red obstruction lights, 935 invented low houses, tree line. New shader and loader. Loaded from `res://skyline`.
**km 8 speckle.** Those towers were worldgen's far levels, not this part. worldgen now leaves them out beyond 600 m and the skyline stays until the near level loads. **The Miami tiles must be built and packed again**; until then km 8 looks as before.
**Files of others:** app `main.gd`, `tests/run.gd`, `tools/plug_in.sh`, `.gitignore`, `OPEN.md`; `worldgen/wg_tiles.py`, `worldgen/godot/pack.gd`; two fields of one row in `ASSETS.csv`.

| cost | before | after |
| --- | --- | --- |
| triangles | 37,790 | 81,926 |
| draws | 4 | 5 |
| texture reads per pixel | 2 | 1 by day, 2 after dark |
| memory (counted from the pack) | 9.7 MB | about 15 MB |
| discard, passes, shadow maps | discard, 0, 0 | none, 0, 0 |

**Tests.** After merging main: app suite 181 checks, 0 failed (one check of mine was corrected: it refused any mention of skyline in the export exclusions, main excludes the two dev scripts); pack_check selftest 20, 0 failed; `check.gd` ok.
**Shimmer.** Without any smoothing, 8 frames at 25 m/s at km 6: 0.076 % of the pixels in the band jump and return by day, 0.196 % at night. Measured before the ribbed tower and the merge; the old skyline was never measured, so there is no before.
**Pictures:** `Handoff/renders/skyline`, NOTE.txt says which version each shows.

**Still looks fake.** By day the haze is thin at km 6: the towers are cleaner and paler than in real humid air; haze belongs to the light rig, I added none. Facades are flat pictures, balconies have no depth in a long lens. The tree line is a cut-out strip in a long lens. Offices at night show long even strips. Buildings at the water stand straight in it.
**Guessed.** Facade type, colour, crowns, the split into garage and tower; seven hand-shaped heights are from memory, not measured. 8 oval outlines are boxes.
**NOT checked.** Mac speed, Metal, a drive with the built city, the handover and the tower omission in a real world build, rain and fog, a side by side with a real photo, the full Mac package (an export before the merge held the files), `build.py --fetch` (map server blocked).

Off: `--no-skyline`. Profile switch: `skyline`.
