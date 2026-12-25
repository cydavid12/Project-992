# Streets, Miami route: handover (25 December 2026)
Branch `rt/streets`. Details and photographs used: `REPORT.md`, "Miami route, second round". Interfaces: `API.md`.

## Done
1. **Ocean Drive**, 4th to 14th Street: green two-way cycle track on the park side, white lines, yellow centre dashes, symbols, rubber humps (`hump_zebra`, 389 instances, no shadow), yellow kerbs at corners and before some hotels. Data `measured_miami.json`, paint `street_paint.py`. The driving lane's centre moved 0.65 m to the left (u 1.4 to 0.75, width 3.3 to 4.6 m); the divided southern end (`lw11128092`, `lw424828682`, `lw293376007`, `lw424828683`, `lw810267460`) lost the wrong 11.3 m profile, its lane moved from u 1.4 to 0.
2. **MacArthur Causeway**: lanes, kerbs, shoulder, wall and median on the real pavement, table below. Steel rails along the median.
3. **Night asphalt**: `night_grain`, `night_tint` in `regions.json` (road, miami), act only with `p992_night`.
4. **Downtown**: yellow and white edge lines, no kerb parking on Biscayne Boulevard and Brickell Avenue, survey marks, more repairs, darker driven width (`tone` in `tiles.json`), Brickell Avenue in concrete. Walk signal `signal_ped_post` and lamp `lamp_led` finished.
5. **Cost**: studs, humps, leaves, rails without shadow; near furniture throws the shadow of its second detail level.

## MacArthur lane moves
Offsets in metres right (+) of the map line, in the driving direction; positive move = to the right. Measured on USGS NAIP aerials straightened along each link: tyre bands, paint, pavement edges, windows of 55 m plus reading by eye. Second measure: the barrier in the aerial against the laser scan, within about 0.4 m. Expected error of a lane: about half a metre. The claim of 1.7 to 3.5 m is confirmed for the main carriageway. The director rebuilds graph and path from the new `network.json`. Biscayne and Brickell lanes did not move, only their kerbs.

| link (map way order) | driving | m along the link | lane centres before | lane centres now | move of the lanes that go on |
|---|---|---|---|---|---|
| `lw1001045752_1389_-486` | west | 0 to 64 | -7, -3.5, 0 | -3.3, 0.3, 3.9 | +3.80 |
| `lw1001646096_-248_96` | east | 61 to 270 | -3.5, 0, 3.5 | -4.1, -0.5, 3.1 | -0.50 |
| `lw1236164537_-4_-20` | east | 0 to 900 | -7, -3.5, 0 | -4.1, -0.5, 3.1 | +3.00 |
| `lw1236164537_-4_-20` | east | 900 to 997 | -7, -3.5, 0 | -4.1, -0.5, 3.1 | +3.00 |
| `lw1236164538_1003_-477` | west | 0 to 58 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164538_1003_-477` | west | 58 to 113 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw1236164538_1003_-477` | west | 113 to 202 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164538_1003_-477` | west | 202 to 1232 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164538_1003_-477` | west | 1232 to 1314 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw1236164539_1227_-538` | east | 0 to 27 | -5.25, -1.75, 1.75 | -3.7, -0.1, 3.5 | +1.65 |
| `lw1236164539_1227_-538` | east | 27 to 69 | -5.25, -1.75, 1.75, 5.25 | -3.7, -0.1, 3.5, 7.1 | +1.70 |
| `lw1236164539_1227_-538` | east | 69 to 77 | -5.25, -1.75, 1.75 | -3.5, 0, 3.5 | +1.75 |
| `lw1236164544_-184_87` | west | 0 to 54 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164544_-184_87` | west | 54 to 123 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw1236164544_-184_87` | west | 123 to 924 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw1236164544_-184_87` | west | 924 to 1092 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw1236164545_-1538_1104` | east | 0 to 132 | -7, -3.5, 0 | -3.5, 0, 3.5 | +3.50 |
| `lw1236164545_-1538_1104` | east | 132 to 196 | -7, -3.5, 0 | -3.6, 0, 3.6 | +3.50 |
| `lw1236164545_-1538_1104` | east | 196 to 238 | -7, -3.5, 0, 3.5 | -3.6, 0, 3.6, 7.2 | +3.55 |
| `lw1236164545_-1538_1104` | east | 238 to 294 | -7, -3.5, 0 | -3.6, 0, 3.6 | +3.50 |
| `lw1236164545_-1538_1104` | east | 294 to 314 | -7, -3.5, 0, 3.5 | -3.6, 0, 3.6, 7.2 | +3.55 |
| `lw159482662_-1232_659` | east | 130 to 1080 | -7, -3.5, 0 | -3.95, -0.35, 3.25 | +3.15 |
| `lw159482664_-1277_802` | west | 166 to 309 | -7, -3.5, 0 | -3.5, 0, 3.5 | +3.50 |
| `lw159482665_1140_-530` | east | 0 to 88 | -5.25, -1.75, 1.75, 5.25 | -4.2, -0.6, 3, 6.6 | +1.20 |
| `lw419667703_-1202_673` | west | 0 to 120 | -5.25, -1.75, 1.75, 5.25 | -3.35, 0.3, 3.95, 7.6 | +2.12 |
| `lw419667703_-1202_673` | west | 120 to 149 | -5.25, -1.75, 1.75 | -3.35, 0.3, 3.95 | +2.05 |
| `lw808620187_1162_-517` | west | 0 to 37 | -5.25, -1.75, 1.75, 5.25 | -7.1, -3.5, 0.1, 3.7 | -1.70 |
| `lw808620187_1162_-517` | west | 37 to 85 | -5.25, -1.75, 1.75 | -3.5, 0.1, 3.7 | +1.85 |
| `lw808620187_1162_-517` | west | 85 to 164 | -5.25, -1.75, 1.75, 5.25 | -3.5, 0.1, 3.7, 7.3 | +1.90 |

Links of the causeway that are not in the table did not move. Where the table says -1.70 (`lw808620187`, 0 to 37 m) the extra lane is on the left, merging right; before it was drawn on the right. The two eastbound links joined by way `w47657426` share one value, so each may be up to 0.4 m off.

## Left to do
- Pictures: see "Pictures" below; the pairs are maker's views without car, plants, people.
- High I-395 bridge (`lw11137691`): real lanes drift right of the map line, 0 to about 2.6 m at the west end. One offset per way cannot follow; needs offsets along s. Three unmeasured joints jump 1.75 to 1.8 m (`check_measured.py` names them).
- Ocean Drive south of 4th Street: the aerials show narrow green lanes on both sides; not built. No green bars across the side streets.
- White park kerb seen in January 2026 night photographs: not built. No slab joints on concrete streets.
- Hedge and palms on the causeway median, bare grass now: rt/nature. Its placement must be run again, kerbs and medians moved.

## Commands (repo root)
```
python3 Runtime/streets/check_measured.py miami
(cd Runtime/streets && python3 test_streets.py && gdr --path godot -s test_shaders.gd)
python3 Runtime/streets/furniture.py                       # after a change of an asset; then copy furniture.json and cache/streets/furniture/*.glb to godot/streets/gen/ (and gen/furniture/)
bash Runtime/app/tools/plug_in.sh                          # copies streets into the app; needs rsync
python3 Runtime/worldgen/wg_tiles.py miami --only=10,-5,13,1        # Ocean Drive; -5,-3,-1,0 causeway; -13,-2,-9,3 downtown; -13,4,-10,8 Brickell
gdr --path Runtime/app --script $PWD/Runtime/worldgen/godot/pack.gd -- miami $PWD/cache/worldgen user://worlds 10,-5,13,1 --mats      # --mats once after a change of regions.json or materials, then without
python3 Runtime/worldgen/wg_check.py miami --only=10,-5,13,1
P992_LIGHT=test gdr --path Runtime/app --resolution 1280x720 --script $PWD/Runtime/streets/godot/route_shot.gd -- user://worlds/miami /abs/prefix_ shots.json      # format of shots.json: head of the script
```
Whole city: `Runtime/worldgen/build.sh miami all`.

## Rebuild
Roads changed in these 92 tiles (x_y): -17_10 -17_11 -16_10 -16_11 -15_9 -15_10 -14_8 -14_9 -13_-5 -13_1 -13_6 -13_7 -13_8 -12_-5 -12_0 -12_1 -12_2 -12_3 -12_4 -12_5 -12_6 -12_7 -11_-19 -11_-18 -11_-17 -11_-16 -11_-15 -11_-14 -11_-13 -11_-12 -11_-11 -11_-10 -11_-9 -11_-8 -11_-7 -11_-6 -11_-5 -11_-4 -11_-3 -11_-2 -11_-1 -11_0 -11_1 -11_2 -11_3 -10_-5 -10_0 -10_1 -10_2 -9_-5 -8_-5 -7_-5 -6_-5 -6_-4 -6_-3 -5_-4 -5_-3 -5_-2 -4_-3 -4_-2 -3_-2 -3_-1 -2_-2 -2_-1 -1_-1 -1_0 0_-1 0_0 1_0 1_1 2_0 2_1 3_1 3_2 4_1 4_2 5_1 5_2 6_1 7_0 7_1 11_-1 11_0 11_1 11_2 11_3 11_4 12_-5 12_-4 12_-3 12_-2 12_-1. **Pack every tile again with `--mats`**: shadow rule, signal posts, lamps and road material are in all of them. Then the director's graph and path, then plants.

## Traps
- Never pack or bake with `--headless`: texture arrays and MultiMeshes are saved empty without an error.
- `cache/geo/wg-miami` older than commit 2d59ec0 has a surface model under Brickell (ground 11 m high instead of 1.3): run `python3 Runtime/worldgen/wg_import.py miami`.
- Material values sit in the packed tiles: a change of `regions.json` shows only after packing with `--mats`; a change of shader code after plug_in alone.
- `route_shot.gd`: take a night picture alone, as the first shot; after a day shot the sky light is stale and blue. With 60 warm-up frames a black band crosses the road 30 to 60 m ahead, with 3 frames not; cause unknown, looks like the second reflection probe of rt/light. Not checked whether the app has it.
- 2560 x 1440 takes 4 to 12 minutes per picture here. Clouds are blocky in these pictures: not a street matter.
- `Tools/checkpoint.sh` writes a default co-author; set `P992_COAUTHOR`. Commit 0c5958d carries the wrong model name because of that and is already pushed.

## Unverified
Nothing ran on a Mac, no frame time is known. Only the four regions above were built and packed, not the whole city. Not run: the app itself, traffic, rain. Survey marks, wear of the green paint, night values and concrete colour were chosen by eye. No-parking north of NE 8th Street rests on one photograph.

## Pictures and numbers
`Handoff/renders/calibration/streets_{ocean,macarthur,night,downtown}_{before,after}.jpg`, reports in `Runtime/reference/reports/20261225_streets_*.json`.
Mean gap to the real pictures (`calibrate.py`, 0 = middle of the real range; without car; number of values outside in brackets), before and after against the same file, `real.json` of `origin/main` ef5759d, md5 2aaa14fa, not the older one of this branch:

| pair | mean gap | road values worth naming |
|---|---|---|
| Ocean Drive, 10:00 | 1.00 (3) -> 0.79 (2) | grain 0.94 -> 1.14 (real 0.88), patches 0.92 -> 1.29 (1.75), large wear 1.06 -> 1.45 (2.57) |
| MacArthur, 10:30 | 1.21 (5) -> 1.31 (6), worse | road greener-to-red 1.37 -> 2.33 (-0.55), warmth 8.7 -> 9.5 (2.1): the concrete is too warm |
| Downtown, 10:30 | 1.05 (5) -> 0.75 (1) | large wear 1.97 -> 3.09 (2.57), patches 1.46 -> 1.93 (1.75), grain 1.27 -> 1.45 (0.88, now too strong) |
| Night, 21:30 | 1.90 (12) -> 1.62 (11) | grain 0.45 -> 0.78 (2.06), warmth 11.0 -> 9.3 (2.0), red 2.2 -> 0.7 (0.0) |

The tool still says the night road is too dark beside the rest of the picture (-0.78 -> -0.55, real +0.58), against the order to make it darker; the eye and the order were followed.
State of the pictures: MacArthur and night show the final code. Ocean Drive and downtown were taken one step earlier: downtown then had about a fifth more survey marks and some benches and news boxes on the median that are now left out. The MacArthur before picture was made at 2560 x 1440 and reduced to 1920 x 1080, the size of its after picture.

| view | picture draws | picture triangles | shadow draws | shadow triangles |
|---|---|---|---|---|
| Ocean Drive day | 315 -> 321 | 244,304 -> 261,230 | 91 -> 82 | 169,259 -> 146,911 |
| Ocean Drive night (2560 x 1440 both) | 344 -> 350 | 245,074 -> 261,998 | 210 -> 193 | 322,888 -> 287,684 |
| Downtown (after: before the last cut of furniture and marks) | 536 -> 565 | 664,555 -> 776,314 | 109 -> 107 | 355,250 -> 402,001 |
| MacArthur (before at 17:00, after at 10:30, so shadows do not compare) | 60 -> 67 | 50,671 -> 75,854 | 29 / 21 | 49,030 / 36,332 |

Without a table row: the last cut downtown was not measured. Texture memory: no new textures; the road reads as many texels per pixel as before; the green track lies as paint over the road and costs 6 more reads on the pixels it covers. Asset triangles, nearest level: `signal_ped_post` 570 -> 1050, `lamp_led` 662 -> 978, `signal_mast` 1938 -> 1994, `wbeam` 460 -> 204, `hump_zebra` 208 (then 104, 44).

## Check results at hand-over
`test_streets.py` 6 ok; `test_shaders.gd` 7 ok; `check_measured.py miami` 11 ok, 0 fail, 1 note (three old joints). `wg_check.py`: Ocean Drive region 0 faults; causeway 2 roads that stop (tunnel links); downtown and Brickell 2 roads that stop, 2 house slivers under 1.2 m2, 3 places with 4.82 to 4.90 m under South Miami Avenue. None of these lie on roads changed here; whether they existed before was not checked. The check now allows humps on the road, but only outside the driving lanes.
