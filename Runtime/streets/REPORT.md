# Streets: state on 25 December 2026
All pictures come from a software rasteriser (lavapipe). Nothing here has run on a Mac; no frame time is known. A maker's view, not a score: the lab must judge.

## Works
- One road shader (lines, wear, cracks, tar, weather in one opaque pass) with presets for all ten places; overlays for crossings, arrows, patches, covers, skids; kerbs, pavements, ramps, watertight junctions.
- 103 original furniture assets, 34 to about 2,400 triangles, three detail levels, collision shapes; 61 sign faces with invented names.
- On the real Miami network (rt/worldgen tiles): about 8,000 items, signals from the real junction data. Furniture adds about 160,000 triangles and 250 draw calls to the Collins Avenue view.
- The combined setup (city factory at c29ab85 plus `worldgen.patch`) was built for tiles 11,-2 to 12,-1 only, not for the whole district.
- Checked by `test_streets.py` on the bench junction: no pinholes, nothing floating, overlapping or on the carriageway. `test_shaders.gd`: all shaders compile.
- Texture memory, compressed: about 170 MB for everything, shared by all tiles.

## Sheets (Handoff/renders/streets/)
`miami.jpg`, `regions.jpg` photograph beside capture; `app_before_after.jpg` the same three app views before and after; `app_noon_night.jpg` Collins Avenue in the app's light, lamps lit by rt/light's rig; `miami_wet_night.jpg`, `furniture.jpg`.
Photographs: KartaView contributors, CC BY-SA 4.0. The sheets that contain them are therefore CC BY-SA 4.0 too.

## What still looks like a game, worst first
1. The street is empty: no parked cars, people, trees or litter on it. Other tracks own these, but nothing reads as real until they are in.
2. Pavements are too clean and too evenly red and pink; no leaves, stains at doors, cellar plates or worn edges.
3. In the city tiles the centre line swings where the map changes the lane count (up to 1.6 m within 20 m). Real tapers are longer.
4. Glue scars of lost lane studs, a strong Miami feature, show on the bench only, not in the city tiles.
5. Kerbs in the city tiles have square edges and no rounded nose; the bench kerbs do.
6. Night needs three things that are not in main yet: `worldgen.patch`, rt/light's `travel()`, and a call to it. Tested together in a private copy only. In that picture the red signal burnt out to white; its night strength was then cut to 560 nits and not rendered again.
7. Pedestrian signals show no symbol.
8. Signs never vary in wear pattern, stickers or bent plates; the furniture is modelled, not scanned.
9. Nocturne and Elysium presets have never been rendered. Iceland, Norway and Amalfi were rendered but compared with no photograph.

## Not done
- Parallax on paving, projected decals (overlays do that work on the road; walls and pavements have none), graffiti, leaves.
- Scans from rt/scans are not used yet; hydrants, bins, benches and cabinets should be swapped when its models are built.
- Tokyo's red junction surfaces, vertical text on the road beyond one sign, Swiss yellow lines.
- Furniture in the tile scenes has no collision bodies yet (`StreetKit.furnish` does).
- `Runtime/ASSETS.csv` lists the 24 scans, the font and the own work.
