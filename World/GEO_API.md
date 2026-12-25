# Real places: open geodata in local metres
Which stretch of road, what is seen and what must not be missing: `Shared/REAL_PLACES.md`. Addresses, licences, credits, checksums: `World/geo_sources.json`.

```
apt-get install -y osmium-tool; pip install numpy scipy shapely pyproj rasterio osmium pyarrow lxml mapbox_earcut pillow   # fetching only
python3 World/geo_fetch.py amalfi tokyo dubai miami miami-ocean norway iceland swiss-alps          # into cache/geo/<place>/ (never committed)
```
```python
import geo                                       # numpy only: works inside Blender
p = geo.Place("tokyo")
pos, yaw = p.at(560, u=-1.6)                     # 560 m along the drive, 1.6 m left of the mapped line
v, tri, code = p.mesh(p.buildings[0]["mesh"])    # code 1 roof, 2 wall, 3 ground, 0 unknown
v = p.to_drive(v)                                # pack coordinates: start on the road, +Y = first metres of the drive
```
- **Frame:** x east, y north, z above the source's sea level, origin = start of the drive. `to_drive` turns it into the pack frame.
- **`p.path`, `p.s`, `p.length`:** drive line every 5 m with height. `route.osm_ways` lists the map ways used, in driving order. The line is the mapped way: road centre on two-way roads, middle of the carriageway on divided roads.
- **`p.terrain`:** grids, finest first (`x0, y0, step, z[north, east]`). `p.height(xy)`; `p.benched()` cuts and fills the finest grid to the road.
- **`p.buildings`:** `rings`, `ground`, `height`, `floors`, `kind`, `name`, `distance`, `mesh` (Tokyo). **Always read `height_from`:** `measured`/`height` = from the source, `floors` = storeys x 3.1 m, `estimate` = our guess. `p.tops(b)` gives bottom and top of a block.
- **`p.roads`:** `lanes`, `width`, `oneway` (1 along the line, -1 against, 0 both), `maxspeed`, `bridge`, `tunnel`. `None` = the map does not say; `lanes_guess` is ours.
- **`p.water`, `p.lines`, `p.areas`, `p.points`:** everything else on the map with its OpenStreetMap tags (walls, cliffs, rails, shops, crossings).
- **`p.meshes`** (Tokyo): `tran_*` road areas, `frn_CityFurniture_<code>` street furniture, `veg_*` trees, `brid_*` bridges; the per-triangle code is the object number. Furniture codes: 1000-1200 paint (1110 crossing, 1120 stop line), 2000 fence or wall, 3110-3150 signs, 4020 subway entrance, 4200 lamp, 4800 pole, 4900 signal, 5610 manhole, 8010 bus stop, 8150 tactile paving, 9001 standing sign. Road codes: 1000 carriageway, 1020 junction, 2000 pavement, 3000 island.
- **Clay proof:** `Tools/bl light World/geo_clay.py -- tokyo 330,560,850 out.png`.
- **Credit:** `p.credits` must appear in the app's credits. OpenStreetMap and Overture data are ODbL: a published *database* made from them must stay ODbL; pictures only need the credit.
- **OpenStreetMap extracts are re-made daily**, so their checksum may differ from ours (a note is printed). All other files must match. Overture deletes old releases after some weeks; the fetcher then takes the newest and says so.

## Chapters of the long drives
```
python3 World/geo_fetch.py tokyo:8        # chapter 8 -> cache/geo/tokyo/ch08/
```
`geo.Place("tokyo", 8)` or `geo.Place("tokyo:8")` has the same interface; its origin is the start of that chapter. Without a number you get the first stretch to build. Chapter list: `geo_sources.json`, `tours`. To change a route, edit the stops in `World/geo_tours.py` and run `python3 World/geo_tours.py tokyo` (this rewrites the chapters without their `seen` lists).
- Terrain and city-model tiles for chapters are chosen at run time, so they have **no checksum in advance**. Miami's western tiles are large (up to 451 MB).
- **Buildings over the road:** structures above a street are drawn down to the ground and then block it: Tokyo chapter 8 at 79 to 354 m, Amalfi chapter 9 at 539 to 564 m. The eight first stretches were tested for this except Norway, Iceland and the Swiss Alps. Test every other chapter before use.

## Report
**Works:** eight stretches in seven places are fetched, load in Blender and were viewed as clay from the chase camera (`Handoff/renders/realplaces/`). Tokyo is by far the richest (real shapes, paint, lamps, signals); a photograph confirms the corner building at 560 m.
**Wrong or weak:** see "Weak in the data" on each page. Main ones: Amalfi, Norway and Iceland house heights are estimates; Dubai ground level is modelled; no source here has facades, colours or railings. Tunnels are not cut into the terrain. In the clay views the ground hides some road at sharp bends.
**Chapters:** 120 planned; one later chapter per place was fetched (all seven worked, route lengths as planned) and three were viewed. The other 113 were never fetched.
**Never checked:** fetching on a Mac; the slow fallback without `osmium-tool` since its last change; a second machine getting identical results.
**Measured (4 cores):** fetch 80 s for Tokyo, under 60 s for each other place once downloaded; about 1.9 GB of downloads; result 0.5 to 15 MB per place. Memory was not measured.
