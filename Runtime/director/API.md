# World Director (rt/director)
Open faults and what has and has not been tested: `STATUS.md`.
Drives the Porsche and everything around it: routes, traffic, people, signals, weather, sky clock, events, memory. GDScript only, engine-independent logic, headless.
```
Runtime/director/build_all.sh miami      # road graphs into cache/director/ (all places without arguments, about 10 min)
Runtime/app/tools/play.sh --headless -- --world=miami --frames=300
```
Fetching needs: netconvert (`pip install eclipse-sumo==1.29.0.1`; plain 1.29.0 fails on a fresh machine), osmium-tool, and the OpenStreetMap extracts of `World/geo_sources.json` in `cache/geo/_dl/` (New York: BBBike `NewYork`, saved as `newyork.osm.pbf`).

**Shared with rt/worldgen:** same origin (`districts/miami.json`), x east, y north, Godot = (x, z, -y). When `cache/worldgen/<place>/network.json` exists, lanes and heights are taken from it: rebuild the graph after each new network.
**Files that belong together:** the graph's header carries `network.md5` (checksum of the `network.json` it was built on), the drive carries the graph's `md5` and the same `network_md5`, and a packed world is expected to say `network_md5` in its `world.json`. `setup()` returns false when any of them disagree: `failed` holds one line with what to run, and nothing drives. A world without the entry is accepted with a warning, because it cannot be checked. Test: `tests/mixups.gd`.
**Finished set:** not in git. Every machine builds the city first, then the graph. `python3 Runtime/director/built.py pack miami` makes `built/miami/` (graph, drive, surroundings, `manifest.json` with checksums) for the final package, `built.py install miami` unpacks it into `cache/director/`; it stops when a file is damaged or the city on this computer was built from other roads. Then `Runtime/app/tools/plug_in.sh`. Data: Road data © OpenStreetMap contributors, ODbL 1.0.
**Heights:** `tests/check_height.py miami --strict` compares the drive every 5 m with the street that carries the same OpenStreetMap way, never simply the nearest height.
**Growing world:** only roads inside the area in `places.json` are ever driven (`miami-core` = the part built first). Extend `box`, rebuild; memory of old roads is dropped when the number of roads changes.

**Set path:** `paths/<slug>.json`: `edges`, `turns`, `line` (lane centre every 5 m, Godot metres), `tiles` (256 m, driving order), `landmarks` (side, distance), `streets`, `osm_ways`. The Porsche follows it; a path that does not fit its graph is refused, and then nothing drives.
A published path stays where it is: `make_path.py` prefers the roads already in `paths/<slug>.json`, and `build_graph.py` never leaves one of them out. To move a drive on purpose, delete that file first. `paths/points.json` also holds `extra_turns` ([road, next road, lane]: a turn straight into the further lane where the next block is too short to change) and `months` (`swiss-alps.winter`: used from October to May, when the Grimsel is shut; up to Guttannen, through the village and back).

## In the app: `res://director/director.gd` (Node)
As in `Runtime/app/API.md`: `setup step ego traffic route_ahead weather save_state load_state`. Graph file, first found: `<world_dir>/director.p9g`, `user://director/<slug>.p9g`, `res://director/graphs/<slug>.p9g`, `<slug>.p9g`. More:
| Call | Gives |
|---|---|
| `ego()` extra | `indicator` (-1 left, 0, 1), `indicator_l/_r` (blinking 0/1), `heave body_pitch body_roll` (springs, on top of `pitch`/`roll` of the road), `gear rpm wipers lateral` |
| `signals(r)` | lamps within r: `at` (stop line, kerb lane), `dir` of travel, `lanes`, `through left right`: -1 none, 0 red, 1 yellow, 2 green giving way, 3 green. **Draw exactly these**: cars obey them |
| `parked(r)` | cars at the kerb, stable ids; in the painted bays of `cache/worldgen/<place>/bays.json` where the city is built (`bays.py` puts them into `<place>.ambient.json`), else half a lane plus 1.12 m outside the middle of the kerb lane. Ask once a second |
| `people()` | groups on crossings: `at dir count seed walking` |
| `movers()` | trains, boats, aircraft, birds: `what kind xz dir`, `height` or `raised` |
| `guests(list)` (you call it, before `step`) | vehicles and obstacles others draw: `{id x z yaw speed length width hazard}`, optional `y`. Traffic and the Porsche react |
| `events()` | running special moments: `id t0 t1 distance bearing side seed tags` (list: `events.json`). The step context also carries `km`: metres along the car's own edge, or -1 when the edge is not on the driven loop. One big moment at a time (rare, legendary, or a crash). Crashes of other cars are at least 2400 s apart. Bearing stays inside ±0.38 rad so the chase camera can see the moment |
| `guidance()` | `to turn in onto ahead` |
| signal `place_due(slug)` | the car is in the dark of a tunnel and the clock names another place: change the world now |

Traffic kinds: keys of `KINDS` in `traffic_sim.gd` (as in `World/TRAFFIC_API.md`). Weather extra: `visibility_m temperature state rain_mm_h lightning snow_road gust`.
**Portals:** where a through road leaves the area it goes on in a straight 180 m tunnel (flags `portal_out`, `portal_in`). The world must build these mouths: positions from `graph.portals_out/in`. Inside, the car may jump to another portal or place.

## Without the app: `world_director.gd`
`begin(data_dir, state_file)`, then `frame(delta)` per picture: all ten places on the Mac's clock, 144 minutes each, state saved every minute. `resync(local)` after sleep.

## Files
`road_graph.gd` graph; `route_planner.gd` destinations and search; `traffic_sim.gd` all vehicles (`traffic_sim_next.gd` is the version being worked on, used only when `next_traffic` in `world_director.gd` is set; tests: `traffic=next`), 10 Hz, reservations at junctions, people, parking; `porsche.gd` body motion per picture; `weather.gd` with `climate.json`; `sky_clock.gd` sun, moon, tour; `world_events.gd`; `ambient.gd`; `seeds.gd`.
Graph file `.p9g`: `P9DG`, version, JSON header (names, destinations, credits, `layout` = name, type, count, offset), then plain arrays. Lane 0 is at the kerb. Index `lanes + c` is turn `c`. `foe*` = turns that cross or merge, `wide*` = turns that only a long vehicle cannot share.

## Credits to show
Each graph carries its own `credit` (OpenStreetMap ODbL; SUMO netconvert; AWS terrain tiles). Weather: Open-Meteo archive (CC BY 4.0), ERA5.
