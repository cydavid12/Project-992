# Solids

Swept boxes against a hash. No physics bodies: a tile can hold thousands of trees, and 40 m/s at a low frame rate is one sweep. `Runtime/app/director/solids.gd` — `add(kind, transform, size, tile)`, `remove(tile)`, `guard`, `sweep`, `nearest_ahead`. Signal `hit(kind, position, energy, direction)`. Cast draws the shake, the bent post and the leaves.

A circle (tree, vertical post) is stored in its centre cell only. The query grows by the widest radius, so the same hits are found. On this machine the 5,000-solid, 60-car frame measured 197.75 µs (the test still asks for under 300). Only a car that can leave its lane is swept.

## Nature

A plant is already in engine axes, relative to the tile corner: `[x, y, z, yaw, scale, hue, dry]` (`place.py` stored map y as −z). `species.json` `radius` is the crown, not the trunk. Trunk radius `clampf(0.045 * height * scale, 0.04, 0.45)`, half of that for a name that starts with `palm`. Grass, rocks, tree pits and plants under about 1.2 m are not solids.

`nature_field.add_tile` enqueues trunks; `remove_tile` drops them, including ones still waiting. The hash key is `n:` plus the tile, so it cannot collide with a street tile of the same index. A trunk in the corridor is not drawn (scale 0, and `follow` skips it) or the plant is shifted to the spot the solid moved to. `nature_world.follow` inserts about 200 a picture.

## Streets and parked cars

`StreetTile.claim(node, tile, origin, solids)` reads the live `f_*` meshes (detail level 0 only). `furniture.json` collision stays Blender z-up: a box is centre plus size, a cylinder is `x, y, z0, z1, r`. A vertical cylinder is a post of that radius, including a planter. A rail or a wall is a segment, length along local X. Empty collision is skipped. `release` plus `solids.remove("s:" + tile)` when the tile node leaves. A lod swap claims the new node first; the old node's free does not wipe that claim.

`CastParked` enqueues a kerb car (`parkN`, width and length from the traffic kinds). One that stands in the lane is hidden and not tried again. A sim car with `park > 0` is swept on its own and is not one of these.

Baked bridge meshes: vertices within 1.05 m of the top become wall segments, at most 80. A filled deck's interior cells are skipped, and a cluster smaller than 8 m (a pier) is skipped. The outer ring of a flat deck can still become segments; the corridor drops any that stand in a lane. The mesh itself still draws. There is no city mesh in this tree, so this was not seen on a real bridge.

## Cast, shake, crumple

`hit` is connected once. Leaves and bark chips for a tree, sparks for a rail, a bent post for about 8 s (the straight instance is hidden), glass for a parked car, dust for a wall. No full-screen pass.

The crown shakes from `nature_shake` (one mat4, four hits) and `nature_shake_on`. While that float is 0 the vertex shader returns on the first compare. Bark moves less, the far card less than the crown. `Nature.globals()` adds the two values; they are not in `project.godot`.

`crumple` (0..1) is published on the traffic dictionary. The traffic shader reads it: the nose shortens, the hood lifts a little, and one headlamp goes out past about 0.35. Slot 0 is never passed in. The Porsche brakes or steers on its own. `sim.guests` is not written back.

## Spread, and switching it off

`later` hides or shifts the drawing immediately and queues the solid. `pump` inserts a few hundred a picture (director 240, nature 200, cast 240). `remove` also drops anything still queued for that tile.

`world_director.solid_world` (default true). Set it false before `begin()` and the hash is never created. Set it false later and `frame` calls `retire()`: `Solids.world` becomes null, new tiles enqueue nothing, and the sweep stops. Meshes already hidden stay hidden.

## Cost

Steady picture: 0 extra texture reads, 0 extra passes, 0 extra triangles. The shake uniform is one compare per plant vertex while nothing has been hit. Crumple is an instance uniform with an early-out, same pass. After a hit, a few particles and, for a post, two short cylinders (about 64 triangles) for a few seconds.
