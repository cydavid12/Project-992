# water: bay, creek and sea (branch fin/water, origin/main merged)
READY 82062ae

**Better**
- **Why it was a flat dark blue sheet:** the engine's table for rough surfaces gives far water 40 to 50 % of the sky a rough sea mirrors, and the shader held back 77 % of the water's own colour. Both now follow one published formula (Bruneton 2010; numbers in `Runtime/ocean/FLOW.md`).
- Turquoise flats, bluer channels from the depth map; grey-green in rain; wind patches; sparks of sunlight round the sun's mirror image that fade out before a pixel gets too long.
- Skyline and sky mirrored by day too, night columns from a picture smeared once instead of 9 reads.
- Waves thrown back by walls, slap foam, torn water behind piers; wet line, weed and oyster crust on sea walls. Event boats and dolphins leave wakes.
- Depth map: if the sea floor scan cannot be fetched, the build goes on with an assumed floor and says so, instead of stopping.

**Cost** (counted, not timed)
| | before | now |
|---|---|---|
| compute, no water in the picture | everything, every picture | nothing |
| compute, water beyond 260 m | 4 wave patches, every picture | 2, every second picture |
| compute, water beyond 90 m / nearer | 4 / 4 | 3 / 4 |
| reads per water pixel, far / near / within 24 m of a wall | 7 (night 16) everywhere | 5-6 / 7-8 / 9-10 |
| mirror picture 768 x 304 | night: every 6th picture | night: every 10 m driven; **day: new**, every 30 to 75 m; sky only at the open coast |
| triangles, same test view | 734,764 | 587,836, in up to 124 draws |

So near water by day costs up to 1 read more, beside walls up to 3 more.

**Tests:** tests/run.gd 239 checks, 0 failed (six new). all_scripts 161, 0 do not load.

**Seen (software renderer, made-up bay):** colours by day, glitter: `Handoff/renders/water`. **NOT seen yet:** the stronger mirroring (machine too busy to draw; bounded, it can never mirror more than the sky), night columns after it, storm, wet walls, wakes of events, puddle waves on a real road. Nothing on the Mac, no real depth map, no times.

**Off:** in `PLACES.miami` (ocean.gd): "lift": 0.0, "mirror": false, "flow": false. Puddle waves: `on = false` in streets/ripple.gd.

**Files of others:** streets/surface.gdshaderinc (tyre waves), streets/pave.gdshaderinc (wet line), cast/godot/events.gd (3 lines: wakes), app/main.gd (wetness to the sea), project.godot (2 globals), tests/run.gd.
