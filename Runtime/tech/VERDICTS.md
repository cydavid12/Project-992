# Tool verdicts (track rt/tech, 25 December 2026)
Only the user's list (no search for further tools, user decision). "Read" = licence read on the project's own page or its package record on 25 December; "not read" = said from general knowledge, check before use. All tools here are build-time tools: none adds frame time or memory to the Mac app unless the row says so.
This machine = Linux, 4 cores, no GPU.

## Fits: used or being used
| Tool | Verdict | What it gives, for whom | Hours | Licence, cost | Here without a GPU | Version seen | Not verified |
|---|---|---|---|---|---|---|---|
| Hypothesis | ADOPT | Invents awkward road junctions and finds those that build wrongly (`fuzz_junctions.py`; proof below). For streets, later worldgen and director | 1, done | MPL-2.0 (record read), free | yes | 6.x, pinned in `deps.lock` | |
| Copernicus GLO-30 | ALREADY HAVE | Terrain, `World/geo_fetch.py`, `Runtime/director/elevation.py` (worldgen, director) | 0 | free with notice (Shared/tools_findings.json) | yes | | |
| MetalFX | ALREADY HAVE | Upscaler option in `Runtime/app` (`--upscaler=metalfx`), built into Godot | 0 | part of macOS and Godot | no, Mac only | Godot 4.8 | its picture and speed: never run on a Mac |
| Recast Navigation | ALREADY HAVE | Built into Godot as its navigation server; cars follow the road graph, so only walkers off the pavement could need it | 0 | zlib (not read) | yes | in Godot | |
| FastNoiseLite | ALREADY HAVE | Built into Godot (`FastNoiseLite` class) | 0 | MIT (Python package record read) | yes | in Godot | |
| Basis Universal, KTX2 | ALREADY HAVE | `Runtime/scans/encode.mjs` (UASTC + zstd). Tiles use BC7 inside `.scn`, which needs no transcoding at load, so KTX2 for tiles would be a step back | 0 | Apache 2.0 (record read) | yes | ktx2-encoder 0.6.0 | |
| OpenCV | ALREADY HAVE | Lab detectors, recon | 0 | Apache 2.0 (read) | yes | 5.1.0 | |
| OpenEXR, OpenColorIO | ALREADY HAVE | Inside Blender for the reference renders. Godot does its own tone mapping (`Runtime/light`); an OCIO table on top would only fight it | 0 | BSD-3 (OpenColorIO record says "Copyright Contributors", OpenEXR record empty) | yes | 2.6.0, 3.5.5 | |

**Proof for Hypothesis.** `Runtime/streets/test_streets.py` checks the junctions of the Miami bench only. 100 invented cases, 5 seconds, found faults outside that bench. Counted on 867 random junctions of 3 or 4 arms (45 degrees or more apart, `trim()` used as documented): the pavement folds over itself in 525 (3 m kerb radius: 282 of 290; 6 m: 102 of 268; 9 m: 141 of 309), the asphalt in 153. Smallest case: a plain right-angled crossing, one lane each way, 3 m radius: 4.9 of 26 square metres face down, which shows as holes and flicker. At 6 and 9 m the same plain crossing is clean. Not yet known: how many real corners in the ten places are affected.

## Later
| Tool | Reason in one line |
|---|---|
| Metal Developer Tools, Xcode Instruments | The right way to find slow passes, but only on the user's Mac and only once the full build runs there. Free with Xcode (App Store account). |
| SAM 2 | Could cut cars and people out of reference photos. Weights and code Apache 2.0 (read), 39 M parameters, slow on a processor. Nobody is blocked without it. |
| Material Maker | MIT (not read); procedural materials with a Godot export. We have scans for the same surfaces, which look more real. |
| Ruckig | MIT (read), 0.19.4. Smooth braking and steering limited by jerk. It is C++ and Python; the director runs in GDScript, so it would need a native library for the Mac. Only if car motion is judged jerky. |
| OpenTopography | Fine terrain where national data is missing (Amalfi). Its API needs a free account and key: user's decision. |

## Rejected
| Tool | Reason in one line |
|---|---|
| Unreal City Sample (PCG) | Fab label read on "City Sample Buildings": "UE-Only Content - Licensed for Use Only with Unreal Engine-based Products". May not be used in Godot. |
| Unreal MCP | Drives the Unreal editor; we have no Unreal here and may not switch engine without measurements. |
| Houdini | Free Apprentice edition is non-commercial, with its own file format and watermarked renders (read). Indie is paid (269 to 299 USD a year in two third-party lists; not on SideFX's own page). Would repeat `Runtime/worldgen`. |
| MOSAIQ | No city or building tool of that name found; please say which one is meant. |
| Procgen Maps, City Builder | Several products share these names and none could be identified; please send a link. |
| OSM RoadRunner (read as MathWorks RoadRunner with OpenStreetMap import) | Commercial, price only on request; OpenStreetMap import carries no heights (MathWorks help). `Runtime/streets` already builds roads with real wear and markings. |
| Blosm | Same map data as `World/geo_fetch.py`, but inside Blender by hand. Its Google 3D cities may not be stored (Shared/tools_findings.json). |
| Esri CityEngine | No public price, sold with ArcGIS user types ("contact sales"); 2026.1 is the last version for Linux (its release notes, via search). Facades would need our own rules anyway. |
| Substance 3D | 59.99 USD a month (Adobe page read). CC0 scans cover the need. |
| MaterialX, OpenPBR | Exchange formats. Godot reads neither, so no pixel changes. Apache 2.0 (MaterialX record read). |
| OpenUSD | Exchange format; Godot does not import it and all our parts speak glTF. |
| KitBash3D | 708 USD a year (page read). Game engines other than Unreal are not mentioned on that page. See "For the user". |
| SpeedTree | Free Learning edition cannot export (Unity's documentation, via search). Indie 19 USD a month. See "For the user". |
| Gaea, World Machine | Terrain is real survey data here; invented relief would lower the geographic score. Gaea: Windows only, free up to 1K. World Machine: free up to 1025 px, non-commercial (both pages read). |
| CARLA, Project Chrono | CARLA 1.0 needs Unreal Engine 5.8 (its documentation read) and its cars are Unreal files. Chrono is car physics nobody can see at cruising speed. |
| Lanelet2, Valhalla, OSRM | `Runtime/director/build_graph.py` already makes the lane graph and legal routes for finite corridors. No visible gain. |
| Simplygon | 42,000 USD per title and year (its page, via search). Godot's meshoptimizer levels are in `bake_tile.gd`. |
| LPIPS, DINOv2 | They tell how alike two pictures are, not what is wrong. The lab already names faults and compares 23 measured numbers with photographs, and an AI score alone proves nothing (contract). LPIPS BSD (record read), DINOv2 small Apache 2.0 (model page read). |
| pytest | MIT (read). Our tests are plain scripts with an exit code, which the pipeline already runs; rewriting them shows nothing new. |
| Snakemake | MIT, 9.27.2 (read). Good, but judges freshness mostly by file time, which every fresh clone resets, and it handles folders badly. 14 steps need about 150 lines of plain Python (`build.py`). |
| DVC | Apache 2.0, 3.67.1 (read). Caches by content, but runs steps one after the other and wants a storage server to be useful. |

## For the user (nothing bought)
| Product | Price | Would help with |
|---|---|---|
| KitBash3D library, individual | 708 USD a year (59 a month, billed yearly) | Ready city buildings. First have their licence text confirm use inside a Godot app. |
| SpeedTree Indie | 19 USD a month, under 100,000 USD revenue | Better street trees and palms with wind. First confirm that exports may ship in Godot. |
Neither is recommended before the free scans and our own generator have been judged by the lab.

## Section 29 (owner, 25 December, 08:35 UTC): 264 repositories
All checked by script for existence, commit and licence: `registry.csv` (P0 in use, P1 named benchmark next, P2 reference, P3 not useful, not public or licence forbids). Class and reason are judgements from what the project lacks, not measurements, unless the row says so. Nothing is cloned to claim progress; a P1 tool is installed only for its named job, pinned, in its own environment.
