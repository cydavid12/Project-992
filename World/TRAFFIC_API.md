# World traffic API (owner w27)
Original, unbranded background vehicles that repeat exactly every 60 s. Metres, seconds, radians, linear colour, Z up, +Y forward, +X right.
Files: `traffic.py` (Blender side), `traffic_flow.py` (planning, numpy only), `traffic_cars.py`, `traffic_large.py`, `traffic_geo.py` (generators, numpy only).
Origin of every vehicle: road surface under the rear axle centre. Heading 0 = +Y, positive = counter-clockwise.

## Kinds (`traffic.KINDS`)
Cars `compact sedan estate suv kei`; taxis `taxi_yellow taxi_black taxi_white taxi_cream` (roof sign, generic word TAXI); `van box_truck snowplough`; `city_bus coach`;
`exotic_mid exotic_gt`: **generic stand-ins, not any real model** (`stand_in: True`); never caption them as a real car.
Not built: articulated lorries, trams, trains (Tokyo has its own), scooters, bicycles, boats.

## Whole scene
```python
import sys; sys.path.insert(0, "<root>/World")
import traffic, traffic_flow as fl
lib = traffic.Library(collection, region="newyork", gain=1.)       # region sets mix, paints, plates, dirt and traffic side
road = fl.Path(points, offset=1.8)                                 # offset is to the right of travel
units  = fl.stream(road, "newyork", speed=12, count=9, seed=1, stops=[(90, 20, 38)])   # enters and leaves; red from 20 s to 38 s
print(fl.check(units))                                             # raises on overlap or if the plan does not close
pb = lib.play(units, near=lambda t: camera_xyz(t), wet=0., night=False, beams=0)
pb.pose(frame)                                                     # before EVERY rendered frame (30 fps, frame 1 = 0 s)
```
Regions: `tokyo norway iceland alps (swiss-alps) amalfi elysium miami dubai newyork (new-york) nocturne`. Only `tokyo` is left-hand traffic (driver and bus doors swap sides).

* `stream`: finite stretch; put both ends out of sight. `ValueError` if a queue cannot clear within 60 s. `stops` = `(line_s, t_red, t_green)`.
* `oncoming(path, region, count, laps=1, repeat=1)`: opposite lane of the ego lap; path runs in THEIR direction. Speed is `laps * length / (repeat * 60)`, the only speeds that close.
* `companions(path, region, ego_s, offsets)`: cars travelling with the ego, with a slow periodic drift.
* Closed circuit: `fl.Path(points, closed=True)`. Straight scenery repeating per lap: set `path.repeat = (dx, dy, dz)`, the world step of one lap in the path's direction; each car is then drawn in the copy nearest `near(t)`.
* `light_only=True` leaves out buses and trucks. `looks=[...]` fixes the vehicles (`fl.look` format).

## Single vehicles
`v = lib.spawn("sedan", seed=7, lod=0, paint=None, dirt=None, wet=0)`; `v.place(pos, heading, pitch, roll, steer, wheel)`; `v.drive(frame, ...)` keyframes the same;
`v.set_lamps(head=1, tail=1, brake=0, turn_l=traffic.blink(t))`; `v.set_state(wet=, dirt=)`; `v.add_beams(700)` real spots for the nearest few; `.set_lod(n) .show(on) .remove()`.
Lamp channels 0..1: `drl head tail brake turn_l turn_r reverse interior sign beacon`. `gain` scales all lamp emission to the scene exposure.
`wet` adds water beads and gloss, `dirt` adds road film rising from the sills. Meshes are shared per kind, LOD and wheel style; colour, dirt and lamps are per-object properties.
LOD from closest approach over the whole loop: 0 under 22 m (cars 100-130k triangles), 1 under 90 m (about 20k; buses 55k), 2 beyond (2-4k).
Glass, lenses and cabins need `cycles.transparent_max_bounces >= 12`. Add lamp bloom in the scene's compositor; none is built in.

## Verification
Rendered and viewed: sedan, taxi_yellow, taxi_black, suv, compact, estate, van, box_truck, city_bus, day and wet night.
Built but NOT viewed closely: kei, taxi_white, taxi_cream, coach, snowplough, both exotics, left-hand buses, turn signals, water beads up close.
Closure in Blender, frame 1 against 1801: lap 0.1 mm including wheel phase, signalled street 0.
