# The look: owner's order of 25 December 2026, after watching it on the Mac
"Trees are flashing, spawning and respawning; still looks like a game, no shadows, light clay-like textures." This order comes before new features.
Work in this order for EVERY surface the camera sees: real shape, then base colour, then texture, shading, lighting, then weather. "Have" was read from the code, not yet proven on the Mac.

| Owner asks for | State | Job |
|---|---|---|
| No pixels (owner again, 17:30 UTC) | the app draws 0.67 of the screen's size at balanced and scales up, because the Mac only manages 14 to 19 pictures per second | win speed first (profile), then spend it here: 0.77, then 0.85, then full size; compare at 100 % on the Mac's own screen, standing and driving |
| Depth to see and feel in asphalt, pavements, walls and cars (same message) | relief by normals only on roads and pavements | asphalt: stones, cracks, patches and joints with parallax and self-shade within 15 m, seen best at low sun and under lamps; pavements: joints and kerb edge as real shapes; cars: panel gaps, rubber seals, lamp depth, dark shade underneath; every object touches the ground with a shadow |
| Trees never flash or respawn | level fix of nature (3b71e5f, b90d428), unproven on the Mac | film 20 s of driving on the Mac, count sudden changes; fix until none |
| Shadows, soft | sun shadow maps with soft edges, contact shadows | prove they show on the Mac at balanced (day, 3 places); bodies under cars, awnings, trees; softer with distance |
| Not clay: PBR, procedural texture | measured materials on roads and new hotels; plain on many ordinary houses and parked cars | stains, roughness that varies, fine normals, glass that is dark; start with the houses nearest the road |
| Displacement | parallax in part of the facades, none on roads or pavements | parallax with self-shade within 25 m: joints, brick, kerbs, cracks; off beyond |
| Edge wear | roads and rocks only | worn, lighter, chipped edges and dirt in corners on walls, kerbs, rails, posts, signs |
| Procedural buildings | worldgen from real footprints and scanned heights | more depth: ledges, recessed windows, balconies, roof equipment; landmarks |
| Reflection on windows and water | car probe, screen reflections, one mirror for the sea at night | sharp reflection for the nearest windows (one shared street mirror or probe per block); sea mirror by day if speed allows |
| Flow map, water shape | wave simulation, shore, wakes; no real flow map near piers | flow round piers and along sea walls, foam lines |
| Volumetric light | fog volume only in murky weather | light shafts through palms at low sun, lamp cones in damp air; weigh cost |
| Particles | rain, spray, exhaust, events | dust, leaves, steam from covers, insects at lamps |
| Colour grading | tone curve and film passes | one grade per hour checked against Runtime/reference |
| Real clouds, sky light | volume clouds since 25 December | low sun colour, prove on the Mac |
| Nothing passes through anything (owner, 17:10 UTC: the car phased through a tree) | trees and posts have no body; the Porsche follows a path | 1. nothing solid stands on the path or in a lane (check in build.sh, rt/worldgen); 2. solid bodies for trunks, posts, walls, rails, parked cars; 3. a car that leaves the road in a crash event hits them, stops, bends and shakes the tree, drops leaves and parts. The Porsche itself brakes or steers round and is never hit (CRS06) |

Proof for each row: same view before and after ON THE MAC at balanced, beside a real photograph, cost in milliseconds. 30 pictures per second stays the limit: every addition names what it replaces.

Owner's second list (25 December, 17:35 UTC), read from the code, nothing of it proven on the Mac:
| Asked | State | Job |
|---|---|---|
| Photo-scanned assets for everything | scans for roads, plaster, plants, many street things; not for cars, people, houses | swap what still looks modelled and is seen close; free licences only (Runtime/scans, ASSETS.csv) |
| Clear-coat car paint | in body.gdshader and traffic.gdshader | ragged reflections on the haunches; parked cars |
| Dynamic reflections | car probe drawn in turns, street probes, screen reflections | follow the passing houses without jumps; cost |
| Parallax mapping | facades in part | roads, pavements, walls: under way |
| Ripple simulation | drawn rings in puddles (surface.gdshaderinc), wave simulation at sea | rings from drops, wheels through puddles push waves |
| Cascaded shadow maps | in the light rig | prove on the Mac |
| Heat haze | MISSING | over hot asphalt far ahead by day, behind exhausts; under way |
| God rays | only lamps in fog | sun shafts through palms and between houses; under way |
| Motion blur per object | in lens.glsl, by velocity | prove that wheels and passing cars blur and our car stays sharp |

## The bar for the overall look (owner, 25 December): as rich as the best modern open-world Miami
Only as a yardstick from publicly shown pictures; nothing is copied: no files, models, textures, map, signs, characters or shop names. Real Miami photographs decide when both differ.
- Light: warm hazy low sun, humid air that lifts the distance, soft shade, bright sky bounce; deep but readable night, neon that colours walls, cars and wet road.
- Streets are full: rows of parked cars of many kinds and ages, busy pavements, scooters, wires, bins, posters, menus, plants, awnings, stickers, leaves and stains. Nothing evenly spaced, nothing brand new everywhere.
- Colour: rich pastel walls against dark glass and green; skin, paint and sky never grey or neon by accident.
- Camera: gentle life, true blur, no game sharpness.
### The owner's exact target (a public 4K driving video of an open-world Miami; only its cover picture was seen here; never stored in the repository, never copied)
What it shows on a causeway like our MacArthur, and what ours lacks beside the Mac's picture of 25 December:
1. Camera a little higher and farther back: the road and its traffic fill the picture, the car takes about a third of the width.
2. Traffic: about ten different cars close ahead and across (old saloon, dark SUVs, van, lorry), 15 to 60 m apart; ours: one red car.
3. Speed: strong blur of the near road, rail and grass toward the edges, the car itself sharp.
4. Contrast: deep blacks under and behind cars and in crowns, bright cloud rims, a sun low enough for long shade across the lanes; ours is flat, pale and evenly lit.
5. Sky: big broken grey-white clouds with bright edges and dark undersides, layered; ours: three small cut-out clouds.
6. A real skyline in bluish haze behind the trees; ours: a few pale boxes.
7. Roadsides: steel rails on weathered posts on both sides of a grass verge, dirt along the edge, signs, a dense wall of dark trees; road surface grey, worn, oil-dark in lane centres, lighter seams.
8. Small life: birds, signs, light poles with thin arms.
Next job from this: street life along the camera's side (cast, streets, vehicle), within the speed budget.

## Done
- 25 December: ordinary houses (worldgen wall and facade shaders): the far fronts had NO surface relief at all, that was the clay look. Now plaster grain and slow waves, shade round openings, washed-down dirt under sills, chipped edges, dull dirt against a faint sheen. Seen on a test wall only (Handoff/renders/worldgen/wall_not_clay_before_after.jpg), not in the city, not on the Mac; needs a fresh pack. Costs up to 7 more texture reads per near pixel, unmeasured. House corners chip and darken when UV2.y stores the wall length, seen on the bench (Handoff/renders/worldgen/walls_after_8m_noon.jpg); a mesh that still has 0 there, including the current pack, does not.

## Seen in the night picture the owner called the best yet (Ocean Drive, 21:00, new city, balanced, 960x540)
1. Fine horizontal stripes on the van and on the Porsche's paint: suspect lamp shadow bias in the smaller atlas (shadow cut 0785464) or the low picture size. First.
2. Parked cars: hardly any shade under them, blank van, plain dark lamps.
3. Red haze shoots straight up from the vertical neon sign (glow or a flood light without a wall).
4. Headlamp pool hardly visible. By numbers partly true to life (about 2 lux at 20 m against 10 to 20 lux of the lamps), but photographs show some: compare with real night drives, then the road's night_tint and the beam.
5. Crowns of trees are a dark net; far street lamps melt into one bright line; road grain coarse and equal everywhere.
