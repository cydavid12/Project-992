# pavement: what lies beside the driven asphalt
READY 44d50fc (code; the merge of origin/main after it changed no file of this job) (branch fin/pavement, origin/main merged)

**Changed**
- Pavements are pale grey cast concrete with broom lines, worn joints, tilted slabs, cracks, meter lids, spills, gum. The pink-beige tint is only left on Ocean Drive, 5th to 15th Street (46 m to either side): `tint_line`, `tint_reach` in regions.json. Before, every pavement of the town was pink.
- Plazas use the same paving: the hard line between the pink strip and the grey field is gone.
- Slabs beside the kerb follow it round corners, joints in step with kerb and gutter. Street drains every 45 m, tactile plates on ramps (not in medians), chipped kerb paint, silt, leaves and grates in the gutter.
- Bug: up to the road's edge pavement and lawn stuck out through the rounded kerb nose (thin pink or green line). They now begin under the stone.
- Bug: the lawn scan (rt/nature) was stored as shiny as plastic (roughness 0.26) and mirrored the sky. Now 0.84 at least when dry, and a duller olive green for ground and blades alike.
- Turf edge: uneven strip and single blades where grass meets stone, within 16 m of the drive.
- Water: the road's own function; fewer puddles on slabs (0.42 of the rain's), more in the gutter (0.80).

**Files of others**, few lines: worldgen/wg_ground.py (paving, kerbs, verges, tactile), wg_tiles.py (node `verge`), godot/pack.gd (rows `plaza`, `gutter`, `verge`; colours moved to regions.json); nature shaders ground.gdshader, cover_body.gdshaderinc, nature.gdshaderinc (`n_turf`).

**Cost**, counted, not measured. Texture reads a pixel: pavement 5 near, 4 beyond 25 m (before 5 to 7); plaza the same (before 5); verge none. More arithmetic within 25 m (about 10 value noises). Triangles of the two Brickell tiles at 11.8 km, near level: 74,000 before, 111,000 now; 32,000 of that is turf edge (no shadow, one draw call a tile), elsewhere far less. Far levels as before.

**Needed**: rebuild the tiles, pack with `P992_MATS=1`. No new asset.

**Tests**: tests/run.gd 215 checks, 0 failed (after merging). pave_bench.py 10 ok (new: nothing sticks out through the kerb nose). test_shaders.gd 8 ok. test_streets.py ok. check_assets PASSED. One tile through the whole of wg_tiles.py (node `verge` is in it). Four places of the real town were built with wg_ground.py and drawn: Handoff/renders/pavement.

**NOT checked**: the packed city in the app, the Mac, speed. The pictures have a plain sun and sky, blank houses, no plants, cars or standing grass blades.

**Still fake**: the shoulders of the causeway are unchanged. Where two kerbs come close (tips of islands) the slabs meet in odd shapes. Gutter leaves are flat.

**Switch off**: `detail` 0 (cracks, lids, chips); `tint_reach` 1000000 colours every pavement again; `Ground.VERGE = 0` leaves out the turf edge; `n_turf` returning c gives the old green.
