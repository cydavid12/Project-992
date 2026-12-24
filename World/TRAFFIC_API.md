# World traffic API (owner w27)
Original, unbranded background vehicles. Metres, seconds, radians, linear colour, Z up, +Y forward, +X right (CONTRACT.md).
Files: `traffic.py` (Blender side), `traffic_geo.py` (mesh kernel, numpy only), `traffic_cars.py`, `traffic_large.py`, `traffic_small.py` (generators, numpy only), `traffic_flow.py` (lane/headway planning, standard library only).

## Origin of every vehicle
Road: road surface under the rear axle centre. Rail: rail-head height at the rear bogie pivot, track centre. Boats: waterline, amidships, centreline.

## Kinds
`traffic.KINDS` (dict name -> spec: class, length, width, height, wheelbase, wheel radius, lod triangles, stand_in).
- Cars: `compact sedan estate suv kei`
- Taxis: `taxi_yellow taxi_black taxi_white taxi_cream` (roof sign, generic word TAXI only)
- Work: `van box_truck snowplough`
- Bus: `city_bus coach`
- Rail: `tram commuter_cab commuter_mid metro_cab metro_mid`. `Library.spawn_train("commuter", cars=6)` couples cars; a cab car is turned round at the tail.
- Two wheels: `scooter bicycle` (rider on by default, `rider=False` gives a parked one)
- Water: `fishing_boat ferry sailboat speedboat`
- Exotics: `exotic_mid exotic_gt`. **Generic stand-ins, not any real model.** Spec has `stand_in: True`. No licensed exotic models exist in this project; never caption or list them as a real car.

## Use
```python
import sys; sys.path.insert(0, "<root>/World")
import traffic
lib = traffic.Library(collection=my_collection, quality="final")   # cache; one per scene
v = lib.spawn("sedan", name="T001", seed=7, lod=0)                 # paint picked from seed; or paint=(r,g,b) linear
v.place((x, y, z), heading)            # heading 0 = +Y, positive = counter-clockwise; optional pitch=, roll=
v.set_lamps(head=1, tail=1, brake=0, turn_l=0, turn_r=0)           # any channel, optional frame= to keyframe
v.drive(frame, (x, y, z), heading, distance, steer=0.0, pitch=0, roll=0)  # keyframes root, wheel spin, steering
v.add_beams()                          # optional real spot lights; use only for the nearest few vehicles
```
`Vehicle`: `.root` empty, `.body` mesh, `.wheels` list, `.kind`, `.spec`, `.set_lod(n)`, `.remove()`.
Meshes are shared between all spawns of the same kind, LOD and variant (instancing by linked mesh data). Colour and lamp state are per-object custom properties read by the shaders, so instances differ without copying meshes.

## Lamp channels (0..1, stored as `lamp_<channel>` on the body object)
`drl head tail brake turn_l turn_r reverse interior sign beacon nav`. `traffic.blink(t)` gives 0/1 at 1.5 Hz for turn signals.

## LOD
0 near (< 30 m), 1 mid (< 110 m), 2 far. `traffic.lod_for(min_distance_m)`: use the closest distance over the whole shot, then keep that LOD for the shot so nothing pops.

## Planning without Blender
`traffic_flow.plan(...)` and `traffic_flow.Sim` place and move vehicles by lane and headway; see docstrings. `traffic_flow.MIXES` holds location mixes (tokyo norway iceland alps amalfi elysium miami dubai newyork nocturne).

## Status
See the end-of-file section "Verification" for what has been rendered.

## Verification
API published first; generators in progress.
