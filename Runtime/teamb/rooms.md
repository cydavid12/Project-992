# rooms: hand-in (branch fin/rooms)
READY fb15310

**The fault.** Every window diced for itself, all lit rooms had one strength, their "2700 K" (1.0, 0.62, 0.32) is really 4000 K as light, so after the night balance of 3900 K it came out blue-white; and 36 cd/m2 (shops 130) at the night's exposure of EV 3.7 (white at 16 cd/m2) burned every pane out.

**Now.** One function decides who has light: `lamps()` in `worldgen/godot/shaders/roomfn.inc` (block LAMPS). It takes the middle of the window in the city, so the near pane, the far wall and the kits find the same rooms, and the share of the hour (`p992_lit_home`, `p992_lit_office`). No table, no texture, no new data in the tiles.
- Homes: room by room, some houses fuller, some emptier; 2700 to 3000 K for four in five, 4200 K for one in eight, one in sixteen a television that changes its shot; strength differs ten times.
- Offices: whole floors, tenants 20 to 40 m wide, some empty rooms; floors go dark one after another.
- Hotels (`Runtime/facades` fronts): follow the hour now (it was always 36 %), fuller late.
- Smooth functions: a window dims in or out, it cannot flicker or show half a pane; at far distance they fade into the mean.
- Rooms behind it (kept from the unfinished commit): two depths, curtains drawn, thin or thick, blinds, lamps, kitchen, sofa, somebody in one room of ten; offices are one hall behind all panes. Thrown away: the invented houses opposite as a mirror picture (probes do that), bay and wall numbers in the tiles.
- By day the room is a few hundredths of the street, the curtain is what one sees.
- `window`, `tower_face`, `tower_rail`, `vitrine`, `wyn_glass`, shop panes of the city: colours and strength put right.
- Evening share of lit homes in `places/miami/light.json`: 20 h 0.55 to 0.44, 22 h 0.42 to 0.36. Rooms 16 cd/m2 instead of 36, shops 48 instead of 130 (`room_nits`, `shop_nits`).

**Into the finished city:** no new tiles, no new textures, no pack of the geometry. The materials have to be written again: `pack.gd` with `--mats` for the city and the facades pack (`Runtime/facades/godot/pack.gd`) for `s_window`, `s_tower_face`, `s_tower_rail`, `s_vitrine`; a full build does both.

**Cost:** texture reads as before in every changed shader (pane 1 + mirror 1, shop 1 more; facade 2; window 3; tower_face 10; vitrine 1; wyn_glass 3), no draw call, no triangle, no light.
Arithmetic is MORE, only on pixels with glass (static count, `shader_cost.py`, colour pass, the engine's own 3,018 not included): pane 464 to 766, facade near 895 to 1,199, tower_face 691 to 830, window 377 to 444, vitrine 404 to 405. The branches of a dark, distant or curtained room are counted as if taken. From 620 m no ray is followed (420 and 505 to 620). To save: people and free furniture in `behind()` go first.

**Tests:** `worldgen/tools/test_lamps.py` (new: the shader's own text run in numpy, 300,000 rooms): share right within 7 points from 0.10 to 0.72, brightness of the lit rooms 9.8 times apart, 81 % warm, 14 % cooler, 5 % television, neighbours alike no more than 0.20, far mean equals near mean within a third, a point 6 cm away gives another answer in 3.5 % of rooms. `test_shaders.gd` 108 of 108 compile (4 levels), all kits compile, `all_scripts.sh` 177 of 177, `tests/run.gd` 260 checks 0 failed, `test_deco`, `test_collins` 0 failed, `test_wynwood` 2,896 of 2,896, `check_assets` passed.
Pictures `Handoff/renders/rooms`: km 1.2 from the real packed tile (houses only, one plain sky, no street lamps, no mirrors, exposure as measured in the app at night), and bench walls with the city's panes.

**Not checked:** the whole city, the app's own light and tone curve on these windows, the Mac (time, Metal), Wynwood and the vitrines of 41st Street in a picture (compiled only), the change of level at 170 m in motion (still pictures: near panes and far wall light the same rooms, `bench_near_panes_above_far_wall_below.jpg`). No picture of the old look at 23:30. Curtains and furniture of a city window still change at 170 m as before; its light does not.

**Still fake:** people stand like cut paper; the shelves of the brick house's shops are drawn boxes; no light of the rooms falls on balconies or the pavement.

**Off:** `git revert` of the shader files; there is no switch at run time. New tools: `tools/lamps_sync.py` (copies the block into the kits, `--check`), `tools/rooms_bench` (`strip.gd`, `city.gd`: real windows before and after in 2 GB).

**Files of others:** `facades/godot/shaders/window, tower_face, tower_rail, vitrine`, `places/miami/shaders/wyn_glass`, `places/miami/light.json` (two numbers), `worldgen/tools/shader_cost.py` (two names).
