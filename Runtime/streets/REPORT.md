# Streets: state on 25 December 2026
All pictures come from a software rasteriser (lavapipe). Nothing here has run on a Mac; no frame time is known. A maker's view, not a score: the lab must judge.

## Works
- One road shader (lines, wear, cracks, tar, weather in one opaque pass) with presets for all ten places; overlays for crossings, arrows, patches, covers, skids; kerbs, pavements, ramps, watertight junctions.
- 103 original furniture assets, 34 to about 2,400 triangles, three detail levels, collision shapes; 61 sign faces with invented names.
- On the real Miami network (rt/worldgen tiles): about 8,000 items, signals from the real junction data. Furniture adds about 160,000 triangles and 250 draw calls to the Collins Avenue view.
- The combined setup was built for tiles 11,-2 to 12,-1 only, not for the whole district. The shop windows in `app_scans.jpg` are a dark stand-in: the factory's baked rooms were not built here.
- Junctions: of 800 random ones 10 still fold a pavement, by at most 0.2 square metres, all at 3 m radius (before: 525 of 867), and 2 fold the asphalt.
- Checked by `test_streets.py` on the bench junction: no pinholes, nothing floating, overlapping or on the carriageway. `test_shaders.gd`: all shaders compile.
- Texture memory, compressed: about 180 MB for everything, shared by all tiles.

## Sheets (Handoff/renders/streets/)
`miami.jpg`, `regions.jpg` photograph beside capture; `app_before_after.jpg` the same three app views before and after; `app_noon_night.jpg` Collins Avenue in the app's light, lamps lit by rt/light's rig; `app_scans.jpg` scanned objects and rounded kerbs; `miami_wet_night.jpg`, `furniture.jpg`.
Photographs: KartaView contributors, CC BY-SA 4.0. The sheets that contain them are therefore CC BY-SA 4.0 too.

## Road against real photographs (`Handoff/renders/calibration/road_before.jpg`, `road_after.jpg`, Ocean Drive, day)
Tool values, all against the same ranges from 113 drives: grain 0.78 -> 1.09 (real 0.99), patches and cracks 0.76 -> 0.85 (real 1.72), large wear 0.82 -> 0.90 (real 2.55), spread of brightness 10 -> 23 (real 51), warmth 5.9 -> 4.2 (real 2.1).
- The tool's road zone in the photographs also holds cars, kerbs, paint and hard shadows. The same 60 day sequences with only clean asphalt kept (own mask): patches 0.54, large wear 1.08. Ours, same mask: 0.63 and 0.58. So patches are right and large wear is about half; the rest of the tool's gap is an empty street.
- Two faults hid the surface: (1) decimals from JSON were lost when a material was saved, so every packed city showed the shader's default scans, not those in regions.json; (2) our pictures without a GPU had no anisotropic filter on the road.
- Not the surface: the tone curve (AgX) gives a sunlit road about half the contrast of a plain sRGB curve (0.51 at L 74, 0.61 at L 67), and phone photographs are sharpened (dark rims about 20 percent of the step beside white paint).
- Reads per pixel near the car, Miami: 17 before, 10 now, 4 more on a repair. Other places at most 17, as before. Street textures about 180 MB compressed.
- Night (`road_night_before.jpg`, `road_night_after.jpg`, 1920 x 1080, reduced light quality): not solved. Grain 0.22 -> 0.26 (real 2.06), patches 0.26 -> 0.28 (real 1.82), large wear 0.60 -> 0.58 (real 2.07). The road between the lamps is nearly black (L 2, real 20 to 33), so its surface cannot show; the darker lane makes it a little darker still. Needs light first.
- Still false: repairs are blobs with round corners (the wear map has half-metre pixels), no paver joints and no real lane direction in the shader, worn paint breaks in crosswise cuts, sandy strip at the kerb too even.

## What still looks like a game, worst first
1. The street is empty in these pictures. Parked cars: the director's `parked()` exists, but no script in the app calls it.
2. Pavements have dirt, gum and some leaves now, but no stains at doors, cellar plates or broken slabs.
3. 21 of 263 lane-count changes in Miami still move it, by at most 1.4 m, on a taper of up to 12 m (before: 121, up to 4.65 m). See `app_centre_line.jpg`.
4. Night needs rt/light's `travel()` in main and called by the app; tested in a private copy only. The red signal burnt out to white there; its night strength was then cut to 560 nits and not rendered again.
5. Pedestrian signals show no symbol.
6. Signs never vary in wear pattern, stickers or bent plates. Nine scanned objects are in (hydrants, bench, bicycle, cabinets, planter, cone, bag); lamps, signals, signs, bins, shelters and meters are modelled.
7. Nocturne and Elysium presets have never been rendered. Iceland, Norway and Amalfi were rendered but compared with no photograph.

## Widths against aerial photographs (`aerial_widths.jpg`: red = kerbs before the change; USGS NAIP, US public domain)
Two places looked at per street. Ocean Drive: carriageway 11.3 m, was 8.4; corrected. Collins Avenue: within about 1 m, left alone. Washington Avenue: one-lane map pieces have two lanes; corrected. Along the set path (`aerial_path.jpg`, 12 places): MacArthur Causeway 14 to 16 m per direction, ours 14 to 17.6: right, it only looks too wide because it is empty. Alton Road south has no parking lane: corrected, was about 2.4 m too wide. Ocean Drive south of 5th Street and the South Pointe crossings: within about 1.5 m. Rest of the path (`aerial_path_2.jpg`, 24 places): Julia Tuttle Causeway has three lanes with wide shoulders, 18 to 19 m, ours was 14.4: corrected. Seventh Street, NW 2nd Avenue, NW 1st Place, 36th Street, 41st Street, Indian Creek Drive and northern Collins: within about 1 to 3.5 m, left alone; most of the difference is on the parking side. SE 7th Street is the worst of these, about 3.5 m too wide. Not readable, hidden by towers, shade or trees: Biscayne Boulevard, Brickell Avenue, SW 2nd Avenue.

## Not done
- Parallax on paving, projected decals (overlays do that work on the road; walls and pavements have none), graffiti, leaves.
- Tokyo's red junction surfaces, vertical text on the road beyond one sign, Swiss yellow lines.
- Furniture in the tile scenes has no collision bodies yet (`StreetKit.furnish` does).
- `Runtime/ASSETS.csv` lists the 24 scans, the font and the own work.
