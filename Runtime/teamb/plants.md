# plants (branch fin/plants)
**Changed**
- Flashing: seven causes found and removed, listed in `Runtime/nature/FLASH.md`.
- Brickell's dark row: `wg_nature.thin()` keeps 10 m between live oaks, 6 m oak to palm, 5 m between palms, 2.4 m x scale for sea grape. Measured trees of Miami: 35,883 -> 22,449; within 150 m of the Brickell picture 474 -> 259.
- Low crowns in the lane (km 13.4, 24.6): a crown under 4.2 m is turned or moved up to 2 m (`wg_clear.py`). It is dropped only below 2.6 m, as before.
- Models change nearer (live oak 16/41/97 -> 11/29/68 m, palms 12/30/72 -> 10/22/52 m, far card from 136 -> 82 m and 100 -> 66 m), plant shadows end at 65 m (was 90), the simple shadow model starts at 14 m (was 26).
- New last model for palms from 38 m to the far card (`_4`): coconut 2,867 -> 1,348 triangles, royal 1,461 -> 768, sabal 3,080 -> 407, date 3,898 -> 1,627.
- Leaf cards cut to 5 or 6 corners: 26 to 48 % less area for live oak, 7 to 18 % for sea grape. Far cards of all tiles are one draw per kind and variant.
- Softer shade inside crowns and a dim light through many leaves. Fallen leaves 6 to 13 cm, lying apart.
- Tried and taken out: a closed dark body inside crowns. In the picture it showed as black lumps.
- `build_all.sh` passes `--always-on-top` on macOS.
**Files of others, few lines:** `app/core/streamer.gd` (30 s wait), `app/project.godot` (one global, `nature_reach`), `worldgen/wg_clear.py`, `worldgen/wg_nature.py`.
**Tests:** `calm_test.gd`: CALM all good, 79,719 looks at plants, 0 without a whole level (test taught the new palm level; it now also fails when the far pictures are missing). `test_thin.py`: 7 ok. App: 179 checks, 0 failed (before the last test-only change). Test street, old -> new: view along the row 0.29 -> 0.21 M triangles, 138 -> 123 draws; below a crown 0.27 -> 0.26 M, 94 -> 90 draws. Picture: `Handoff/renders/plants/crowns_before_after.jpg` (left old, right new).
**Not checked:** **that the flashing is gone.** The one finished film (60 m at 15 m/s, before the last merge) counted 90 sudden block changes before and 88 after, so it shows no difference; its reading of the movement vectors, the main cause, failed. `flash.gd` now reads them through a copy, but that was not run (the machine was overloaded). Also not checked: milliseconds, Metal, the city itself, `wg_clear.py` on real tiles, night, rain, wind, date palms and bougainvillea with far cards. Half the plant time is the aim, not a measurement.
**On the Mac, in this order:** `Runtime/nature/build_all.sh`, `python3 Runtime/worldgen/wg_nature.py miami write`, `python3 Runtime/worldgen/wg_clear.py miami`, then the pack step. Then the profile again: plants cost 6.7 / 8.4 / 12.6 ms before.
**Switch off:** spacing: `GAP` all 0. Levels: `lod`, `least` in `species.py`. Shadows: `far_shadow`, `NEAR_SHADE` in `nature_field.gd`. Lane: `AIR = HEAD`.
