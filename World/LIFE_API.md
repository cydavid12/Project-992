# LIFE API v2 (owner w28): people*.py
Original anonymous background people, meant for 12 m and farther. Not for close-ups. Metres, seconds, radians, Z up; a person faces local +Y.

```python
import sys; sys.path.insert(0, "<root>/World")
import people
A  = people.loop_walkers(points, width=3, per_100m=6, seed=2, season="autumn", umbrella=0.)      # pavement; path ends out of sight
A += people.loop_crosswalk(a, b, width=4, n=8, t_green=20, t_clear=32, seed=1, approach=14.)     # walk up, wait, cross, leave
A += people.plan_idle([(x, y, z, heading), ...], seed=3, poses=("wait", "phone", "chat", "pockets"))
people.check(A)                                                   # raises if the crowd at 60 s differs from 0 s
crowd = people.add_actors(A, collection, camera=xyz_or_callable, lod="auto", wet=0.)
crowd.pose(frame)                                                 # before EVERY rendered frame (30 fps, frame 1 = 0 s)
```
* There are no keyframes: `pose` writes the skinned vertices, about 20 ms per nearby person. Limbs have no motion blur of their own.
* `loop_crosswalk` raises `ValueError` if anyone would need more than 2 m/s to be clear by `t_clear`. `people.clear_time(A)` for signal logic.
* LOD by closest approach: 0 under 16 m (51k faces' vertices), 1 under 45 m (13k), 2 beyond (4k). Each person is a separate mesh; about 45 near people took 1.9 GB peak with the test scene.
* `people.variant(seed, season, kind, umbrella)`: season `spring summer autumn winter`; kind `adult senior child hiker`. 24 body shapes per season and kind; colours vary by person.
* The older `plan_crosswalk`, `plan_sidewalk` and `plan_hikers` still exist for single shots; they do NOT close over the loop.

Weak points: hair is a smooth shell, hands and faces are simple, clothes read as slightly stiff. Not viewed: umbrellas, winter and summer clothing, hikers, the crossing in motion.

## Creatures and performers
Not built. `creatures.py` does not exist; events that name it need their fallback.
