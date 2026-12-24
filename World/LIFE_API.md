# LIFE API v3: people*.py
Original anonymous background people for 8 m and farther, not for close-ups. Metres, seconds, radians, Z up; a person faces local +Y. Sheet: `Handoff/renders/people2/sheet.jpg`.

```python
import sys; sys.path.insert(0, "<root>/World")
import people
A  = people.loop_walkers(points, width=3, per_100m=6, seed=2, season="autumn", umbrella=0.)      # pavement; path ends out of sight
A += people.loop_groups(points, n=3, seed=5, season="autumn", umbrella=0., side=0.)               # 2 or 3 abreast, talking
A += people.loop_crosswalk(a, b, width=4, n=8, t_green=20, t_clear=32, seed=1, approach=14.)     # walk up, wait, cross, leave
A += people.plan_idle([(x, y, z, heading), ...], seed=3, poses=("wait", "phone", "chat", "pockets"))
A += people.chat_groups([(x, y, z, heading, 3), ...], seed=4)                                     # standing circles that talk
A += people.loop_riders(points, "bicycle", n=2, seed=6)                                           # or "scooter"; speed= m/s
A += people.loop_hikers(points, n=3, seed=7, t0=0.)                                               # packs, most with poles
A += people.vendor(x, y, z, heading, seed=8, customers=2)                                         # fruit cart, 2 x 1.6 m, customers on +Y
people.check(A)                                                   # raises if the crowd at 60 s differs from 0 s
crowd = people.add_actors(A, collection, camera=xyz_or_callable, lod="auto", wet=0., lamps=0., blur=False)
crowd.pose(frame)                                                 # before EVERY rendered frame (30 fps, frame 1 = 0 s)
```
* No keyframes: `pose` writes the vertices. `blur=True` adds a `velocity` attribute, so Cycles blurs limbs and wheels (scene motion blur must be on).
* `lamps`: bicycle, scooter and stall lamps; 0 by day, about 12 at night. Phone screens follow it unless `phone=` is given, and then light the face.
* Idle poses: `wait look phone chat pockets coffee crossed hips strap cane`. Walking: `walk strap pockets phone coffee talk poles cane`. No plan picks `cane` by itself.
* `people.variant(seed, season, kind, umbrella, **force)`: season `spring summer autumn winter`; kind `adult senior child hiker`; `force` fixes any key, such as `hat="cap", bag="none"`. 40 bodies and outfits per season and kind; colours vary by person. A seed gives a different person than in v2.
* LOD by closest approach: 0 under 12 m (31k vertices mean), 1 under 40 m (11k), 2 beyond (4k).
* `loop_crosswalk` raises `ValueError` if anyone would need more than 2 m/s. `people.clear_time(A)` for signal logic. `plan_crosswalk`, `plan_sidewalk`, `plan_hikers` remain for single shots and do NOT close over the loop.
* Tests: `python3 World/people_check.py`; pictures: `Tools/bl light World/people_sheet.py -- sun out.png`.

## Report
**Works:** all v2 calls keep their signatures; every plan closes over 60 s; feet slide under 0.02 m/s while flat. 192 sampled bodies build at LOD 0 and 1.
**Measured, 60 people, 960x540, process peak above the same scene empty:** 378 MB spread along a street (LOD 6/36/18), 619 MB packed close (20/40/0). First build 15 to 25 s, pose 0.4 to 0.7 s per frame.
**Weak:** loose hair can look spiky; hands are stiff and cloth folds do not change with the pose; coats bulge over a raised thigh; walkers keep the supporting knee a little too bent (about 18 degrees); a loaded foot can miss its mark by up to 9 mm. Dark clothes are common, so unlit people at night read as silhouettes. The cart has no steam, and its vendor is partly hidden from the front. The street in the sheet is a test set.
**Never checked:** real-time video (only stills, 5-frame-step sequences and acceleration numbers); any finished location with the new people, Tokyo included (its library calls were run without Blender and pass); memory with `blur=True`; `cane`; crossings and groups under clear umbrellas up close.

## Creatures and performers
Not built. `creatures.py` does not exist; events that name it need their fallback.
