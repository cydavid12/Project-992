# What is still wrong
43 kinds of fault, 108 places, from 1 runs. Rendered by: llvmpipe (LLVM 20.1.2, 256 bits). **This is a software rasteriser: the picture is what the engine draws, but frame times mean nothing.**
Reproduce: the command in the row. Coordinates: x east, y up, z = -north, metres. How the checks work and what they cannot see: `API.md`.

Limits of these captures: 12 older captures are private working pictures and are neither scored nor shown (only 1280x720; quality not recorded).

| # | Track | Sev. | Fault (worst example) | Places | Where | Picture | Reproduce |
|---|---|---|---|---|---|---|---|
| 1 | **worldgen** | 9 | building 6261: 60 % of the wall foot hangs above the ground, by about 1.0 m | 21 | [3040.25, 1.49, -1039.92] |  | `lab.py run --only judge_1000 --shots drive` |
| 2 | **light** | 10 | Walls, lamp posts, palms, people and wing ends are see-through and smeared into shifted copies. Proven cause: light shaders/aerial.glsl, last line, writes alpha 1.0; the engine keeps its skin-scattering strength there and blurs the whole street as if it were skin. Proven fix: write imageLoad(img, px).a instead | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_02_by_eye.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 3 | **streets** | 9.8 | This is not Ocean Drive's road: the green two-way cycle lane, its black-and-white rubber humps and the yellow kerbs are missing. The road is one clean pale sheet (#a9a49e in sun; photographs: #85837c, criss-crossed by patches, seams and removed paint) | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_03_by_eye.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 4 | **nature** | 9.6 | The park side is a flat green sheet and a bare sand plain up to the horizon with a few thin palms. In the photographs a dense dark wall of palms and trees closes that side of the street | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_04_by_eye.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 5 | **runtime** | 9.0 | railings shimmer: edges jump for single frames by 4.6 % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), 48 levels at the worst place, over 60 frames of slow travel (2560x1440) | 2 | [3151.33, 13.72, -601.27] | [edge shimmer](../../Handoff/renders/lab/d_05_edge_shimmer.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 6 | **runtime** | 9.0 | buildings shimmer: edges jump for single frames by 3.2 % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), 104 levels at the worst place, over 60 frames of slow travel (2560x1440) | 2 | [3148.89, 3.88, -527.41] | [edge shimmer](../../Handoff/renders/lab/d_06_edge_shimmer.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 7 | **facades** | 9.4 | Hotel windows are pale, flat panes without reflection or depth; in the photographs they are the darkest thing on a white wall. The ground floor behind the terrace is a row of flat dark rectangles; nobody sits there | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_07_by_eye.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 8 | **vehicle** | 9.2 | The car looks like polished chrome, not paint: hard white and blue bands, no paint colour of its own, a flat grey patch across the tail. The roof weave breaks into a moire pattern | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_08_by_eye.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 9 | **nature** | 9.0 | Loose white and grey squares hang in the air in front of the hotel and the hedge; farther off a whole palm is drawn as dots. Most likely plants half way between two levels of detail (not proven) | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_09_by_eye.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 10 | **vehicle** | 8.8 | Both mirrors are hollow outlines and the road shows through them. The lab finds faces turned away from the camera there; look again once the smearing is repaired | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_10_by_eye.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 11 | **runtime** | 8.6 | wing shimmer: edges jump for single frames by 2.8 % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), 79 levels at the worst place, over 60 frames of slow travel (2560x1440) | 1 | [3232.29, 3.17, -1078.52] | [edge shimmer](../../Handoff/renders/lab/d_11_edge_shimmer.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 12 | **vehicle** | 8.6 | The light bar and its frame end in broken, dotted stair steps, the closest object in the whole picture | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_12_by_eye.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 13 | **runtime** | 8.0 | signs shimmer: edges jump for single frames by 2.6 % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), 44 levels at the worst place, over 60 frames of slow travel (2560x1440) | 2 | [3233.6, 4.37, -1056.34] | [edge shimmer](../../Handoff/renders/lab/d_13_edge_shimmer.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 14 | **worldgen** | 8 | building 6621: 23.8 m high, 6.0 m in reality | 2 | [3101.27, 25.79, -426.43] |  | `lab.py run --only judge_1000 --shots north_night` |
| 15 | **light** | 8.4 | Clouds are smooth grey lumps with cut-out edges, like cotton wool; real ones over Miami have bright, finely broken tops | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_15_by_eye.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 16 | **runtime** | 7.8 | palms and leaves shimmer: edges jump for single frames by 2.5 % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), 66 levels at the worst place, over 60 frames of slow travel (2560x1440) | 2 | [3219.34, 7.42, -1006.99] | [edge shimmer](../../Handoff/renders/lab/d_16_edge_shimmer.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 17 | **cast** | 8.2 | Empty street at 10:00: not one car parked or driving within sight in this view; the photographs show a row of parked cars and people on the terraces. A grey, blurred rectangle lies on the road without anything that casts it | 1 | whole picture | [by eye](../../Handoff/renders/lab/d_17_by_eye.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 18 | **runtime** | 7.6 | car shimmer: edges jump for single frames by 2.4 % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), 197 levels at the worst place, over 60 frames of slow travel (2560x1440) | 1 | [3232.5, 2.95, -1078.19] | [edge shimmer](../../Handoff/renders/lab/d_18_edge_shimmer.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 19 | **runtime** | 7.1 | street lamps shimmer: edges jump for single frames by 2.2 % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), 39 levels at the worst place, over 60 frames of slow travel (2560x1440) | 2 | [3212.85, 5.72, -1008.15] | [edge shimmer](../../Handoff/renders/lab/d_19_edge_shimmer.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 20 | **worldgen** | 6 | building Villa Paradiso Apartment Hotel: window rows are 2.0 m apart (real storeys: 2.5 to 5 m) | 8 | [3146.66, 5.13, -1015.94] |  | `lab.py run --only judge_1000 --shots drive` |
| 21 | **nature** | 6.4 | NatureField/palm_sabal_1_0: 62 % of its surface is inside Main/Node/tile_12_-2_lod0/fx_c4b6ba71/b (and 45 more pieces of the same object) | 3 | [3109.35, 11.53, -420.84] |  | `lab.py run --only judge_1000 --shots north_night` |
| 22 | **worldgen** | 6.5 | Main/Node/tile_12_-5_lod0/houses: 75 % of its surface is inside Main/Node/tile_12_-5_lod0/fx_cc050d55/b (and 2 more pieces of the same object) | 2 | [3213.47, 16.15, -1131.23] |  | `lab.py run --only judge_1000 --shots drive` |
| 23 | **worldgen** | 5 | building Crowne Plaza South Beach - Z Ocean Hotel: windows are cut by the corner of the building | 15 | [3145.16, 13.41, -1146.34] |  | `lab.py run --only judge_1000 --shots drive` |
| 24 | **runtime** | 5.9 | lane paint shimmer: edges jump for single frames by 1.8 % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), 118 levels at the worst place, over 60 frames of slow travel (2560x1440) | 2 | [3143.35, 1.9, -500.58] | [edge shimmer](../../Handoff/renders/lab/d_24_edge_shimmer.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 25 | **nature** | 5.8 | NatureField/palm_sabal_1_s: 27 % of its surface is inside Main/Node/tile_12_-2_lod0/fx_c4b6ba71/b (and 41 more pieces of the same object) | 2 | [3109.43, 10.87, -420.35] |  | `lab.py run --only judge_1000 --shots north_night` |
| 26 | **nature** | 5.6 | NatureField/palm_sabal_1_t: 50 % of its surface is inside Main/Node/tile_12_-2_lod0/fx_8748b3b0/b (and 44 more pieces of the same object) | 2 | [3079.93, 8.19, -394.63] |  | `lab.py run --only judge_1000 --shots north_night` |
| 27 | **vehicle** | 4.4 | seen from behind: 10144 px of Main/Porsche/car_L0/Car/P992_Body/P992_Body_Mesh_L1 are back faces and are not drawn | 10 | [3233.04, 3.15, -1078.26] | [hole](../../Handoff/renders/lab/d_27_hole.jpg) | `lab.py run --only judge_1000 --shots drive` |
| 28 | **facades** | 5.8 | something at Main/Node/tile_12_-2_lod0/fx_a71c2812/b flickers by 54 levels in 4 of 12 steps while only the camera moves | 1 | [3121.78, 24.28, -465.28] | [flicker](../../Handoff/renders/lab/d_28_flicker.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 29 | **streets** | 5.7 | Main/Node/tile_12_-2_lod0/f_signal_ped_post_0_1_0: 19 % of its surface is inside Main/Node/tile_12_-2_lod0/f_signal_ped_post_0_1_0 | 1 | [3132.05, 3.79, -417.25] |  | `lab.py run --only judge_1000 --shots north_night` |
| 30 | **nature** | 5.6 | something at NatureField/liveoak_0_2 flickers by 47 levels in 4 of 12 steps while only the camera moves | 1 | [3149.79, 4.03, -526.33] | [flicker](../../Handoff/renders/lab/d_30_flicker.jpg) | `lab.py run --only judge_1000 --shots north_night` |
| 31 | **cast** | 5.5 | Main/Cast/Node/Node/MultiMeshInstance: 25 % of its surface is inside Main/Node/tile_11_-2_lod0/houses (and 30 more pieces of the same object) | 1 | [3043.02, 2.16, -416.53] |  | `lab.py run --only judge_1000 --shots north_night` |
| 32 | **worldgen** | 5.0 | building Dream South Beach: 2 buildings have exactly the same facade and colour: Dream South Beach, 6342 | 1 | [3083.34, 9.6, -598.29] |  | `lab.py run --only judge_1000 --shots north_night` |
| 33 | **streets** | 4.8 | Main/Node/tile_12_-2_lod0/f_bin_slat_0_0_1: 33 % of its surface is inside Main/Node/tile_12_-2_lod0/f_bin_slat_0_0_1 | 1 | [3131.24, 2.46, -479.32] |  | `lab.py run --only judge_1000 --shots north_night` |
| 34 | **nature** | 3.7 | NatureField/palm_coconut_2_1: one flat colour without any texture on 2.8 % of the picture | 4 | [3235.38, 5.55, -1056.0] |  | `lab.py run --only judge_1000 --shots drive` |
| 35 | **vehicle** | 4.6 | seen from behind: 14480 px of Main/Porsche/car_L0/Car/P992_Body/P992_WingHinge/P992_WingHinge_Mesh are back faces and are not drawn | 1 | [3231.9, 3.18, -1078.82] |  | `lab.py run --only judge_1000 --shots drive` |
| 36 | **cast** | 4.0 | seen from behind: 688 px of Main/Cast/Node/compact/compact/MeshInstance are back faces and are not drawn | 1 | [3227.95, 2.41, -1071.21] |  | `lab.py run --only judge_1000 --shots drive` |
| 37 | **vehicle** | 4.0 | Main/Porsche/car_L0/Car/P992_Body/P992_Body_Mesh_L1: one flat colour without any texture on 3.9 % of the picture | 1 | [3232.52, 2.96, -1078.06] |  | `lab.py run --only judge_1000 --shots drive` |
| 38 | **nature** | 3.9 | NatureField/seagrape_1_2: 25 % of its surface is inside Main/Node/tile_12_-2_lod0/fx_c4b6ba71/b | 1 | [3106.53, 3.63, -450.79] |  | `lab.py run --only judge_1000 --shots north_night` |
| 39 | **streets** | 3.3 | Main/Node/tile_12_-2_lod0/f_signal_mast_short_0_1_0: 80 % of its surface is inside Main/Node/tile_12_-2_lod0/f_signal_mast_short_0_1_0 | 1 | [3120.8, 8.35, -400.47] |  | `lab.py run --only judge_1000 --shots north_night` |
| 40 | **nature** | 3.2 | NatureField/palm_coconut_2_t: one flat colour without any texture on 1.0 % of the picture | 1 | [3235.05, 5.44, -1055.79] |  | `lab.py run --only judge_1000 --shots drive` |
| 41 | **nature** | 3.2 | NatureField/palm_sabal_0_1: one flat colour without any texture on 0.9 % of the picture | 1 | [3124.54, 9.45, -444.86] |  | `lab.py run --only judge_1000 --shots north_night` |
| 42 | **nature** | 3.2 | NatureField/palm_sabal_0_t: one flat colour without any texture on 0.9 % of the picture | 1 | [3124.76, 9.59, -444.68] |  | `lab.py run --only judge_1000 --shots north_night` |
| 43 | **nature** | 3.1 | NatureField/palm_royal_2_1: one flat colour without any texture on 0.5 % of the picture | 1 | [3222.94, 7.82, -1057.83] |  | `lab.py run --only judge_1000 --shots drive` |

## Scores and comparison with real photographs

### judge_1000: South Beach 1000, seed 992.0, hour 10.0, commit b165963, 3D scale 1.00 (the shipped balanced preset draws at less and looks softer)
**21 / 100** (architecture 0/20, lighting 6/20, materials 4/15, geography 6/15, vehicle 4/10, movement 0/10, detail 1/5, stability 0/5), goal 95. Reviewer: lab session, by eye at 100 % and beside two photographs; a human has not reviewed it

- **architecture**: Hotels have ledges, awnings and a believable rhythm, the best part of the picture. Windows are flat and pale, the side walls of 21 inspected houses start 0.1 to 1.6 m above the ground (measured, mostly out of sight here), one house is 23.8 m high instead of 6.0 m.
- **materials**: Road, lawn, sand and pavement are single clean colours. Car paint reads as chrome. Walls carry the same vertical streaks everywhere.
- **light**: Sun direction, sky colour and shadow colour are right for the hour. All of it is ruined by the smearing over the whole street.
- **glass**: Hotel windows do not reflect the sky and have no depth. Parked cars' glass is better.
- **geography**: Buildings on one side, park on the other, promenade lamps: the place can be recognised. The cycle lane, its humps, the yellow kerbs and the wall of palms, which make it Ocean Drive, are missing.
- **car**: Correct car and good engine lid. Chrome paint, hollow mirrors, broken light bar, moire on the roof.
- **detail**: Parking meters, bins, umbrellas and menus are there. Loose squares, dotted palms and an empty road give it away.
- **traffic**: Not judged: the lab froze the street. Parked cars look acceptable in the car view; the street view is empty.
- **weather**: Not judged: clear weather only.
- **stability**: Edges jump between frames in every measured group (1.5 to 4.6 % of their contrast, limit 1 %; a picture without any smoothing has 2 %). Measured with the smearing in place, so it must be measured again.
- **performance**: Not measured: software rasteriser.
- **photograph**: Beside a real photograph nobody would hesitate for a second.

- `judge_1000_drive`: 9 of 23 numbers outside the range of real photographs; worst: tiles without any texture, % 17.19 (real 0.323 to 3.694); edge width 10 to 90 %, px 2.72 (real 1.593 to 2.396); road detail, 2 px 1.2 (real 2.45 to 11.31); road detail, 1 px 1.05 (real 2.465 to 13.417)

  Edges at 2560x1440 (limits: one-pixel edges 55 %, wobble 0.21 px, shimmer 1 % of contrast)

  | thing | one-pixel edges | wobble px | shimmer % | frames |
  |---|---|---|---|---|
  | wing | 0 % | too few straight edges | 2.82 | 60 |
  | car | 0 % | 0.162 | 2.43 | 60 |
  | street lamps | 6 % | too few straight edges | 2.24 | 60 |
  | railings | 13 % | too few straight edges | 2.83 | 60 |
  | palms and leaves | 12 % | 0.167 | 2.53 | 60 |
  | lane paint | 5 % | too few straight edges | 1.50 | 60 |
  | signs | 3 % | too few straight edges | 2.61 | 60 |
  | buildings | 8 % | too few straight edges | 2.71 | 60 |

- `judge_1000_north_night`: 10 of 23 numbers outside the range of real photographs; worst: edge width 10 to 90 %, px 5.38 (real 1.593 to 2.396); deep shadow (5 %) 87.74 (real 17.71 to 63.7); tiles without any texture, % 9.75 (real 0.323 to 3.694); black level (1 %) 60.35 (real 6.51 to 42.84)

  Edges at 2560x1440 (limits: one-pixel edges 55 %, wobble 0.21 px, shimmer 1 % of contrast)

  | thing | one-pixel edges | wobble px | shimmer % | frames |
  |---|---|---|---|---|
  | street lamps | 4 % | too few straight edges | 2.07 | 60 |
  | railings | 11 % | too few straight edges | 4.59 | 60 |
  | palms and leaves | 10 % | too few straight edges | 2.48 | 60 |
  | lane paint | 3 % | 0.179 | 1.78 | 60 |
  | signs | 6 % | too few straight edges | 1.89 | 60 |
  | buildings | 6 % | too few straight edges | 3.15 | 60 |

