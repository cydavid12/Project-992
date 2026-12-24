# Special events (user request, 2026-12-24: many, cool, all randomised)
Form **patch**: re-render only a rectangle of the base loop's own frames (same camera, same car), including the event's shadow, light and reflections. Cheap, so use it for most. Form **branch**: a clip that leaves and rejoins the loop; only for things that change the car or camera.
Rarity guide, per opportunity (one every 60-180 s): common 60%, uncommon 28%, rare 10%, legendary 2%. Never the same event twice in a row. Gate by hour, weather and season. Keep events beside or above the car, never covering it.
All characters, creatures and vehicles are ORIGINAL designs: no copied costumes, emblems, logos or film vehicles (the brief requires it and the repository is public).

| Place | Common / uncommon | Rare / legendary |
|---|---|---|
| all with lanes | original supercars in varied colours pass or fall behind: low mid-engine wedge, long-nose front-engine GT, open roadster, hypercar with active wing | a convoy of three supercars; one classic racer with yellow headlamps |
| new-york | cab crosses, helicopter beyond rooftops, steam plume bursts, police lights down a side street | **masked acrobat swinging on lines between towers** (own suit design); glider-cape partner crossing after them; a caped figure watching from a rooftop ledge; signal light sweeping the clouds |
| tokyo | train, umbrellas crossing, drift coupe idling in a side street, neon sign flickers | giant original hologram fish swimming between buildings; courier on a light-trail motorcycle; a huge shadowy creature silhouette far behind the skyline during lightning |
| nocturne | freight train, searchlight, armoured motorcyclist | masked vigilante silhouette on a gargoyle in lightning; an unmarked black armoured car passes the other way |
| miami | speedboat, convertible alongside, seaplane | partial rainbow; dolphins beside the causeway; waterspout far offshore |
| dubai | metro, aircraft, gold supercar | jet-wing flyer trailing smoke past the tower; falcon crossing close; drone show forming shapes |
| amalfi | ferry, scooters, classic roadster on the way down | sailboats rounding the headland; vintage race cars in line |
| swiss-alps | gondola, hikers, ski bus | powder slide; wingsuit flyer along the ridge; ibex on a ledge; steam train on a viaduct |
| norway | fishing boat, distant ferry | two whales; aurora surge; meteor fireball reflected in the fjord |
| iceland | seabirds, wind-lifted waterfall | distant fissure glow; geyser burst; giant troll-like rock that turns its head once |
| elysium | bird flock, sun shaft | giant ribbed-wing glider; floating island drifting out of cloud; dragon-like creature far off, partly hidden by mist |

Target: 6-8 per place, about 65 in total, all in scope (user, 2026-12-24). Build shared pieces once: supercars, flying figure rig, boats, birds, aircraft.

## Second wave (user: "more and more extras, it should be insane")
**Chains:** some events continue in the next place: the New York acrobat's silhouette on a Tokyo roof later the same night; the same black armoured car in Nocturne and Miami; the fireball seen in Norway leaves a faint smoke trail at dawn in Iceland. Stored as local state only.
**Once-only moments:** one secret event per place that plays at most once a month; a total of ten completes the collection in the menu.
**World clock:** real moon phase, meteor showers on their dates, solstice light, first snow, New Year's fireworks at local midnight, Halloween and holiday windows, optional local birthday sky-writing.
**Car touches:** wing drops flat on open straights and rises under braking; exhaust crackle flash on lift-off; brake discs glow after hard braking at night; indicators before lane changes; headlamp flash answered by a passing supercar; snow, dust, salt and rain carried from place to place and washed off.
**Drive moments:** convoy with two supercars for half a minute; tunnel blast with light streaks; following a snowplough; drawbridge or level crossing stop; ferry queue; police car passes on another call.

| Place | Added events |
|---|---|
| new-york | subway sparks on an elevated line; airship with abstract light panels; yellow-cab gridlock parting; steam-lit chase of three original villains' vehicles two streets away; rooftop pigeons bursting up; ticker-paper parade morning |
| tokyo | drift meet glimpsed in a car park; giant robot statue whose eyes light up; delivery drones in formation; cherry petals in spring; lightning over the towers |
| nocturne | swarm of bats across the moon; clock tower striking with light; gliding hero crossing between towers; ghostly tram with no driver |
| miami | heat lightning over the sea; neon hotel fronts switching on in a wave; airboat; flamingos; low-rider hopping at a light; rocket launch far up the coast |
| dubai | sandstorm wall on the horizon; camels on a dune; fountain show; supercar parade; hot-air balloons at dawn |
| amalfi | wedding fireworks over the bay; lemon truck spilling a few lemons; seaplane landing; church procession with lanterns; dolphins |
| swiss-alps | avalanche-control helicopter; hot-air balloon; bobsleigh run beside the road; ice climbers with lamps; alpenglow surge |
| norway | orca pod; ice hotel glow; longship replica under sail; northern-lights corona; reindeer on the shoreline |
| iceland | lava river seen far off; ice cave glowing blue; column of steam lit by a rainbow; horses running with the car behind a fence; calving glacier |
| elysium | waterfall that flows upward for a few seconds; whale-shaped cloud swimming; glowing forest pulse; floating temple; second moon rising |

Rules: far away or beside the car, brief, physically lit, never comic or cluttered: one hero moment at a time. Nothing copied from films, comics or games. If an event does not look real in its test still, it is fixed or left out and reported.

## Crashes (user, 2026-12-24: "add occasional crashes"; overrides the brief's no-incident tone for OTHER vehicles)
Rarity: rare to legendary, never twice in one drive. The Porsche is never hit and never damaged: it must continue the loop unmarked. It reacts: lifts, brakes or changes lane, brake lamps on, then carries on. No injuries shown: drivers get out or stay unseen, no people are struck.
- Supercar spins on a wet or dusty patch ahead, slides to the barrier, hazards on (branch clip: the Porsche brakes and steers round).
- Two ordinary cars touch at a junction or lane merge, a bumper and glass scatter, hazards on (patch, side street or opposite lane).
- Truck sheds part of its load (boxes, lemons, hay) across the other carriageway (patch).
- Aftermath scenes: car on a recovery truck, police and amber lights, cones, skid marks left on the road for the rest of that drive.
- Place-specific: taxi clips a hydrant and water jets up (new-york); car slides into a snowbank (swiss-alps, norway); drift car taps the wall in a car park (tokyo); speedboat runs aground on a sandbar (miami); villain vehicle rolls two streets away during the chase (new-york, legendary).
Physics must be real: weight transfer, tyre smoke, debris with correct speed, damage that matches the contact. Supercars and traffic libraries need a damaged state and a spin pose.
