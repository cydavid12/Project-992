# shops: hand-in (branch fin/shops)
READY @@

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
