# Ocean for Blender (reference pictures; the runtime ocean is Runtime/ocean/API.md)
1. `water_ocean.Sea(wind, wind_to, fetch, depth, swell=[dict(hs, tp, to, spread)], seed, loop=None, lap=None, axis)`: spectrum sea, numpy only. `loop=60` closes it after 60 s; `lap` repeats it along a road lap.
2. `water_ocean_shore.Shore(zb, dx, sea, origin, angle, periodic)` (system Python, needs numba): `.run(t0, t1, spin, each, every)`, `.state()`. +x of the grid points to the land. `Spray(shore, wind)` adds drops. Spin up on a coarse grid, then `fine.refine(coarse)`. Run nothing else on the machine meanwhile: threads wait for each other.
3. `water_ocean_mesh.surface(sea, t, cam, heading, half, state)`: one mesh from the camera to the horizon, saved with `np.savez`.
4. In Blender: `water_ocean_bpy.load(path, collection, water="atlantic|miami|amalfi|fjord")`, `.spray(path, collection)`, `.settle(land, state)`.

Example: `Runtime/ocean/iceland_*.py` (export, bake, surface, freeze, render). Only `atlantic` has been rendered in Blender. `loop` has never been rendered. `water.py` is unchanged.
