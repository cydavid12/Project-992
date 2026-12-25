# Chase car API
The finished car, reduced for the chase camera (behind, up to 45 degrees to either side, 6 m and more away), kept as one cached file per quality level.

**One line of change** in a scene that calls `common.build_car(quality, ...)`:
```python
import chase; ctx, built, errors = chase.build_car(quality)      # was: common.build_car(quality)
```
Same names, parents, materials, lamps and return value, so `Motion/apply.py`, `CarWeather`, `car_wet`, wipers, wing and lamps need no change.

- **First call on a machine** builds the finished car in a second Blender process and reduces it: about 11 minutes on 4 cores, once per quality. Later calls append the file in under a second.
  To do it ahead of time: `chase.ensure("draft")`, `chase.ensure("final")`. Parallel calls wait for each other.
- **File:** `cache/vehicle/chase_<quality>_<key>.blend` (never in git). The key covers every `Vehicle/*.py`, `*.json` and the Blender version: change any of them and the next call builds again. `P992_CHASE_CACHE` moves the folder, `P992_CHASE_THREADS` sets the threads (4). Log and part list lie next to the file.
- **Not for** cameras in front of the car, beside it beyond about 48 degrees, or closer than about 5 m: the nose is coarse and unseen parts are gone. Use `common.build_car` there. One car per file; `parts=` is refused.

## How it is reduced (`chase_reduce.py`, `chase_view.py`)
1. Pictures of triangle numbers from 15 chase positions (wheels and wing in changing poses) and 22 all round and below, looking through glass, sort each triangle: seen, open to the outside, never seen.
2. Never seen: removed (emitters and glass stay). Others: edge collapse while the surface moves less than 0.05 mm (seen), 0.1 mm (wheels), 0.6 mm (cabin), 1 mm (open, unseen), for 99 % of points; the finished car's normals are laid over the result.
3. Untouched: glass, wipers, plate, rear lamps, engine panel, small visible parts.
4. Car materials other than lamps get `emission_sampling = "NONE"`. Without it, `sky_blender.apply_haze` turns every hazed car triangle into a lamp (2 GB in Dubai).

## Checks
`chase_check.py` (usage in its header) renders identical-camera pairs, compares them, and tests wheels, wing, wipers, lamps and weather. Sheet: `Handoff/renders/chasecar/chase_pairs.jpg`.

## Report
**Memory, peak GB** (draft, loop frame 0, 1280x832, 4 samples; one run each):

| | finished car | chase car | no car |
|---|---|---|---|
| Dubai | 7.21 | 4.10 | 3.64 |
| Swiss Alps | 4.44 | 3.41 | 2.72 |
| empty scene, draft / final | 2.48 / 2.77 | 1.70 / 1.68 | 1.15 |

**Time:** car ready in 2 to 10 s inside a scene instead of 210 to 227 s. First build 662 s draft, 858 s final (other jobs running). Render time did not change measurably.
**Triangles:** 4.16 M to 1.33 M (draft), 5.34 M to 1.24 M (final). Of the draft build, the body takes about 80 % of the time; wheels hold the most triangles.
**Pictures** (2560 px, 40 samples, denoised), mean difference of 255: day 0.15, night 0.28, rain film 1.18. By eye the same. Magnified: lamp glints and highlight lines on the bumper edge shift by about a pixel; rain speckle differs, partly render noise.
**Works as before:** names, parents, materials, lamp keys, wheels, wing raised, wiper sweep.
**Differs:** beads, water runs and the Alps' snow clumps are strewn over triangles, so they land elsewhere.
**Not checked:** a moving clip, the Mac, final quality in a location or in rain, the bead layer side by side, other locations, departure and arrival clips.
**Baseline:** all figures predate the haze fix now on main (`apply_haze` sets emission sampling itself), so the finished car's Dubai figure will be lower today. Not measured again.
**After the car is reworked:** nothing to do, the changed sources trigger a new reduction at the next call. Renamed glass, wiper or plate parts must also be renamed in `EXACT` in `chase_reduce.py`. Run the pairs in `chase_check.py` again: the pictures above show the earlier car. Where quality alone counts, `common.build_car` stays the reference.
