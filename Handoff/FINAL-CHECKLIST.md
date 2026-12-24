# Final checklist: checks, the single final run, and what is open

State: 24 December 2026, main at commit 23693d0. Written by the checks worker (`lib/checks`). Everything below was run; nothing is assumed.

## 1. Validators (no Blender, about 6 seconds)

```
python3 Tools/validate.py                 every check; exit code 1 if one fails
python3 Tools/validate.py scenes plate    only these
python3 Tools/validate.py --all --json out.json
python3 Tools/validate.py --packs DIR     also check finished packs in DIR/<place>/
python3 Tools/validate.py --write-not-built   rewrite the list in section 6 from the present state
```

A finding is FAIL (wrong now), OPEN (not built or not decided; listed, does not fail) or INFO.

|Check|What it reads|
|---|---|
|`scenes`|`Locations/<place>/scene.py` against Tools/SCENE_API.md, as text: `SCENE`, `build`, `frame`, no code at import, no `sys.argv`, no `hash()`, no pipeline settings|
|`timings`|144-minute slots, 60 s loops, 12 s tunnel halves, join at loop frame 720, order of places: Motion/constants.json, RouteSchedule.swift, Catalog.swift, pack_common.py, the schema, every `location.json` and track spec|
|`events`|every event of Shared/EVENTS.md is built (data entry plus `event` segment with media in a pack manifest) or stands in section 6|
|`schema`|every manifest against Shared/schema and `pack_common.validate_manifest`; the two must agree|
|`credits`|author, page, checksum and licence (CC0 or OFL only) for every third-party asset; every asset of World/assets.json has a record|
|`brands`|no brand, film, comic or game names in lettering data or code; research notes and credits are reported as INFO|
|`personal`|no mail addresses, private folder paths, keys, or names of people who committed. `P992_PRIVATE_WORDS=word,word` adds the owner's own words without writing them into git|
|`files`|no media, archives or files over 5 MB in git or its history; review sheets under 900 kB|
|`plate`|one plate text in the author file, the generated outlines, the contract and every mention|

Link an event to its entry for certain with `"spec": "<key>"` in the entry; `python3 Tools/validate_events.py` prints every key and what it matched. Without `spec` the words are compared, which can be wrong: read the printed matches. A line that must name a brand carries the words `brand-ok`.

## 2. The single final run

```
Tools/final_run.sh               once; writes Handoff/FINAL-RESULT.md and refuses to run again
Tools/final_run.sh --rehearsal   same steps, result in cache/final/REHEARSAL-RESULT.md
```

Swift tests for the core and the app logic run at the same time; then Python tests and checks, the validators, and one tiny render, pack and import on the CPU (`Tools/pack_selftest.py`, 192x128). Each item ends as pass, fail or not-run-here, with the line of its own log. Thirteen items that need the Mac are listed in the result as OPEN for the owner.

## 3. Before the final run (coordinator)

- [ ] `python3 Tools/validate.py` has no FAIL, or every FAIL is accepted in STATE.md.
- [ ] `Tools/final_run.sh --rehearsal` has no fail and no avoidable not-run-here: Swift installed (`Tools/setup-cloud.sh`), `cache/audio` generated, `cache/vegetation` prepared.
- [ ] Section 6 is current: `python3 Tools/validate.py --write-not-built`, then read the difference.
- [ ] README "What does not work" matches the result.
- [ ] Then, once: `Tools/final_run.sh`, and commit `Handoff/FINAL-RESULT.md`.

## 4. Real failures on main today

|Where|What|Owner|
|---|---|---|
|`Locations/*/scene.py`|None of the ten places has a scene file. Nothing can be rendered. (`scenes`, 10 FAIL)|location packages|
|`Tools/prepare_scenes.py` line 81|`check_track` loops over `KINDS`, which now includes `event`, so every track is refused with "the track has no event". The end-to-end self-test fails after 12 s with no frame rendered. Use `KINDS[:3]`.|render pipeline (w31)|
|`World/assets.json`|`pine_sapling_medium` and `jacaranda_tree` have no credit record in any sources file. (`credits`)|vegetation / coordinator|
|`Shared/CONTRACT.md` 21, `Shared/COVERAGE.md` 21, 22, 376, `Shared/STATE.md` 71|The old plate text is still written out. It is a first name, in a public repository. (`plate`)|coordinator|
|`Tests/P992CoreTests/Fixtures/manifest-minimal.json`|Rejected by both the schema and the pipeline rules (unsafe depth path). Fine if the Swift test means it so; INFO only.|core|

OPEN, not failures: 150 of 150 events not built (15 have a data entry); no pack manifest for any place; seven places without `sources.json`; no merged credits file; 22 entries in tokyo, iceland and swiss-alps `events.json` match no event of Shared/EVENTS.md.

Not run here: `World/vegetation_check.py` (needs prepared scans in cache/vegetation), `Audio/check.py` (needs generated sound).

## 5. Only the Mac can show (all OPEN)

The table with commands and what to look for is written into the result file by `Tools/final_run.sh` (source: `MAC_ITEMS` in Tools/validate_report.py): build and start, Swift tests, three timed frames, the full render with VideoToolbox, interpolation, a ten-minute session, the tunnel, sleep and wake, displays, power and heat, login item, offline, removal. The app has no test clock or frame counter (coverage row TST03), so the session is judged by eye.

## 6. Events not built

One line per event of Shared/EVENTS.md that has no rendered clip. The `events` check fails when an event is neither built nor listed here, and when a line here names an event the file no longer has.

<!-- not-built:begin (written by Tools/validate.py --write-not-built) -->
- shared | supercar: low mid-engine wedge | no entry
- shared | supercar: long-nose front-engine GT | no entry
- shared | supercar: open roadster | no entry
- shared | supercar: hypercar with active wing | no entry
- shared | a convoy of three supercars | no entry
- shared | one classic racer with yellow headlamps | no entry
- new-york | cab crosses | no entry
- new-york | helicopter beyond rooftops | no entry
- new-york | steam plume bursts | no entry
- new-york | police lights down a side street | no entry
- new-york | masked acrobat swinging on lines between towers | no entry
- new-york | glider-cape partner crossing after them | no entry
- new-york | a caped figure watching from a rooftop ledge | no entry
- new-york | signal light sweeping the clouds | no entry
- tokyo | train | data entry `tky-ev-parallel-train`, no media slot
- tokyo | umbrellas crossing | data entry `tky-ev-umbrella-group`, no media slot
- tokyo | drift coupe idling in a side street | no entry
- tokyo | neon sign flickers | no entry
- tokyo | giant original hologram fish swimming between buildings | no entry
- tokyo | courier on a light-trail motorcycle | data entry `tky-ev-delivery-loading`, no media slot
- tokyo | a huge shadowy creature silhouette far behind the skyline during lightning | no entry
- nocturne | freight train | no entry
- nocturne | searchlight | no entry
- nocturne | armoured motorcyclist | no entry
- nocturne | masked vigilante silhouette on a gargoyle in lightning | no entry
- nocturne | an unmarked black armoured car passes the other way | no entry
- miami | speedboat | no entry
- miami | convertible alongside | no entry
- miami | seaplane | no entry
- miami | partial rainbow | no entry
- miami | dolphins beside the causeway | no entry
- miami | waterspout far offshore | no entry
- dubai | metro | no entry
- dubai | aircraft | no entry
- dubai | gold supercar | no entry
- dubai | jet-wing flyer trailing smoke past the tower | no entry
- dubai | falcon crossing close | no entry
- dubai | drone show forming shapes | no entry
- amalfi | ferry | no entry
- amalfi | scooters | no entry
- amalfi | classic roadster on the way down | no entry
- amalfi | sailboats rounding the headland | no entry
- amalfi | vintage race cars in line | no entry
- swiss-alps | gondola | data entry `gondola-overhead`, no media slot
- swiss-alps | hikers | data entry `distant-hikers`, no media slot
- swiss-alps | ski bus | data entry `ski-bus-oncoming`, no media slot
- swiss-alps | powder slide | data entry `powder-slide`, no media slot
- swiss-alps | wingsuit flyer along the ridge | no entry
- swiss-alps | ibex on a ledge | no entry
- swiss-alps | steam train on a viaduct | no entry
- norway | fishing boat | no entry
- norway | distant ferry | no entry
- norway | two whales | no entry
- norway | aurora surge | no entry
- norway | meteor fireball reflected in the fjord | no entry
- iceland | seabirds | data entry `ice-seabirds`, no media slot
- iceland | wind-lifted waterfall | no entry
- iceland | distant fissure glow | data entry `ice-fissure`, no media slot
- iceland | geyser burst | no entry
- iceland | giant troll-like rock that turns its head once | no entry
- elysium | bird flock | no entry
- elysium | sun shaft | no entry
- elysium | giant ribbed-wing glider | no entry
- elysium | floating island drifting out of cloud | no entry
- elysium | dragon-like creature far off, partly hidden by mist | no entry
- shared | the New York acrobat's silhouette on a Tokyo roof later the same night | no entry
- shared | the same black armoured car in Nocturne and Miami | no entry
- shared | the fireball seen in Norway leaves a faint smoke trail at dawn in Iceland | no entry
- shared | one secret event per place that plays at most once a month | no entry
- shared | a total of ten completes the collection in the menu | no entry
- shared | real moon phase | no entry
- shared | meteor showers on their dates | no entry
- shared | solstice light | no entry
- shared | first snow | no entry
- shared | New Year's fireworks at local midnight | no entry
- shared | Halloween and holiday windows | no entry
- shared | optional local birthday sky-writing | no entry
- shared | wing drops flat on open straights and rises under braking | no entry
- shared | exhaust crackle flash on lift-off | no entry
- shared | brake discs glow after hard braking at night | no entry
- shared | indicators before lane changes | no entry
- shared | headlamp flash answered by a passing supercar | no entry
- shared | snow, dust, salt and rain carried from place to place and washed off | no entry
- shared | convoy with two supercars for half a minute | no entry
- shared | tunnel blast with light streaks | no entry
- shared | following a snowplough | data entry `snowplough-oncoming`, no media slot
- shared | drawbridge or level crossing stop | no entry
- shared | ferry queue | no entry
- shared | police car passes on another call | no entry
- new-york | subway sparks on an elevated line | no entry
- new-york | airship with abstract light panels | no entry
- new-york | yellow-cab gridlock parting | no entry
- new-york | steam-lit chase of three original villains' vehicles two streets away | no entry
- new-york | rooftop pigeons bursting up | no entry
- new-york | ticker-paper parade morning | no entry
- tokyo | drift meet glimpsed in a car park | data entry `tky-ch-lantern-signal`, no media slot
- tokyo | giant robot statue whose eyes light up | no entry
- tokyo | delivery drones in formation | data entry `tky-ev-delivery-loading`, no media slot
- tokyo | cherry petals in spring | data entry `tky-ev-season-petals`, no media slot
- tokyo | lightning over the towers | no entry
- nocturne | swarm of bats across the moon | no entry
- nocturne | clock tower striking with light | no entry
- nocturne | gliding hero crossing between towers | no entry
- nocturne | ghostly tram with no driver | no entry
- miami | heat lightning over the sea | no entry
- miami | neon hotel fronts switching on in a wave | no entry
- miami | airboat | no entry
- miami | flamingos | no entry
- miami | low-rider hopping at a light | no entry
- miami | rocket launch far up the coast | no entry
- dubai | sandstorm wall on the horizon | no entry
- dubai | camels on a dune | no entry
- dubai | fountain show | no entry
- dubai | supercar parade | no entry
- dubai | hot-air balloons at dawn | no entry
- amalfi | wedding fireworks over the bay | no entry
- amalfi | lemon truck spilling a few lemons | no entry
- amalfi | seaplane landing | no entry
- amalfi | church procession with lanterns | no entry
- amalfi | dolphins | no entry
- swiss-alps | avalanche-control helicopter | no entry
- swiss-alps | hot-air balloon | no entry
- swiss-alps | bobsleigh run beside the road | no entry
- swiss-alps | ice climbers with lamps | no entry
- swiss-alps | alpenglow surge | no entry
- norway | orca pod | no entry
- norway | ice hotel glow | no entry
- norway | longship replica under sail | no entry
- norway | northern-lights corona | no entry
- norway | reindeer on the shoreline | no entry
- iceland | lava river seen far off | no entry
- iceland | ice cave glowing blue | no entry
- iceland | column of steam lit by a rainbow | no entry
- iceland | horses running with the car behind a fence | no entry
- iceland | calving glacier | data entry `ice-glacier-reveal`, no media slot
- elysium | waterfall that flows upward for a few seconds | no entry
- elysium | whale-shaped cloud swimming | no entry
- elysium | glowing forest pulse | no entry
- elysium | floating temple | no entry
- elysium | second moon rising | no entry
- shared | crash: Supercar spins on a wet or dusty patch ahead, slides to the barrier, hazards on (branch clip | no entry
- shared | crash: Two ordinary cars touch at a junction or lane merge, a bumper and glass scatter, hazards on | no entry
- shared | crash: Truck sheds part of its load across the other carriageway | no entry
- shared | crash: Aftermath scenes | no entry
- new-york | crash: taxi clips a hydrant and water jets up | no entry
- swiss-alps | crash: car slides into a snowbank | data entry `powder-slide`, no media slot
- norway | crash: car slides into a snowbank | no entry
- tokyo | crash: drift car taps the wall in a car park | no entry
- miami | crash: speedboat runs aground on a sandbar | no entry
- new-york | crash: villain vehicle rolls two streets away during the chase | no entry
<!-- not-built:end -->

## 7. Worker report (checks)

Works: nine validators, 6.4 s and 44 MB in total, measured here on main. `final_run.sh --rehearsal` ran complete: Swift core 32 of 32 and app logic 18 of 18 tests pass (Swift 6.4.4, Linux), Python tests and four of six check scripts pass, 31 s without first build. The once-only refusal and the result file were exercised in rehearsal only; the real final run has not been made.

Wrong or never checked: the tiny end-to-end render fails on main because of the `check_track` bug above, so the render item of `final_run.sh` has never been seen to pass. `final_run.sh` has not run on macOS (written for bash 3.2, untested). Event matching by words is a heuristic. The brand list is a fixed word list and cannot know every name. The personal-data check knows only names from the git history unless `P992_PRIVATE_WORDS` is set. README, INSTALL and REMOVE are written from the scripts; no step has been observed on a Mac, and the macOS-created files in REMOVE.md are a guess marked OPEN.
