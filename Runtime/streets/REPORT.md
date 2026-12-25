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

## Miami route, second round (25 December 2026, evening)
Everything beside photographs of the same spot; pictures by the software rasteriser, no car, plants or people in them (`streets_<spot>_before.jpg` / `_after.jpg` in `Handoff/renders/calibration/`). Seen by eye by the maker only.
**Ocean Drive.** The photographs decide: in February 2015 (Mapillary) two-way traffic with parking on both sides and no cycle track; in November 2022 (Elbert Hampton, CC0), December 2023 (P. Hughes, CC BY 4.0) and on 28 January 2026 (Dough4872, CC BY-SA 4.0; all Wikimedia Commons) a green two-way cycle track on the park side: concrete gutter, white line, green 2.3 m with yellow centre dashes 2.7 m on and 1 m off, white line, rubber humps with white bands every 2.6 m, white line, one lane, parking on the hotel side. The aerials show the same from 4th to 14th Street. In January 2026 the green is nearly gone at 5th to 7th Street, thin at 11th and whole at 14th: ours fades the same way. Yellow kerbs: at the corners on both sides and before some hotels (2022, 2023), not along the park. In the 2026 night pictures the park kerb looks white between the corners; not built, one light source is too little evidence. At 5th and 7th Street orange cones stood in place of the humps in January 2026: taken as temporary. The divided southern end has another layout (narrow green lanes on both sides) and got its plain lanes back.
**MacArthur Causeway.** Claim checked and confirmed for the main carriageway with aerials straightened along each lane every 55 m, both directions, and with the barrier of the laser scan as a second measure (the two agree within 0.4 m). Cause: where a turn lane is added, `hold()` kept the wrong edge and pushed the whole street left. The table lists every link that moved; everything else on the causeway was right within 0.5 m. Kerbs, shoulder and wall follow, the wall now also bends out beside turn lanes. The planted median has its real width again (4.1 to 6.2 m at six places, about 5 m in the aerials; before: -0.6 to 1.6 m, so the two carriageways touched) and a steel rail on both sides, as in the photographs of km 4.6 and 6.5. Not solved: on the high bridge (I-395, `lw11137691`) the real lanes drift to the right of the map line, from 0 m at its east end to about 2.6 m at its west end; one constant offset per map way cannot follow that.
| link | from m to m | lanes before (u, + = right) | lanes now | move |
|---|---|---|---|---|
| `lw1001045752_1389_-486` | 0 to 64 | -7, -3.5, 0 | -3.3, 0.3, 3.9 | +3.80 |
| `lw1001646096_-248_96` | 61 to 270 | -3.5, 0, 3.5 | -4.1, -0.5, 3.1 | -0.50 |
| `lw1236164537_-4_-20` | 0 to 900 | -7, -3.5, 0 | -4.1, -0.5, 3.1 | +3.00 |
| `lw1236164537_-4_-20` | 900 to 997 | -7, -3.5, 0 | -4.1, -0.5, 3.1 | +3.00 |
| `lw1236164538_1003_-477` | 0 to 58 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164538_1003_-477` | 58 to 113 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw1236164538_1003_-477` | 113 to 202 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164538_1003_-477` | 202 to 1232 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164538_1003_-477` | 1232 to 1314 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw1236164539_1227_-538` | 0 to 27 | -5.25, -1.75, 1.75 | -3.7, -0.1, 3.5 | +1.65 |
| `lw1236164539_1227_-538` | 27 to 69 | -5.25, -1.75, 1.75, 5.25 | -3.7, -0.1, 3.5, 7.1 | +1.70 |
| `lw1236164539_1227_-538` | 69 to 77 | -5.25, -1.75, 1.75 | -3.5, 0, 3.5 | +1.75 |
| `lw1236164544_-184_87` | 0 to 54 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164544_-184_87` | 54 to 123 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw1236164544_-184_87` | 123 to 924 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164544_-184_87` | 924 to 1092 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw1236164545_-1538_1104` | 0 to 132 | -7, -3.5, 0 | -3.5, 0, 3.5 | +3.50 |
| `lw1236164545_-1538_1104` | 132 to 196 | -7, -3.5, 0 | -3.6, 0, 3.6 | +3.50 |
| `lw1236164545_-1538_1104` | 196 to 238 | -7, -3.5, 0, 3.5 | -3.6, 0, 3.6, 7.2 | +3.55 |
| `lw1236164545_-1538_1104` | 238 to 294 | -7, -3.5, 0 | -3.6, 0, 3.6 | +3.50 |
| `lw1236164545_-1538_1104` | 294 to 314 | -7, -3.5, 0, 3.5 | -3.6, 0, 3.6, 7.2 | +3.55 |
| `lw159482662_-1232_659` | 130 to 1080 | -7, -3.5, 0 | -3.95, -0.35, 3.25 | +3.15 |
| `lw159482664_-1277_802` | 166 to 309 | -7, -3.5, 0 | -3.5, 0, 3.5 | +3.50 |
| `lw159482665_1140_-530` | 0 to 88 | -5.25, -1.75, 1.75, 5.25 | -4.2, -0.6, 3, 6.6 | +1.20 |
| `lw419667703_-1202_673` | 0 to 120 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw419667703_-1202_673` | 120 to 149 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw808620187_1162_-517` | 0 to 37 | -5.25, -1.75, 1.75, 5.25 | -7.1, -3.5, 0.1, 3.7 | -1.70 |
| `lw808620187_1162_-517` | 37 to 85 | -5.25, -1.75, 1.75 | -3.5, 0.1, 3.7 | +1.85 |
| `lw808620187_1162_-517` | 85 to 164 | -5.25, -1.75, 1.75, 5.25 | -3.5, 0.1, 3.7, 7.3 | +1.90 |

**Night asphalt.** Under lamps the stones get more contrast and relief and the colour loses red and a little light (`night_grain`, `night_tint`): material only, nothing changes by day.
**Downtown.** Biscayne Boulevard and Brickell Avenue have no kerb parking in any photograph (2015, 2019, 2026), but a yellow line along the median and a white one on the right: built so. Darker driven width, twice as many repairs, survey marks in red, orange, blue and white; Brickell Avenue is pale concrete with yellow median ends. North of NE 8th Street only one photograph was seen. The black block at km 11.8 was the back of the walk signal (`signal_ped_post`), the bare pole the avenue lamp (`lamp_led`): both finished (cast base with door, clamps, ribbed housing, lit hand and walking man, sign and button, number plate).
**Cost.** Shadows of studs, humps, leaves and rails are gone, near furniture throws the shadow of its second detail level.

| view | picture draws | picture triangles | shadow draws | shadow triangles |
|---|---|---|---|---|
| Ocean Drive day | 315 -> 321 | 244,304 -> 261,230 | 91 -> 82 | 169,259 -> 146,911 |
| Ocean Drive night (2560 x 1440 both) | 344 -> 350 | 245,074 -> 261,998 | 210 -> 193 | 322,888 -> 287,684 |
| Downtown (after: before the last cut of furniture and marks) | 536 -> 565 | 664,555 -> 776,314 | 109 -> 107 | 355,250 -> 402,001 |
| MacArthur (before at 17:00, after at 10:30, so shadows do not compare) | 60 -> 67 | 50,671 -> 75,854 | 29 / 21 | 49,030 / 36,332 |

Without a table row: the last cut downtown was not measured. Texture memory: no new textures; the road reads as many texels per pixel as before; the green track lies as paint over the road and costs 6 more reads on the pixels it covers. Asset triangles, nearest level: `signal_ped_post` 570 -> 1050, `lamp_led` 662 -> 978, `signal_mast` 1938 -> 1994, `wbeam` 460 -> 204, `hump_zebra` 208 (then 104, 44).

Mean gap to the real pictures (`calibrate.py`, 0 = middle of the real range; without car; number of values outside in brackets), before and after against the same file, `real.json` of `origin/main` ef5759d, md5 2aaa14fa, not the older one of this branch:

| pair | mean gap | road values worth naming |
|---|---|---|
| Ocean Drive, 10:00 | 1.00 (3) -> 0.79 (2) | grain 0.94 -> 1.14 (real 0.88), patches 0.92 -> 1.29 (1.75), large wear 1.06 -> 1.45 (2.57) |
| MacArthur, 10:30 | 1.21 (5) -> 1.31 (6), worse | road greener-to-red 1.37 -> 2.33 (-0.55), warmth 8.7 -> 9.5 (2.1): the concrete is too warm |
| Downtown, 10:30 | 1.05 (5) -> 0.75 (1) | large wear 1.97 -> 3.09 (2.57), patches 1.46 -> 1.93 (1.75), grain 1.27 -> 1.45 (0.88, now too strong) |
| Night, 21:30 | 1.90 (12) -> 1.62 (11) | grain 0.45 -> 0.78 (2.06), warmth 11.0 -> 9.3 (2.0), red 2.2 -> 0.7 (0.0) |

The tool still says the night road is too dark beside the rest of the picture (-0.78 -> -0.55, real +0.58), against the order to make it darker; the eye and the order were followed.
State of the pictures: MacArthur and night show the final code. Ocean Drive and downtown were taken one step earlier: downtown then had about a fifth more survey marks and some benches and news boxes on the median that are now left out. The MacArthur before picture was made at 2560 x 1440 and reduced to 1920 x 1080, the size of its after picture.


## What still looks like a game, worst first
1. The street is empty in these pictures. Parked cars: the director's `parked()` exists, but no script in the app calls it.
2. Pavements have dirt, gum and some leaves now, but no stains at doors, cellar plates or broken slabs.
3. 21 of 263 lane-count changes in Miami still move it, by at most 1.4 m, on a taper of up to 12 m (before: 121, up to 4.65 m). See `app_centre_line.jpg`.
4. Night needs rt/light's `travel()` in main and called by the app; tested in a private copy only. The red signal burnt out to white there; its night strength was then cut to 560 nits and not rendered again.
5. Concrete streets have no slab joints: the city meshes carry no length along the lane.
6. Signs never vary in wear pattern, stickers or bent plates. Nine scanned objects are in (hydrants, bench, bicycle, cabinets, planter, cone, bag); lamps, signals, signs, bins, shelters and meters are modelled.
7. Nocturne and Elysium presets have never been rendered. Iceland, Norway and Amalfi were rendered but compared with no photograph.

## Widths against aerial photographs (`aerial_widths.jpg`: red = kerbs before the change; USGS NAIP, US public domain)
Two places looked at per street. Ocean Drive: carriageway 11.3 m, was 8.4; corrected. Collins Avenue: within about 1 m, left alone. Washington Avenue: one-lane map pieces have two lanes; corrected. Along the set path (`aerial_path.jpg`, 12 places): MacArthur Causeway 14 to 16 m per direction, ours 14 to 17.6: right, it only looks too wide because it is empty. Alton Road south has no parking lane: corrected, was about 2.4 m too wide. Ocean Drive south of 5th Street and the South Pointe crossings: within about 1.5 m. Rest of the path (`aerial_path_2.jpg`, 24 places): Julia Tuttle Causeway has three lanes with wide shoulders, 18 to 19 m, ours was 14.4: corrected. Seventh Street, NW 2nd Avenue, NW 1st Place, 36th Street, 41st Street, Indian Creek Drive and northern Collins: within about 1 to 3.5 m, left alone; most of the difference is on the parking side. SE 7th Street is the worst of these, about 3.5 m too wide. Not readable, hidden by towers, shade or trees: Biscayne Boulevard, Brickell Avenue, SW 2nd Avenue.

## Not done
- Parallax on paving, projected decals (overlays do that work on the road; walls and pavements have none), graffiti, leaves.
- Tokyo's red junction surfaces, vertical text on the road beyond one sign, Swiss yellow lines.
- Furniture in the tile scenes has no collision bodies yet (`StreetKit.furnish` does).
- `Runtime/ASSETS.csv` lists the 24 scans, the font and the own work.
