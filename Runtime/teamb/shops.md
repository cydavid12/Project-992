# shops: hand-in (branch fin/shops)
READY 563c5a2

**What changed**
- `Runtime/venue/fronts.py` + `front_data.py`: 56 invented tenants of 25 trades. Each shop has its own frame (aluminium, floor-to-ceiling glass, wood, market), facing (paint, tile, stone, slats, metal), door (some set back, some double), sign (letters 7 cm deep, painted board with goosenecks, light box, lettering on glass, small blade sign), awning (sloped, box, dome, metal canopy; old and new cloth), menus and notices on the pane, goods behind the glass, hours. Names are given out over the whole town: never two equal trades side by side.
- 1 km more shops beside the drive: commercial houses and tower feet that had blank ground floors (`shop_side` in `places/miami/style.py`; two in three, two in five).
- Tables stand only before places that serve food: under the awning, or with umbrellas in the shop's colour.
- Three materials: `shopglass` (room, goods 45 cm behind the pane, letters, blinds, paper, shutters by hour), `shopart`, `shopcut`. Each room has its own light: a pharmacy cold and bright, a bar amber and dim. About half are closed at 23 h, with grille, shutter or only a night lamp.
- The twelve baked rooms showed the cut wall of the shopfront as a black frame and black counters. For the shops they were rendered again without that front, with people, plus five new rooms and twelve window displays (`front_rooms.py`, own models, nothing photographed). The three sheets lie in `Handoff/renders/shops/atlas` (2 MB, webp, allowed by the save check); the build unpacks them, nobody has to bake.

**Into the finished city**: `Runtime/venue/rebuild_fronts.sh miami` builds the 151 tiles with shops again and keeps the prepared state (`P992_KEEP_STATE=1`: safe here because no house moves). Then the pack **with `--mats`** as in `worldgen/build.sh`. A full `build.sh` does it all as well.

**Cost, counted (no time measured)**
| | before | now |
|---|---|---|
| texture reads of a shop pane | 3 | 3 to 5 (goods only where there are any, letters only on their field, smears to 25 m) |
| triangles, tile at km 28.2 near / far | 61,253 / 11,835 | 68,729 / 12,171 |
| draw calls per 64 m cell with shops | awning, sign, pane, trim | + shopglass, shopart, shopcut; awning only with umbrellas, sign gone |
| textures in memory | - | about 30 MB (BC7) |
No lamps, no work for the processor per picture.

**Tests**: `python3 Runtime/venue/tests/test_fronts.py` 15 of 15 (same people at both levels, no equal neighbours, hours, no empty field in a sheet, triangles a metre). `Runtime/venue/tests/shaders.gd` 3 of 3 compile, without drawing. `tests/run.gd` 215 checks, 0 failed. `check_assets.py` passed (one font row added: Archivo Black). Four real tiles at km 28.2 built and drawn. Pictures: `Handoff/renders/shops/strip_*.jpg` (made just before the last change of brightness: by day the rooms are now lighter, at night the windows a third calmer; before: `r3_km28_20`; drawn by `tests/strip.py` + `strip.gd` with plain ground and without street lamps, trees or mirrors).

**Not checked**: the packed city with these tiles, the Mac (time, Metal), closing time while driving, whether walkers cut through the new tables (the older rule is kept: 3 m from the road, clear of street furniture).

**Still fake**: rooms and goods are pictures (right when passing, flat from a step away); no light of the shops falls on the pavement; people in the rooms stand still; the lobby panes of towers and the houses replaced by `Runtime/facades` are as before.

**Off**: `P992_FRONTS=0` when the tiles are built brings the old shops back.

**Files of others, few lines**: `worldgen/wg_buildings.py` (hooks `shop_open`, `shop_side`, tables with spans, slimmer chairs), `wg_state.py` (`P992_KEEP_STATE`), `wg_tiles.py` (`--shops`), `godot/shaders/roomfn.inc` (lobby and old shop panes no longer show the black frame of the baked picture), `tools/shader_cost.py`, `light/p992_light/app_rig.gd` and `app/project.godot` (`p992_hour`), `tech/check_assets.py`.
