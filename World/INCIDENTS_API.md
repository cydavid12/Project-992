# Incidents and celebrations API (branch lib/incidents)
Sheet: `Handoff/renders/incidents/sheet.jpg`. Checks: `Tools/bl light World/incidents_check.py`. Strips: `Tools/bl light World/incidents_sheet.py -- OUTDIR spin_wet`, `World/celebrations_sheet.py -- OUTDIR fireworks`.
Every object has `pose(frame)`: call it before rendering each frame. The result depends on the frame only. `t0` = start in scene seconds, 30 fps, frame 1 = 0 s.

## 1. Crash events (`incidents.py`; physics `_sim`, meshes `_props`, Blender `_fx`)
```python
import sys; sys.path.insert(0, "World")
import incidents
e = incidents.plan("spin_wet", side=1, seed=0)     # side=-1: left-hand traffic. Numpy only.
s = incidents.build(e, at=(x, y, 0), heading=h, cars={"car": my_supercar_root}, ground=None, night=False, lamp_gain=1., t0=5.)
s.pose(frame)
e.ego.at(t)                                        # Porsche plan: x, y, heading, speed, accel, brake (event frame)
incidents.aftermath("barrier").pose(frame)         # or "loaded", "snow": police car, recovery truck, cones, marks
```
Event frame: +Y along the event's road, +X right. x = 0 is the Porsche's lane for the spins and the crashing vehicle's own lane for the others. Without `cars`, World/traffic vehicles are used.
Own root: origin on the road under the rear axle, +Y forward; wheels are objects with "wheel" or "spin" in the name; lamps go to `on_lamps(root, channels)` or to `lamp_*` properties. `furniture=False` leaves out rail and bank; `patch=False` the wet or dusty film. `ground(x, y)` gives road height.
Skid marks, debris and crumple stay after the event. Smoke grids go to `P992_INCIDENT_CACHE` (default: temp folder).

| Event | Form | Space (length x width) | Porsche reaction | Smallest gap |
|---|---|---|---|---|
| `spin_wet`, `spin_dust` | branch | 150 x 9.5 m, two lanes one way, barrier 7.3 m from the Porsche lane | supercar has just overtaken at 25 m/s; lift 1.0 s, brake 3.4 m/s2 to 8.5 m/s, move 0.9 m over inside the lane, go at 6.6 s | 1.3 / 1.9 m |
| `merge_touch` | patch | 75 x 7.5 m, oncoming (heading + pi) or side street | lift at 2.2 s (1.6 m/s2 to 11 m/s), hold lane | 1.6 m (trim) |
| `spill_boxes`, `spill_lemons`, `spill_hay` | patch | 150 x 9 m, oncoming (heading + pi), 5 m of verge outside | brake 2.2 m/s2 to 12 m/s, move 0.4 m out | 2.2 m |
| `hydrant` | patch | 55 x 12 m, empty 3 m pavement | lift 1.7 s, brake 3 m/s2 to 5.5 m/s, move 0.7 m out, wipers twice | 4.2 m |
| `snowbank` | patch | 70 x 8 m, bank face 3.6 m from the car's lane centre | lift 1.3 s, brake 2.1 m/s2 to 7.5 m/s | 3.6 m |
| aftermath | set | 75 x 5.2 m, one lane and shoulder | pass one lane over at 12 m/s or less | not computed |

"Patch" events assume the Porsche follows the plan above. If the base loop does not slow there, re-time or use a branch clip, and run `e.check()` with your own plan.

## 2. Sky (`celebrations.py`) and street dressing (`celebrations_dress.py`)
```python
import celebrations as C, celebrations_dress as D
C.FireworksScene(C.Fireworks(C.season_show("new-york", "2026-12-31T21:05", 60), north_deg=n), scene, cam)
C.LightningScene(sky.lightning_schedule(state, 60), scene, cam)     # state made with sky_state(..., north_deg=n)
C.SkyFire(scene, cam, C.shower(state, 60, boost=10), C.Fireball(start_dir, end_dir, t0=1, sunlit=False))
C.Rainbow(state, scene, cam)                                        # weather shower or recent_rain
C.LanternScene(C.Lanterns(170), scene, cam)
D.Dress("winter", "village", D.anchors_from_kit(kit, 15., centre_line), gain=r["lamp_gain"])
```
Themes `halloween winter newyear lanterns`; places `city village mountain`. Dressing closes over 60 s; the other items are one-off events.
Create these AFTER `sky_blender.apply_haze()`. Set `cam.data.clip_end` to 60000 or more for meteors. Fireworks obey the season gates and never come nearer than 1.5 km.
The lit cloud deck adds light over the sky picture: match `cloud=dict(base=, cover=)` to the weather.

## Report
**Works:** all checks pass: gaps, braking within Motion's 3.5 m/s2, same frame whatever came before, own root object, mirrored side on sloped ground, bow colour order. All events viewed as strips at chase distance.
**Cost** (480 px, 16-24 samples, 1 thread): crash frames 5-22 s, sky 7-22 s, dressing 20-43 s; build 1-22 s; peak 0.5-1.4 GB.
**Weak:** smoke hides the spinning car for about a second; the truck hides its falling load until late; the taxi's kerb is not modelled and gives no bump; the rail dent is only visual; crumple is slightly soft close up; Halloween is dark in village and mountain; paper lanterns look pale.
**Never checked:** real supercars (branch not pushed yet), real location scenes, moving-video playback, aftermath gap, haze on smoke, full resolution, automatic mapping from `season.dressing` cues (themes are chosen by hand).
**Not built:** Tokyo wall tap, boat aground, villain roll. Meteor strips use ten times the real rate.
