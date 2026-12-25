# Solids

Swept boxes against a hash. No physics bodies: a tile can hold thousands of trees, and 40 m/s at a low frame rate is one sweep. `Runtime/app/director/solids.gd` — `add(kind, transform, size, tile)`, `remove(tile)`, `guard`, `sweep`, `nearest_ahead`. Signal `hit(kind, position, energy, direction)` only. Cast draws the shake, the bent post and the leaves.

## Nature

A plant is `[x, y, z, yaw, scale, hue, dry]`. `species.json` `radius` is the crown, not the trunk. Trunk radius ≈ `clampf(0.045 * height * scale, 0.04, 0.45)`, about half of that for a palm. Godot position is `(x, z, -y)`.

`add("tree", Transform3D(Basis(Vector3.UP, yaw), Vector3(x, z, -y)), Vector3(trunk_r, height * scale, 0), tile_key)`

`guard(tile, path, 1.90, lanes)` before the tile is shown. A lane is `{a, b, half}`. One log line each, with the kilometre. `remove(tile)` when the tile unloads.

## Streets

`furniture.json` collision is Blender z-up: a box is centre plus size, a cylinder is `x, y, z0, z1, r` (`parts.py`). A row is `[x, y, z, yaw, scale, state, seed, blade, wear, pitch, roll]`. Local −Z faces the road. World `(x, z, -y)`, yaw about Y.

A vertical cylinder is `add("post", xf, Vector3(r, height, 0), tile)`. A rail or a wall is `add("rail"` or `"wall", xf, Vector3(length, height, thickness), tile)` with local X along the piece. A parked car is `add("parked", xf, Vector3(width, height, length), tile)`, length along local Z.

## Cast and traffic

Connect `hit` for the shake and the leaves. Nothing connects it yet. While an active event is tagged `crash`, each guest is swept and the corrected pose is left on `solids.guest`. The clip still moves the actor. `sim.guests` is not written back.

`world_director.frame` (`solid_world`) sweeps a traffic car only when it changes lane, parks, pulls out, or is already against a solid. The published pose is the one after the hit. `crumple` (0..1) is on that dictionary; the car shader does not read it yet. Slot 0 is never passed in. The Porsche brakes or steers on its own.

## Not wired

`nature_field.gd` and `street_tile.gd` do not call `add`. A place change clears the hash; the streamer adds the new tiles. Driving rules in the two traffic sims are unchanged.
