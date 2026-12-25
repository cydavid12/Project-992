# rt/recon: photographs, reconstruction, aerial textures
**Recommendation (25 December 2026)**
1. **Judge everything against the reference library**: per place 37 to 52 tagged free photographs and a page of facts. Lab: use rows with `chase` = 2.
2. **Do not plan any place on reconstruction from free photographs.** Honest trials: of 47 free pictures each of the Vik church and the Reynisdrangar stacks, COLMAP joined **2**; of 85 of Positano, 19, giving a sparse point cloud only. No legally usable set with enough overlap was found for a street in our places.
3. **Build streets as ordinary geometry** from geodata, with facades guided by the photographs. Use splats only if the user films something (`CAPTURE_GUIDE.md`), and then for scenery at the side, never for the road.
4. **Use the aerial textures now** for ground beyond about 500 m, roofs and islands (`aerial_fetch.py`, all nine routes fetched).

## 1. Reference library
```
python3 Runtime/recon/refs_fetch.py get [place..]            # pictures of refs_manifest.csv -> cache/refs/<place>/ (1280 px; --size 1920 is very slow)
python3 Runtime/recon/colour.py miami "causeway carriageway" .25,.8,.6,.9    # median colour of a patch
```
- `refs_manifest.csv`: place, file, topic, time, weather, view, **chase** (2 = road-level view along the road, like our camera; 1 = street level, other direction; 0 = other), note, title, page, author, licence, date, position, heading.
- `FACTS_<slug>.md`: what the pictures show, with sampled colours. Colours are camera values: compare ratios within one picture.
- To extend: `find <slug>` (Commons categories in `refs_places.json`), `sheet <slug>`, then `pick <slug>`. Commons allows about 10 API calls a minute without contact details; the script waits and resumes.
- Only CC0, public domain, CC BY and CC BY-SA. **For looking and measuring only.** Do not put a picture, or a texture cut from it, into the app: CC BY-SA would bind the result, and signs, art and faces have rights of their own.

## 2. Reconstruction: what works, and on what
"Read" = taken from the project's own page or licence file on 25 December 2026; "run" = done here.

| Tool | Licence | This Linux machine (no GPU) | M5 MacBook | Input |
|---|---|---|---|---|
| COLMAP (`pycolmap` 4.2.1) | BSD | **Run.** 18 drone pictures: 24 s, all placed, 0.31 px error. Dense stage needs CUDA | Same CPU route; dense stage no | 30+ overlapping photos per object |
| OpenSplat 1.2.2 | AGPL-3 | **Built and run.** 1,000 steps at 640 px took 2 min 46 s; result an unusable blur (one held-back picture: 12.4 dB). Its own page says the CPU is about 100x slower | Metal supported (read) | COLMAP result |
| **msplat** | Apache-2.0 | No (Metal only) | **First choice.** Author's figures on an M4 Max: 7,000 steps in about 60 to 80 s, 30,000 in 700 s. An M5 will be slower than that chip; not measured | COLMAP result |
| **Brush** | Apache-2.0 | Needs a GPU through Vulkan; not tried | Second choice, has a viewer and masks (read) | COLMAP or Nerfstudio result |
| OpenDroneMap / its successor ODX | AGPL-3 | CPU route by Docker, not tried (no Docker daemon here) | ODX has native Apple Silicon releases (read) | Drone survey |
| Nerfstudio, gsplat, LichtFeld Studio | Apache-2.0, Apache-2.0, GPL-3 | No: CUDA | No: CUDA | |
| Original Inria splatting code | **Research only** | Do not use | Do not use | |
| Map Anything | Code Apache-2.0; weights: only `map-anything-apache` is Apache-2.0 (4.9 GB), the default is CC BY-NC | Has a CPU path; not tried | Not tried | Few photos, gives coarse shape and cameras |
| Depth Anything 3 | Only small ones (BASE) Apache-2.0; LARGE and GIANT, which give splats, are CC BY-NC | Not tried | Not tried | Few photos |
| VGGT | Default weights CC BY-NC; a commercial version sits behind a request form | Do not use | Do not use | |

The network models can place difficult pictures, but their output is coarse. They would not turn holiday photographs from different years into a clean facade. That is a judgement, not a test.

**Trials with real pictures of our places** (`sfm_test.py`, all free Commons photographs of one category, 1280 px)

| Set | Pictures | Placed together | Why |
|---|---|---|---|
| Church of Vik | 47 | **2** | summer, snow, night, interior; far apart |
| Reynisdrangar stacks | 47 | **2** | silhouettes, mist, different sides |
| Positano hillside, first try | 85 | **19** | beach and west road views match: 2,993 points of the house slope, views up to 35° apart; far too thin for a picture |
| Control: 18 drone pictures of one field and wood (BSD) | 18 | **18** | made for the purpose: the tool chain is fine |

**Ready-made sources:** Tokyo PLATEAU (already used by `World/`) is the only place with official photo-textured buildings; textures are small. No open photo-textured mesh was found for Miami, Manhattan, Dubai, Positano, Lofoten, Vik or Grimsel (searched, not proven absent). Melbourne publishes a 2 cm photo mesh (CC BY in most listings, one says "not specified"): real Victorian and tower blocks from the air, wrong city, soft at street level; only thinkable as far skyline filler for a fictional place. OpenAerialMap could not be reached from here. Commercial 3D tiles, maps and street views are excluded by our rules.

## 3. Splats in Godot 4.8 on Metal
| Plug-in | Licence | State |
|---|---|---|
| **GDGS** 3.3.0 (ReconWorldLab) | MIT | Active, Godot 4.3+. *Compute* mode: exact order, Forward+ only, about 2.8 GB at 6 million splats. *Raster* mode: ordinary transparent quads, 144 bytes a splat, works with depth and MSAA; sorting may lag 1 to 3 frames |
| FoveaCore 0.3.1 | MIT | Pre-release for 4.7; rendering parts called experimental by its author |
| GodotGaussianSplattingNodes | MIT | Thesis work, several diverging branches |
| 2Retr0 / haztro | MIT | Older demos |

- **Nothing here was seen running.** The render test of GDGS was not permitted in this session, and none of the pages mention Metal. Treat Metal support and frame cost as unknown until one build has run on the Mac.
- If it is ever used: *Raster* mode, at most about 1 million splats loaded (144 MB), always behind ordinary geometry. The budget is our estimate, not a measurement.
- **When splats break at driving angles** (known behaviour of the method; not tested here): from any side that was not filmed; closer than the camera that filmed them (blur, needles); in fast turns (order lag); at the borders of the captured area; glass, leaves and wires.
- **They do not follow our light.** Sun, shade and weather are baked in. GDGS can only darken and cast rough shadows. With our changing clock and weather one capture fits one time of day: this alone rules them out for near scenery.
- **Would help:** a cliff or landmark facade beyond about 50 m, passed on one side, filmed in overcast light. **Would not help:** road, kerbs, cars, people, water, vegetation near the car, night scenes, skylines (an impostor made from our own geometry is cheaper and follows the light).
- For the same captured data, a **textured mesh** is the better product for us: it takes our light and weather and costs little. Splats second.

## 4. Capture guide
`CAPTURE_GUIDE.md`, one page. Most useful for the least effort: overhead photographs of real asphalt, paint and walls.

## 5. Aerial textures for far ground
```
pip install rasterio pyproj numpy pillow
python3 Runtime/recon/aerial_fetch.py [place..] [--layer near|far]     # cache/aerial/<place>/{near,far}.jpg + .json, 1 to 3 minutes a place
```
Same local metres as `World/geo.py` (x east, y north, origin = start of the drive; New York: 40.7615, -73.9815). The JSON gives `west`, `south`, `step`, size and the **credit that the app must show**. Sizes: `aerial_manifest.csv`.

| Place | Near | Far | Licence |
|---|---|---|---|
| Miami, Ocean Drive, Manhattan | USGS NAIP Plus, 0.5 to 0.6 m | Sentinel-2, 10 m | US public domain; Copernicus |
| Grimsel | SWISSIMAGE, 0.5 m (source 0.1 m) | SWISSIMAGE, 2 m | swisstopo free geodata, "©swisstopo" |
| Tokyo | GSI photo tiles, 0.6 m | Sentinel-2 | Public Data License 1.0: name GSI and say it was edited |
| Dubai, Positano, Lofoten, Vik | **Sentinel-2 only: 10 m**, stored at 5 m | Sentinel-2 | Copernicus: "Contains modified Copernicus Sentinel data" |

- All 18 pictures were fetched and looked at (small). None was seen in the engine.
- **Limits:** shadows and buildings are painted into the ground (towers lean in Manhattan and Tokyo): use beyond about 500 m, or where our buildings cover it. 10 m pixels are colour only: put detail textures on top. Sea is nearly black and has seams between dates: mask it and use our water. Colours differ between sources: match them to our ground. Summer only, no snow.
- **Better pictures that we may not simply take:** Norway's orthophotos (Norge i bilder) are listed under a restricted licence, not CC BY. Iceland: free CC BY 4.0 pictures exist, but near Vik the public list only showed aerial mosaics from 1975 to 1996. New York City's own 2024 pictures point to general website terms, so NAIP is used. No open aerial source was confirmed for Dubai or Campania; Italian AGEA pictures seen so far are non-commercial or closed.
- Nocturne and Elysium are invented: no aerial source. Grimsel rock (0.1 m source) can serve as cliff-top colour for Elysium.

## Not possible, or not done
- Photoreal street reconstruction of any of our places from free material.
- Any statement about splat speed on the Mac.
- Street-level photographs are thin for Amalfi, Lofoten and Grimsel (2 to 5 road views each); for Dubai and Manhattan many are 10 or more years old. Commons' text search was overloaded, so only category listings were used: more pictures exist (`find --search`).
