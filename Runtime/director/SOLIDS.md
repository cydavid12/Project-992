# Solids

Trunks, posts, lamps, bins, planters, rails, parapets, house walls near a road and parked cars stop a car. Swept boxes against a hash, no physics bodies: a tile holds hundreds of them, and 40 m/s at a low frame rate has to be a sweep. `Runtime/app/director/solids.gd`. The Porsche is never swept: it brakes or steers.

## How they get in
| From | When | What |
|---|---|---|
| Streets and city | `pack.gd` writes them into the tile (`StreetTile.add` for furniture, `StreetTile.walls` for parapets, sea walls and houses). Meta `solids`: 9 numbers each; `solid_batch`, `solid_of`: what draws each | level 0 only (170 m round the camera). `cast.gd` hands the numbers over when the tile enters and takes them back when it leaves |
| Nature | `nature_field.add_tile` | true trunk radius of the built plants (`TRUNK`, from plants.py). Hedges, bushes and grass give way |
| Parked cars | `parked.gd`, `later()` | one box per car, `parkN` |

A tile packed before this change has no `solids`: its furniture and houses stay without a body until it is packed again. Nothing is read back from the graphics chip while driving.
Not solid: scanned things without a modelled twin in `scans_use.json`, things the cast sets up for an event, shallow things (studs, humps, litter), what `furniture.json` gives no `collision`.

`stream(key, rows, corner, lost)` only queues. `work(us)` does the rest, called once per picture by `world_director` with 300 microseconds, nearest tile first. `remove(key)` takes effect at once, the cells are emptied later. Numbers of solids that left are used again, so a night of driving does not grow the tables.

## Nothing solid in a lane
The build moves or drops offenders (`wg_clear.py`). At run time each trunk, post and rail is checked once more against the real lanes and turns of the road graph, asked per block of 64 m. Up to 1.5 m it is moved together with its drawing, beyond that neither stands nor is drawn (`lost`). Heights count: a tree under a bridge neither blocks the bridge nor is removed for it. One log line each, 200 at most.

## Hits
A simulation car that can leave its lane (lane change, parking, pulling out) is swept, and the recorded wrecks of a crash event report what they touch. Before a recorded crash starts, `events.gd` asks `standing()` whether its wrecks would run through something fixed, and then waits for another place.
`hit(kind, position, energy, direction)` reaches `solid_fx.gd` in the cast: a tree swings and drops leaves and bark, a post leans over (its own mesh, all levels and its shadow, until the tile leaves), rails throw sparks, walls dust, a parked car glass. Below about 1 kJ (6 for glass) nothing shows: that is parking. The same place reports again after 1.2 s at the earliest.
`crumple` 0..1 per traffic car: the last metre of the nose goes back unevenly, the hood buckles, the lamp of that side is out.

## Cost
See `Runtime/teamb/wire.md`. Tests: `tests/solids.gd`, `tests/solids_wire.gd`.

## Off
`world_director.solid_world = false` before `begin()`: no hash, nothing is queued or swept. Later: the hash is retired with the next picture.
