# World traffic API v2 (owner traffic2)
Original, unbranded background vehicles that repeat exactly every 60 s. Metres, seconds, radians, linear colour, Z up, +Y forward, +X right.
Files: `traffic.py` (Blender side, materials, playback), `traffic_flow.py` (planning), `traffic_cars.py` (car data sheets), `traffic_large.py`, `traffic_small.py`; shared: `traffic_shell.py` (body surfaces), `traffic_parts.py` (lamps, glass, wheels, cabins), `traffic_people.py` (drivers and riders from World/people), `traffic_text.py` (plate and sign lettering), `traffic_geo.py` (mesh kernel). All but `traffic.py` need numpy only.
Origin of every vehicle: road surface under the rear axle centre. Heading 0 = +Y, positive = counter-clockwise.

## Kinds (`traffic.KINDS`)
Cars `compact hatch sedan estate suv suv_large kei kei_van` (`suv_large`: boxy desert 4x4; `kei`, `kei_van`: small box-shaped city car and van); taxis `taxi_yellow taxi_suv taxi_black taxi_white taxi_cream`; `van delivery_van box_truck snowplough`; `city_bus coach ski_bus`;
`three_wheeler` (lemon carrier), `scooter scooter_box motorcycle` (rider included, one wheel per axle);
`exotic_mid exotic_gt`: **generic stand-ins, not any real model** (`stand_in: True`); never caption them as a real car.
Not built: articulated lorries, trams, trains (Tokyo has its own), bicycles, boats.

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
Regional variants (`flow.VARIANTS`: hatch, delivery_van, taxi_suv, suv_large, kei_van, ski_bus, three_wheeler, two-wheelers) replace a share of the older kinds after the main draw, so existing seeds keep their order and timing; appearance can change.

* `stream`: finite stretch; put both ends out of sight. `ValueError` if a queue cannot clear within 60 s. `stops` = `(line_s, t_red, t_green)`.
* `oncoming(path, region, count, laps=1, repeat=1)`: opposite lane of the ego lap; path runs in THEIR direction. Speed is `laps * length / (repeat * 60)`, the only speeds that close.
* `companions(path, region, ego_s, offsets)`: cars travelling with the ego, with a slow periodic drift.
* Closed circuit: `fl.Path(points, closed=True)`. Straight scenery repeating per lap: set `path.repeat = (dx, dy, dz)`, the world step of one lap in the path's direction; each car is then drawn in the copy nearest `near(t)`.
* `light_only=True` leaves out buses and trucks. `looks=[...]` fixes the vehicles (`fl.look` format).

## Single vehicles
`v = lib.spawn("sedan", seed=7, lod=0, paint=None, dirt=None, wet=0)`; `v.place(pos, heading, pitch, roll, steer, wheel)`; `v.drive(frame, ...)` keyframes the same;
`v.set_lamps(head=1, tail=1, brake=0, turn_l=traffic.blink(t))`; `v.set_state(wet=, dirt=)`; `v.add_beams(700)` real spots for the nearest few (needed for light pools on the road); `.set_lod(n) .show(on) .remove()`.
Lamp channels 0..1: `drl head tail brake turn_l turn_r reverse interior sign beacon`. `gain` scales all lamp emission to the scene exposure.
`wet` adds water beads and gloss, `dirt` adds road film rising from the sills. Plates, bus destinations and trading names are invented texts chosen by the vehicle's `seed`. `v.wheels` has 4, 3 or 2 entries. Two-wheelers lean in bends in `play`; otherwise pass `roll`.
Meshes are shared per kind, LOD and wheel style; colour, dirt and lamps are per-object properties.
LOD from closest approach over the whole loop: 0 under 22 m (whole car with wheels 250-320k triangles, bus 370k, two-wheeler 70-80k), 1 under 90 m (about 40k; buses 90k), 2 beyond (3-5k).
Glass, lenses and cabins need `cycles.transparent_max_bounces >= 12`. Add lamp bloom in the scene's compositor; none is built in.

## Verification and report
Sheet: `Handoff/renders/traffic2/sheet.jpg`. All kinds viewed by day at LOD 0, some on a wet night; also water beads, umbrellas, a left-hand bus, LOD 1 (sedan, SUV, motorcycle) and 2 (SUV), and six frames of a moving street. Closure 0.0 m in five regions; `incidents_check.py` passes.
Measured at LOD 0: Cycles memory 36-41 MB for cars and vans, buses 49-51, truck 27, motorcycle 12. Blender's own mesh copy adds 6-33 MB, so **a bus totals about 85 MB and an SUV about 66 MB, over the 60 MB target**. First build: car 5 s, bus 15 s.
Weak:
* Riders' clothes and faces are plain: keep beyond 3 m. They keep their feet up at a stop and do not steer.
* Tyres have no tread blocks. Coach side glass is opaque.
* A slightly jagged reflection remains under the hatchback rear glass at 2 m.
* sedan, taxi_yellow, taxi_cream share a body; so do estate, taxi_white, and suv, taxi_suv.
* World/people: a coat shows black patches at about 6 m under an umbrella (people's file, not fixed here).

Never checked: LOD switch in motion, blinking signals in motion, dirt above 0.5, the nine locations' own scenes, 2560x1664.
