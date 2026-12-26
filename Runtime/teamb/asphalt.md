# asphalt: roads that look driven on
READY a4f6094 (branch fin/asphalt, origin/main merged)

**Changed.** Road and paint meshes carry road coordinates (Runtime/streets/lane_uv.py). The shader draws seams, slabs, patches, tar, tyre paths, oil, skid marks, joints and drying from them without a texture. Greyer asphalt and concrete. Details: Runtime/streets/DRIVEN.md.

**Files of others**, a few lines each: Runtime/worldgen/wg_ground.py and wg_decks.py (UV, UV2 of road, paint, decks), wg_state.py (lane_uv.py in the cache hash), godot/pack.gd (`concrete` section, `deck`). surface.gdshaderinc is shared with pavements: `weather()` keeps its interface, but porous ground now darkens earlier than it shines.

**Cost**, counted in the code, not measured: road near the camera 8 to 10 texture reads before (12 to 14 in patches), 6 to 8 now; beyond 80 m 4; paint 4 to 6 as before. More arithmetic, about 25 value noises near the camera. Triangles of the test scenes unchanged. No new pass or draw call. No new asset: scans asphalt_02, concrete_floor_03, aerial_asphalt_01, all CC0.

**Tests** (after merging origin/main)
- tests/run.gd headless: "156 checks, 0 failed"
- test_shaders.gd headless: 7 ok (parses only, no graphics driver)
- test_streets.py: 6 ok (before the merge). test_lane_uv.py (new): 5 ok
- demo_driven.py: street, causeway, deck built by the city's code

**NOT checked**
- No picture of the finished shader from the engine: an earlier try crashed with "Illegal instruction", later ones never got a drawing slot. Four older engine pictures showed no road at all (flat brown ground); the cause was not found, so driven_shot.gd is unproven.
- driven_*.jpg are the shader's code run as C++ with a simple light. They do not show paint, kerbs, dusk, night or the app's reflections.
- No before and after from the same camera. No real city tile built or packed. No speed. Nothing on the Mac.

**Needed**: rebuild the tiles and pack with P992_MATS=1. In old packs UV2 has length 1, so lane features stay off; that case was not run.

**Switch off**: regions.json, miami: strips, seam, repairs, skids, tar to 0. For everything, revert the branch and rebuild the tiles.
