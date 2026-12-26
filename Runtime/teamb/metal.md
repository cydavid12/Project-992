READY 3776adb
# metal (branch fin/metal)
**Flashing plants: a cause found, measured and removed.** Godot hears nothing of the place of a hidden node and takes a new one for something that stood at the origin of the world. In the first picture in which it is seen, its movement
vectors span hundreds of metres; motion blur and upscaler tear it across the street once. `nature/tools/flash.gd`, 13 m at 15 m/s, pictures 10, 12, 20, 24: false vectors on 8.1 / 0.4 / 11.0 / 2.0 % of the picture before, 0 in all 26 after.
Every plant set does it once after the start and again after each move of the origin (8 km). It hits everything that appears (tiles, cars, people), so `app/core/first_sight.gd` (one line in `main.gd`) tells the engine for all of them.
How sure: the fault and its cure are certain (engine source, two tests). That this is what the owner saw is likely, not proven: `r3b` holds single pictures and the seven causes of `FLASH.md` were removed after it. Only the Mac can confirm.
My first idea (hidden levels drawn together in one point) was wrong: measured, no effect, taken out.
**Dots on shop panes: also real, on every machine.** Seeds taken from interpolated colours (`vitrine`, `pane`, `wyn_glass`, `tower_rail`, pavement) differ from pixel to pixel. Rounded now. `Handoff/renders/metal/panes_before_after.jpg` (bench with random colours, not the city).
**Audit of all 131 shaders** (New York and Tokyo left out): `isnan()` in four window shaders, which Metal's fast math removes, now asks the bits; `lens.glsl` stops NaN and infinity before the upscaler's memory; negative `pow()` in the road,
the paint and the glare of `wyn_glass`; one variable never set (`landmark`) and one varying (`leaf`); derivatives inside a branch in `shopcut`, `ground`, `scan()`. No shader has more than 10 textures of its own (the check allows 16). The engine keeps positions equal between its passes.
**Check:** `tests/shader_check.py` (3 s of processor) follows every value through the code; 239 known places with reasons in `shader_check.txt`. `all_scripts.sh` runs it and now also compiles all shaders. A new finding stops the script: add a guard, or a line with a reason.
**Cost:** no texture read, triangle or draw call more. `lens.glsl`: two additions and one comparison a pixel; `scan()` and `ground`: a few derivatives; one engine call for each thing that appears.
**Tests:** shader check 0 open; all_scripts 182 scripts, 136 shader variants, 0 bad; run.gd 269, 0 failed; steady 100, 0 failed; calm_test all good; first_sight 0 wrong; check_assets passed.
Old against new on a bench, 480x270: 15 shaders drawn, 10 equal within 1 of 255. `pane` and `vitrine` differ by the dots; `ground`, `road_wg`, `road` in 58, 29 and 16 of 388,800 values.
**New pack needed** for `worldgen/` and `places/miami/` shaders: the pack step of `Runtime/worldgen/build.sh miami`. Plants, light, streets and `first_sight.gd` need only `plug_in.sh`.
**Files of others, single lines:** rain2: `fall.glsl` (rim), `driven`, `road`, `surface`, `pave_wg`, `paint_wg`. neon: `shopcut`. Also `main.gd`, `nature_field.gd`.
**Only reported, not changed:** `traffic.gdshader`(`inc`): sheets read inside branches, one wrong pixel at edges and plates (details). Nearest plants change level within .55 m, one picture at 15 m/s. Wind is not in the movement vectors.
**NOT checked:** Metal itself, the city, milliseconds, FSR2 or MetalFX pictures. Not drawn old against new: `lens`, `lens_blur`, `contrail`, `shell`, `fall`, `window`, `tower_rail`, `pave_wg`, `film`, `shore`, `body`; they compile.
**On the Mac:** `tests/first_sight.gd`, then drive and look at plants. **Switch off:** the `first_sight` line in `main.gd`; `NatureField._on`.
