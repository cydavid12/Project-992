# The look: owner's order of 25 December 2026, after watching it on the Mac
"Trees are flashing, spawning and respawning; still looks like a game, no shadows, light clay-like textures." This order comes before new features.
Work in this order for EVERY surface the camera sees: real shape, then base colour, then texture, shading, lighting, then weather. "Have" was read from the code, not yet proven on the Mac.

| Owner asks for | State | Job |
|---|---|---|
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
