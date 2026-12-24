# LIFE API v1 (owner w28): people*.py, creatures*.py
Everything original. Nothing here is a likeness or an existing character. Intended use is mid/far distance.

Conventions: metres, seconds, radians, Z up. A character/creature stands at its local origin facing **+Y**, its right is **+X**.
Time `t` is scene seconds; Blender frame = `frame_start + t*fps`. All planning is plain numpy and deterministic by `seed`;
only the `add_*` functions import bpy. `sys.path` must contain `World/`.

## People: plan (no Blender), then add
```python
import people
v = people.variant(seed, season="winter", kind=None, umbrella=False)   # dict: height, build, clothing layers, hair, bag, colours
A = people.plan_crosswalk(a, b, width=4, n=8, t_green=12, t_clear=22, seed=1, season="autumn", umbrella=.7)
A += people.plan_sidewalk(points, width=3, per_100m=6, t0=0, t1=60, seed=2, both_ways=True)
A += people.plan_idle([(x, y, z, heading), ...], t0=0, t1=60, seed=3, poses=("wait", "phone", "chat"))
A += people.plan_hikers(points, n=2, t0=0, t1=8, seed=4)
people.add_actors(A, collection, fps=30, frame_start=1, frame_end=1801, camera=cam_xyz_or_callable, lod="auto")
```
* `points`: `[[x,y,z],...]`, ground level. Heading 0 = +Y, positive counter-clockwise (Blender Z rotation).
* `camera`: `(x,y,z)` or `f(t)->(x,y,z)`; the closest approach picks one LOD for the whole shot, so there are no pops.
* `lod`: `"auto"` or 0 (<35 m), 1 (35-90 m), 2 (>90 m). LOD 0/1 are skinned rigs with true motion blur; LOD 2 instances a shared 32-phase pose bank.
* Crosswalk actors all start after `t_green` and are off the road by `t_clear`; `plan_crosswalk` raises ValueError if that would need more than 2.0 m/s.
  It returns fewer than n only by raising, never silently. Use `people.clear_time(A)` for signal logic.
* Kinds: adult, senior, child, hiker. Poses: walk (from speed), wait, phone, chat, pockets, look, umbrella (any pose with an umbrella).
* Gait phase is a function of distance travelled; stance feet are locked to the ground at any speed 0.3-2.0 m/s.

## Creatures and performers
```python
import creatures
creatures.add_event("aerial_pair", collection, anchor=dict(pos=(x,y,z), heading=h), t0=5, fps=30, frame_start=1, seed=1, **params)
```
`anchor.pos` is the local origin below; `heading` is the local +Y direction. Returns `{"objects", "duration", "cues", "bounds"}`.
`creatures.plan_event(name, seed=1, **params)` gives the same motion as numpy arrays without Blender (for occluder and camera checks).

| event | local origin / path | duration s | main params |
|---|---|---|---|
| `armored_rider` | origin = closest point on the lane, runs along +Y | 6 | `path=[[x,y,z],..]` world points override anchor; `speed=24` |
| `aerial_pair` | midpoint between rooftops at roof level, crosses along +Y; line anchors above | 5-8 | `line=27`, `clearance=8` |
| `seabird_flock` | flight path centre, along +Y | 6-9 | `n=14`, `wind=(x,y)` world m/s, `path=` |
| `ridge_flock` | as above, mostly gliding | 8-12 | `n=9`, `wind`, `path` |
| `two_whales` | mean **water surface** between the pair, travel +Y | 10 (+ring decay) | `size=13.5`, `wind` |
| `giant_glider` | ravine centre at flight height, crosses +Y, banks once | 14-20 | `span=46`, `cloud_z=` world z of cloud deck, `sun=(x,y,z)` direction to sun |

`cues` is a list of `{"t", "id", "pos"}` for sound/FX workers (rider closest pass, whale blow, ring start, cable peak tension).
Clouds/mist, ocean displacement and occluding rooftops/columns belong to the scene; the scene must supply rider/performer occluders.
Whales return `cues` for blow plumes and rings, and also build a light plume volume and ring meshes (`fx=False` disables them).

## Variation and materials
Shared materials `Life_*` (Skin, Hair, Cloth, Knit, Shoe, Umbrella, UmbrellaClear, ...). Colours are read from object custom properties
(`life_top`, `life_bottom`, ...), so instances share meshes and materials. World wetness: set scene custom property `life_wet` 0..1.
Not provided: cyclists, scooters, boats, trains (traffic/scene owners).
