READY 2bcfa25
# Audit of all agreed features, for the Miami app
Checked on 26 December 2026, from 15:22 to 15:33 UTC, on origin/main ce2e02d. All 467 rows of `Runtime/FEATURES.csv` (left unchanged); each row with its evidence is in `Runtime/teamb/audit.csv`.
How: read from `Runtime/app/main.gd` outwards, so that WORKS means "the running app calls it and a named test or picture shows it". Where a test proves the logic but nobody has seen the picture, the row says so.

## Totals
| status | rows | meaning |
|---|---|---|
| WORKS | 156 | called in the app, proven by a named test or picture |
| BUILT | 12 | called, not proven |
| PART | 61 | something named is missing |
| MISSING | 7 | not there |
| NOT_WANTED | 37 | a later decision of the owner took it back |
| OTHER_CITY | 194 | only for another city (75 place rows, 98 events of other cities, the rest links between cities, snow) |

Of the 236 rows that count for Miami: 156 work, 12 are built but unproven, 61 are partly there, 7 are missing. "WORKS" does not mean "looks real": the look has its own rows (OWN01, OWN02, OWN21, OWN34), and all of them are PART.

## Found by this audit, on no list so far
1. **Trains without tracks.** `cast/godot/movers.gd` draws the Metromover and Metrorail of the map 7.2 m above the *Porsche's own* height; there is no viaduct in the city, so they fly, and rise and sink with the Porsche. They cross the drive at km 8.6, 10.2, 10.8, 14.5 and 16.1. The coast railway crosses the road at street level at km 19.8, with no rails, no gates, nobody stopping. Counted over 24 laps with the director's own timetable: a train within 900 m for 41 minutes of an hour (mostly hidden by houses), within 150 m for 117 seconds. None came within 25 m of the Porsche at street level in those laps, but nothing prevents it. The picture itself was not drawn.
2. **The solid world is empty.** `director/solids.gd` is loaded and asked, but nothing fills it: no tile calls `add`, and the one hook there is (`cast/godot/parked.gd`, `_body`) asks for `world` and `later()`, which `solids.gd` does not have (run to make sure: null and false). So `live()` stays false: other cars and wrecks can still pass through trees and posts. For the Porsche the build clears the path instead.
3. **Birthday, battery below 20 %, Focus and music** have rules and passing tests, but nothing in the app feeds them.
4. **Two airliner systems** run at once in Miami (`heavens.gd` and `movers.gd`): from reading, not seen.
5. **Street signs** hang from the signals with names picked by chance ("Hudspeth St" on Brickell Avenue).
6. **The README on the front page** still describes the old film app.
7. The black car (XTR02) waits for an event of another city and can never come.

## Everything PART or MISSING
Order: visible to the owner (1 to 5) times ease (small 3, medium 2, large 1). NOW: somebody works on it today.

| points | id | feature | status | what is missing | effort | visible |
|---|---|---|---|---|---|---|
| 15 | TRA02 | Scooters, bicycles, boats, trams, trains, metro | PART | TRAINS FLOAT (on average 117 s of every lap one is within 150 m of the Porsche, counted for this audit with ambient.gd): Metromover and Metrorail are drawn 7.2 m above the Porsche without any guideway (crossing the drive at km 8.6, 10.2, 10.8, 14.5, 16.1), the port branch likewise at km 9.6, and the coast railway runs at street level across the road at km 19.8 without rails, gates or anybody stopping; small: switch them off in Miami until the viaduct stands; large: finish fin/mover and fin/rail | small | 5 |
| 10 | LIV11 | Rain changes road, reflections, car, visibility, speed, grip and sound | PART | the look: road hardly mirrors, splashes too big (city/n_ocean_rain; job rain2); it also rains under bridges and decks, fin/wet has an unfinished shelter; NOW: rain look | medium | 5 |
| 10 | LIV21 | Recognisable landmarks per place | MISSING | Freedom Tower, the arena and the white frame tower at km 9.2 to 9.6 are plain houses; the skyline has seven own shapes far away; fin/landmarks holds six models, unfinished | medium | 5 |
| 10 | LIV24 | Detail levels without visible steps | PART | plants and houses still change in view: 88 sudden changes in the one film (teamb/plants.md), steps at 45 and 170 m not looked at | medium | 5 |
| 10 | LIV28 | No memory growth, no stalls; normal desktop stays responsive | PART | Mac round 3: 41 stalls over 50 ms and 12 over 250 ms in ten minutes; cures since are not measured; NOW: Mac round 5 (build, install, measure) | medium | 5 |
| 10 | OWN02 | Never pixelated: sharp edges, no shimmer, native resolution | PART | Mac draws at 67 % per side and scales up; lab found shimmer of railings, signs and leaves; fin/edges unfinished | medium | 5 |
| 10 | OWN21 | No visible pixels: at least 67% of display pixels per side in every preset, smooth edges o | PART | 67 % is held; edges of railings, signs and plants still crawl (lab), comb edges on near cars; fin/edges unfinished | medium | 5 |
| 10 | WET01 | Rain film, beads and streams follow panels, avoid plate | PART | drops are flat dots close up; lead's rain picture shows splashes like popcorn on the lid (job rain2 works on it); NOW: rain look | medium | 5 |
| 9 | CAL08 | Optional birthday effect, date typed locally | MISSING | no place to type the date since the menu went; fin/react holds an unfinished drone show for it | small | 3 |
| 9 | CAR03 | Exposed carbon weave without moire | PART | weave fades so early that the wing reads as smooth dark metal from the chase camera (teamb/porsche.md, seen in every city picture) | small | 3 |
| 9 | CAR09 | Hollow exhaust outlets with depth and restrained rims | PART | hollow and dark inside; lips look slightly angular close up, bright rims by day (teamb/porsche.md) | small | 3 |
| 9 | CRS05 | Place-specific: taxi clips a hydrant and water jets up (new-york); car slides into a snowb | PART | hydrant scene exists but is not in Miami's list; the rest belongs to other cities; NOW: accidents of other cars | small | 3 |
| 9 | MOT17 | Tiny idle shake on the car only | MISSING | the start show works out a shake but nobody passes it to the car; idle at a red light is perfectly still | small | 3 |
| 9 | XTR06 | World clock: real moon phase, meteor showers on their dates, solstice light, first snow, N | PART | birthday sky-writing is called by nobody (CAL08); first snow does not apply | small | 3 |
| 8 | EVT08 | Original supercars pass or fall behind | PART | all sports cars are one model, "concept" (vehicle/godot/traffic.gd:12); job exotics; NOW: exotic cars | medium | 4 |
| 8 | LIV08 | Pedestrians, cyclists, boats, trains, wildlife, aircraft where they belong | PART | trains without tracks or viaduct (TRA02); no lizards, iguanas or pelicans: the small bay life is off because its bodies are boxes (cast/godot/miami.gd:5) | medium | 4 |
| 8 | LIV19 | Roads with crossings, manholes, drains, repairs, bus stops, barriers, bridges | PART | left paint faults at km 3.43, 8.02, 10.8, 24.5, 25.72, 26.6, 28.2 (teamb/lines.md; stray lines in n_km28_20); big chunky kerb stones at Brickell | medium | 4 |
| 8 | LIV22 | Place-specific plants, furniture, traffic mix, light, sound | PART | street signs over the road carry invented names picked by chance (streets/signs.py:59): "Hudspeth St" on Brickell Avenue, "Linden St" on Biscayne | medium | 4 |
| 8 | OWN37 | Real physics: no car passes through trees, posts, walls or cars; crash events hit them, st | PART | NOTHING fills the solid world: no tile calls solids.add, and cast/godot/parked.gd:173-185 asks for "world" and later(), which solids.gd does not have, so solids.live() stays false and other cars and wrecks still go through trees, posts and walls; clips are recorded and straight; fin/wire has the wiring, unfinished; job crash runs; NOW: accidents of other cars | medium | 4 |
| 8 | SPE03 | all with lanes: open roadster | PART | there is no open car: closed "concept" body; NOW: exotic cars | medium | 4 |
| 8 | SPE28 | miami: convertible alongside | PART | the car alongside is a closed coupe (job exotics); NOW: exotic cars | medium | 4 |
| 8 | TRA01 | Varied ordinary cars, taxis, vans, buses, trucks, plough | PART | cars, vans, buses, trucks, pickups drive; no taxis or service vehicles in Miami's mix, truck rear doors black (job details); saloons look like one family; NOW: details (palms, parked motorcycles, truck doors, paint spread) | medium | 4 |
| 8 | TRA08 | Supercars of original design, never named as real cars | PART | one body for every supercar; job exotics builds more; NOW: exotic cars | medium | 4 |
| 8 | TST09 | Real Mac build, frame time, power, desktop behaviour proven | PART | frame time of today's code, power, sleep, quit, one night: open; NOW: Mac round 5 (build, install, measure) | medium | 4 |
| 6 | LIV31 | Rendered endurance run | PART | no rendered night on the Mac yet; NOW: Mac round 5 (build, install, measure) | medium | 3 |
| 6 | LIV34 | Clean install and removal, no terminal or editor needed | PART | today it needs a Mac session with terminal and Godot to build; no ready file to download and open | medium | 3 |
| 6 | MOT05 | Speed limited by curve, wetness, jerk and stopping distance | PART | brake jolts up to 9.5 m/s2 now and then (director/STATUS.md, open) | medium | 3 |
| 6 | OWN22 | Textures near the car sharp: 512 px per metre within 10 m, mipmaps and anisotropic filteri | PART | 512 px per metre near the car was only reached on fin/textures (unfinished, audit tool there) | medium | 3 |
| 6 | SPE01 | all with lanes: original supercars in varied colours pass or fall behind: low mid-engine w | PART | comes as "concept", not as a wedge (job exotics); NOW: exotic cars | medium | 3 |
| 6 | SPE02 | all with lanes: long-nose front-engine GT | PART | the long-nose GT is the same "concept" body; NOW: exotic cars | medium | 3 |
| 6 | SPE84 | miami: flamingos | PART | gulls coloured pink, no flamingo body | medium | 3 |
| 6 | SPE85 | miami: low-rider hopping at a light | PART | an ordinary modern saloon that hops | medium | 3 |
| 6 | TRA04 | Lane and headway planning, no overlaps, looped | PART | other cars still brush each other at km 5.8 and 19.94 (lanes 2.27 m apart, 5 to 11 cm) | medium | 3 |
| 6 | CAR06 | Dark tinted glass with second inner reflection | PART | tint is there; the second, inner reflection was never built in the live glass shader | small | 2 |
| 6 | INS05 | README with launch, settings, credits, removal | PART | the README on the front page of the repository still describes the old film app: Settings, ten places, 60 fps | small | 2 |
| 6 | MAC03 | Unplugged or below 20%: calm, fewer extras | PART | below 20 %: the helper never reports the charge (app/core/mac.gd:3), so the second step can never happen | small | 2 |
| 6 | MOT06 | Pace varies by hour of day | PART | the Porsche itself drives the same pace at 3:00 and 15:00 when the road is free | small | 2 |
| 6 | SND05 | Tunnel echo builds in half a second, fades at mouth | PART | only in link tunnels; under Miami's decks there is no echo at all (job sound: underpass echo); NOW: sound with siren | small | 2 |
| 6 | TST03 | Mac part: ten-minute scripted session with counters | PART | 60 s self test and profile exist; the scripted session on the finished app has not run; NOW: Mac round 5 (build, install, measure) | small | 2 |
| 6 | XTR02 | Chains: the same black armoured car in Nocturne and Miami | PART | can never play in the Miami app; drop "requires" and it does | small | 2 |
| 6 | XTR11 | Car touches: headlamp flash answered by a passing supercar | PART | the Porsche never flashes first or answers | small | 2 |
| 5 | DSP06 | Steady 30 fps at 2560 x 1664 | PART | 28 to 31 fps by day, 22 at dusk and night, 20 in rain, 23 in Brickell; many cuts since, nothing measured yet (Mac round 5 runs); NOW: Mac round 5 (build, install, measure) | large | 5 |
| 5 | LIV27 | Steady 30 fps or better measured on the Mac | PART | 22 fps at night, 20 in rain in the last measurement; NOW: Mac round 5 (build, install, measure) | large | 5 |
| 5 | OWN01 | Looks like real life in every place: lab 95 or more, independent reviewer, per place, neve | PART | no independent score of today's city; the goal 95 is far | large | 5 |
| 5 | OWN34 | Everything the camera sees along the route is at full quality; what it cannot see is not b | PART | see OWN01, LIV16, LIV21, LIV24 | large | 5 |
| 4 | OWN28 | Miami follows the real map, with its real bridges in true shape and height: MacArthur, Jul | PART | I-395 signature arches are not built (teamb/bridges.md), and the people mover's bridges are missing | large | 4 |
| 4 | CAL05 | Seasonal snow, blossom, autumn leaves | PART | no flame trees in bloom in early summer, no change of the plants with the month; Miami has no autumn or snow | medium | 2 |
| 4 | CRS04 | Aftermath scenes: car on a recovery truck, police and amber lights, cones, skid marks left | PART | cones, police and truck in one recorded scene; no skid marks that stay for the rest of the lap (nothing in the code); NOW: accidents of other cars | medium | 2 |
| 4 | LIV18 | Roof equipment, fire escapes, balconies, signs | PART | roofs of most houses are bare from the causeways and ramps; fin/rooftops unfinished; fire escapes do not belong to Miami | medium | 2 |
| 4 | MAC04 | Focus mode makes it quieter when allowed | PART | macOS answers only after a permission the app never asks for (app/MAC.md): in practice nothing happens | medium | 2 |
| 4 | MAC05 | Optional subtle music reaction via public interface | MISSING | fin/react holds an unfinished version | medium | 2 |
| 4 | MIA06 | Expansion joints, motorboats, palms, port | PART | no sound of deck joints, palms in the wind or surf on the beach; port cranes and ships are not in the picture (job sound runs); NOW: sound with siren | medium | 2 |
| 4 | OWN13 | Speed and mood react to the Mac (power, battery, heat, load) | PART | charge below 20 %, music and Focus do nothing (MAC03 to MAC05) | medium | 2 |
| 4 | OWN18 | All earlier libraries (World, Effects, Audio, Locations) in use | PART | 17 landmarks of the old library stand unused; Metromover viaduct missing | medium | 2 |
| 4 | OWN29 | Calibration loop: engine pictures measured against real Miami in five lights until gains l | PART | no round on today's city; night and rain have hardly any references | medium | 2 |
| 4 | SPE04 | all with lanes: hypercar with active wing | PART | same body, no moving wing; NOW: exotic cars | medium | 2 |
| 3 | XTR14 | Drive moments: tunnel blast with light streaks | MISSING | short dark stretch with lamp streaks under the I-395 deck (km 13.9, 14.1) is the nearest thing; needs another route or a lit underpass (fin/under unfinished) | large | 3 |
| 3 | APP11 | VoiceOver labels, Tab, Escape, text size, localisation | PART | labels, Tab, Escape are there; no other language, no larger text | small | 1 |
| 3 | CAR14 | Hands and head react slightly to steering | PART | the head pivot P992_Head is collected but never moved | small | 1 |
| 3 | LIV30 | 24 hour, 7 day and 30 day simulation runs | PART | no 30-day run finished; the traffic code changed since the 7-day runs | small | 1 |
| 3 | WET07 | Condensing exhaust in cold air | MISSING | white breath at the pipes on cool Miami mornings (below about 12 degrees, a few days a year) | small | 1 |
| 3 | XTR12 | Car touches: snow, dust, salt and rain carried from place to place and washed off | PART | no salt spray; forgotten at each start; the rest concerns other cities | small | 1 |
| 2 | MIA02 | Bay crossing, deco boulevard, canal road, port tunnel | PART | the port tunnel is not: the agreed 30 km route has no tunnel (tunnel_joins_m 0) | large | 2 |
| 2 | INS02 | One scene-preparation command with estimate | PART | the Mac still needs about ten commands in the right order (cast after the city, drips after the pack); not one | medium | 1 |
| 2 | LIV36 | Shared physics ready for a later playable mode | PART | sweeps exist, nothing fills them (OWN37) | medium | 1 |
| 2 | OWN30 | At least 60 real Miami reference sequences: day, sunrise, sunset, night, overcast, rain | PART | only a handful at night, dawn or in rain | medium | 1 |
| 1 | MIA07 | White waterproof strips, warm ventilation chamber | MISSING | white strips and ventilation chamber of the port tunnel; needs another route | large | 1 |
| 1 | MOT01 | Distance-driven lane path, fixed 120 Hz simulation | PART | 10 Hz with interpolation instead of 120 Hz; smooth in the tests, so nothing to see | - | 1 |

## BUILT: called, but nothing proves it yet
| id | feature | open | visible |
|---|---|---|---|
| DSP01 | Click-through window behind Finder icons, every Space | the finished app was never tried on the Mac (SHIP.md 2, 3); NOW: Mac round 5 (build, install, measure) | 5 |
| INS01 | One command checks, builds and starts | never run to the end on the Mac (round 5, step 4); NOW: Mac round 5 (build, install, measure) | 5 |
| OWN32 | No menu and no icon: install, it starts, starts again after a restart, runs by itself | start after a restart of the Mac never tried (SHIP.md 6); NOW: Mac round 5 (build, install, measure) | 5 |
| WET02 | Wheel spray and mist, zero when stopped | spray at speed never seen in a picture after the rewrite c513e5e (job rain2); NOW: rain look | 4 |
| DSP02 | Mission Control, Stage Manager, full screen, lock screen safe | Mission Control, Stage Manager, lock screen never tried; NOW: Mac round 5 (build, install, measure) | 4 |
| DSP03 | Quit restores normal desktop at once | Quit from the panel never pressed on the Mac (SHIP.md 4); NOW: Mac round 5 (build, install, measure) | 4 |
| CAR13 | Helmeted, gloved driver seated naturally, hands on wheel | no picture shows the driver through the tinted rear window | 2 |
| WET08 | Heat shimmer only above exhaust and hot far road | far hot road only; none above the exhaust; never judged in a picture | 2 |
| XTR09 | Car touches: brake discs glow after hard braking at night | glow never seen in a picture; mostly hidden behind the rear wheels | 2 |
| CAR12 | Articulated wipers that sweep in rain and snow | windscreen is not visible from the rear quarter; no picture | 1 |
| SND08 | Cooling ticks after a hard run | never observed in a run | 1 |
| DSP07 | 4K output path for external display | 4K speed and memory unknown | 1 |

## WORKS by test, but somebody must still look at it (visible 4 or 5)
- CAR02 Frozen silver paint, faint icy blue, fine flake, no sparkle: new lacquer not yet seen on the Mac
- CAR11 Upper wing blade on real hinge with plausible motion: the moving blade was never seen in a picture
- MOT09 Lane changes with early indicator, cancelled afterwards: lane change never seen in a picture
- MOT15 Startup: black, tail bar, engine, idle, pull away: never seen on the Mac
- EVT07 Full randomised catalogue, about 65 events: most were never looked at as a picture in the real city
- CAL06 Holiday, Halloween, festival decorations: by day only wire; Halloween, Pride and July never seen
- CAL07 New Year's fireworks, meteor showers: firework reflections in windows never seen
- CAL13 Puddles in low points, tyre tracks dry first: only seen in a bench, puddles may lie as streaks (STATE 26 Dec 03:40); job rain2; NOW: rain look
- TRA06 Pedestrians: locked feet, seasonal clothes, umbrellas, clear in time: people beyond 9 m look like dolls in stills; new heads (148b509) not seen in the app
- PWR03 Wake returns to right place, no replay: real Mac still to be tried
- SPE31 miami: dolphins beside the causeway: never looked at as a picture
- XTR07 Car touches: wing drops flat on open straights and rises under braking: never seen in a picture or on the Mac
- XTR08 Car touches: exhaust crackle flash on lift-off: never seen in a picture
- XTR16 Drive moments: drawbridge or level crossing stop: open leaves never seen in the real city; opens rarely (7 % per approach)
- OWN08 Real-looking stocked stores (invented names) in every city: not yet seen in the finished city by day; some signs overlap or repeat (n_km28_20)
- OWN11 Real ocean and water in every place with water: new water never seen in the real city from the causeway
- LIV17 Rooms behind windows, varied window light by hour: new rooms not yet seen in the city; in q_ocean_night windows are still white squares; NOW: neon
- LIV33 Recovery after sleep and after restart: real Mac still to be tried (SHIP.md 6, 7, 11)
- OWN36 Biscayne Bay from the causeways: real depth colours, short waves, boat: new water not seen in the real city; rain rings and wakes never seen

## What this audit did itself
Run again here, headless, 0 failed: `tests/reactions.gd` 23, `birthday.gd` 36, `panel.gd` 46, `start_show.gd` 34, `choices.gd` 51, `vehicle/test/habits.gd` ALL PASS, `tech/check_assets.py` PASSED. `events_rate.gd` was started again but cut off by the time limit; its result is taken from the lead's log of this morning. All other test numbers come from the hand-ins in `teamb/` and `Shared/STATE.md`, not from runs of mine.
Opened by me: seven of the lead's software pictures of the real city (km 1.2 by day, night and rain, km 6.5, 11.8, 18.2, 28.2; "city/..." in the table, on the cloud machine only), two of the Mac's round 3 (km 8.8, 10.2) and `vehicle_rt/states.jpg`. Every other picture named as evidence is quoted from the hand-in that made it, not judged again.
**Not checked:** anything on a Mac, any sound by ear, any picture in motion. Branches fin/* named here as unfinished were only listed, not read.
