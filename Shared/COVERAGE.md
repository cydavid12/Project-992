# Coverage of the original brief
Audit of `main` at c8fe8c7, 2026-12-24. No code was changed and nothing was run. "Line" is the line in the user's brief (not stored here). Picture names refer to coordinator scratch files, not files in git.
**Counting rule:** DONE = code plus a check or a picture; BUILT = code, unproven; PARTIAL = some code or data; MISSING = nothing usable; CONFLICT = see the list below. Rows with only location data are PARTIAL. DONE for app logic means its Linux unit test; no Mac file has ever been compiled.
**Totals: 253 rows: DONE 32, BUILT 51, PARTIAL 111, MISSING 47, CONFLICT 12.**

Three facts that change the plan:
- No `scene.py` exists for any place, Tokyo included, so the render pipeline has nothing to render yet. The four cloud locations have not pushed a branch (`git ls-remote` shows only `main`).
- `World/LIFE_API.md` and `TRAFFIC_API.md` describe performers, creatures, trains, boats and two-wheelers whose files (`creatures.py`, `traffic_small.py`) are not in the repository. Location workers must not rely on them. `calendar_light.json` was absent too; a worker's uncommitted copy appeared during the audit.
- The core, Mac-reaction and event work started at 20:18 is not visible in `main`; re-check EVT and MAC rows when it lands.

## 1. Requirements
### Car
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|CAR01|GT3 RS 992 with accurate proportions and full Weissach parts|67|DONE|Vehicle/body.py, aero*.py; STATE: datum exact; finals2 pictures||
|CAR02|Frozen silver paint, faint icy blue, fine flake, no sparkle|219|DONE|materials.Paint; finals2/rear34 viewed||
|CAR03|Exposed carbon weave without moire|220|DONE|materials.Carbon; STATE review of look/final||
|CAR04|Satin black wheels, black calipers readable in shadow|221|DONE|wheels_rim/brake.py; finals2||
|CAR05|Black GT3 RS side graphics, never mirrored|213|DONE|details.side_graphics; finals2||
|CAR06|Dark tinted glass with second inner reflection|223|DONE|materials._glass; finals2||
|CAR07|Rear plate: only one centred silver text, original wording|67|CONFLICT|PLATE_TEXT is RXK 723 by later user choice|see list|
|CAR08|White plate lamp, letters never self-lit|224|BUILT|lights.build_plate, set_state(plate=)||
|CAR09|Hollow exhaust outlets with depth and restrained rims|211|DONE|details.exhaust; STATE 19:51 rear pass accepted||
|CAR10|Four hubs, steering pivots, spins; calipers stay outside spin|230|BUILT|wheels.build: P992_Hub_*, P992_Spin_*||
|CAR11|Upper wing blade on real hinge with plausible motion|213|PARTIAL|aero_wing hinge exists; Motion has no wing channel|P1: export wing angle, drive P992_WingHinge gently|
|CAR12|Articulated wipers that sweep in rain and snow|96|PARTIAL|details_wiper pivots; nothing animates them|P2: loop-periodic wiper channel and sweep|
|CAR13|Helmeted, gloved driver seated naturally, hands on wheel|232|BUILT|interior_driver.py; barely seen in finals||
|CAR14|Hands and head react slightly to steering|232|PARTIAL|Motion/apply keys the wheel; head not driven|P2: small head and torso offsets|
|CAR15|Separate running, brake, high-stop, indicator and plate lamps|232|DONE|lights.set_state; Motion/apply._lamps; Tokyo stills||
|CAR16|Reusable exported model, pivot map, masks, source record|234|PARTIAL|code builds car; no export or pivot map file|P12: write pivot map and car source record|

### Paint and weather on the car
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|WET01|Rain film, beads and streams follow panels, avoid plate|259|DONE|Effects/beads, streams, car_wet; tokyo hero2. Beads look soft||
|WET02|Wheel spray and mist, zero when stopped|259|BUILT|Effects/spray.py; loop check||
|WET03|Snow gathers at arches, bumper and sheltered recesses|442|PARTIAL|materials set_residue(snow) generic; swiss snow_state.py is data|P2: arch and bumper masks with 3D clumps; view it|
|WET04|Snow melts to slush, drops, then dry streaks|303|PARTIAL|snow_state.py formulas only; no melt look|P2: melt stages that can be rendered per clip|
|WET05|Dust settles low and behind tyres, runs in rain|304|PARTIAL|dirt mask in materials_nodes, never rendered|P2: dust preset, rain-run streaks|
|WET06|One UV layout for snow and dirt masks everywhere|226|PARTIAL|object-space masks, no shared UV|P2: document the mask as the shared layout|
|WET07|Condensing exhaust in cold air|71|BUILT|Effects/exhaust.py; used by tokyo weather_fx||
|WET08|Heat shimmer only above exhaust and hot far road|261|MISSING|only a data key in Dubai generate_pack.py|P2: cheap refractive card or app ripple layer|
|WET09|No water droplets on the viewer side of the screen|133|DONE|no such layer; Tokyo stills||

### Motion and camera
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|MOT01|Distance-driven lane path, fixed 120 Hz simulation|320|BUILT|Motion/path.py, track.py; check.py exits 0||
|MOT02|Wheel spin from distance and loaded radius, no wrong direction|338|BUILT|track.spin, render_plan||
|MOT03|Damped pitch, roll, heave; joints hit axles in order|339|BUILT|track.spring, spec joints||
|MOT04|Seven gears, shift thresholds, hold time, torque dip|341|BUILT|constants.json gearbox; track.engine||
|MOT05|Speed limited by curve, wetness, jerk and stopping distance|332|BUILT|speed.py; surfaces table||
|MOT06|Pace varies by hour of day|322|PARTIAL|constants.pace exists; one clip per place fixes its mood|P1: pick mood per slot; optional second-pace clip|
|MOT07|Red light: approach, settle, 3-12 s hold, smooth release|334|BUILT|spec stops; tokyo 5 s hold||
|MOT08|Varied waits; not the same stop each cycle|334|CONFLICT|same loop repeats each minute; see list|see list|
|MOT09|Lane changes with early indicator, cancelled afterwards|340|PARTIAL|track indicators; no route draws a lane change|P8: draw one where lanes allow|
|MOT10|Chase view: car 22-35% wide, about 29%, tyres 80-86%|346|DONE|constants camera; check.py; Tokyo stills||
|MOT11|No zoom, shake, roll or camera cuts; gentle float|348|BUILT|track camera channels||
|MOT12|Keeps car and horizon in every display crop|69|BUILT|Framing.swift; testCrossFaderPowerAndFraming||
|MOT13|Sharp car and strong directional blur on passing world|71|DONE|apply motion blur; motion/look.png||
|MOT14|Shutter 144-216 degrees at 30 fps|245|CONFLICT|Motion shutter 1.0 frame; settings.json says 0.5|see list|
|MOT15|Startup: black, tail bar, engine, idle, pull away|263|MISSING|Uniform exposure exists but is never changed; clip absent|P7: app fade and tail-lit still, start sound, join|
|MOT16|Wake: resync first, subtle light cue|73|PARTIAL|ShowDirector.restart; no light cue|P7: drive exposure uniform|
|MOT17|Tiny idle shake on the car only|232|MISSING|track.py Texture depends on distance, so nothing moves when stopped|P1: sub-millimetre body shake at idle|

### Shared rules for all ten locations
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|LOC01|All ten routes deliver a finished, renderable scene|384|MISSING|no scene.py anywhere on main; no loc/* branch on origin yet|P8: one scene.py per place|
|LOC02|Several connected districts plus an alternate path each|384|CONFLICT|route.json for 7 places; footage is one lap|see list|
|LOC03|Three depth bands of detail with real parallax|290|PARTIAL|Tokyo set, World LOD tools|P8: apply in every scene|
|LOC04|Clear sky corridor above the wing for landmarks|290|PARTIAL|veg view_corridors, skyline keep_clear|P8: use and check in stills|
|LOC05|No repeated establishing view, no back-to-back landmark|183|PARTIAL|PlaybackPlanner order; one loop per place|P1: variants and patches add variety|
|LOC06|No reversed footage, stretched stills or sliding photos|126|DONE|pipeline renders 3D frames only||

### Nocturne
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|NOC01|Dark granite port city, split-spire courthouse, elevated freight ring|396|PARTIAL|buildings_styles granite_block, courthouse, station, clock_tower; no scene|P10: scene.py; view these styles|
|NOC02|Brick hall and viaduct, embankment, harbour suspension bridge|398|PARTIAL|route.json 18 segments; road_bridge suspension unviewed|P10: choose one lap showing viaduct and clock tower|
|NOC03|Rain 40, overcast 30, broken 20, storm 10; cloud lightning|400|PARTIAL|Catalog weights; sky.lightning_schedule; no footage|P10: rain-night loop plus lightning patch|
|NOC04|Searchlight sweep or freight train with moving reflections|402|MISSING|no train or searchlight in World|P10: both as patches, needs P3 train|
|NOC05|Armoured rider crosses viaduct, hidden behind freight cars|402|MISSING|LIFE_API lists armored_rider; no creatures.py|P10: patch using P3 rider|
|NOC06|Rail rattle, water, ship horn|404|PARTIAL|amb_city bed only|P7: three one-shots|
|NOC07|Riveted steel turns to dark rock toward Norway|404|PARTIAL|tunnel.LOCATIONS nocturne is plain concrete|P4: themed lining|
|NOC08|Viaduct light strips move with the road; seamless exit|406|MISSING|nothing rendered|P10: verify in seam pair|

### Norway
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|NOR01|Lofoten-like fjord, red cabins, warm lamps, big sky|410|PARTIAL|terrain.fjord viewed, style rorbu; no scene|P8: build on loc/norway|
|NOR02|Granite road, low bridges, village, waterfall, bore|412|PARTIAL|route.json 12 segments; waterfall unrendered|P8: choose lap; render waterfall|
|NOR03|Clear 35, cloud 30, drizzle 20, snow 15; slow aurora|414|PARTIAL|Catalog; sky_blender._aurora viewed|P8: clear aurora loop first|
|NOR04|Fishing boat wake or ferry lamp behind rock|416|MISSING|boats documented, traffic_small.py absent|P8: needs P3 boats|
|NOR05|Two distant whales, breath plumes and rings|416|MISSING|API text only|P8: needs P3 whales|
|NOR06|Bridge gusts, surf in coves, tunnel fans|418|PARTIAL|amb_nature, wind|P7: surf and fan layers|
|NOR07|Reflectors tighten, granite becomes basalt|418|PARTIAL|rock lining; fixed reflectors|P4: spacing and rock theme|
|NOR08|Aurora only in darkness; lamps really reflect in water|420|PARTIAL|sky aurora gate; water built|P8: check in still|

### Iceland
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|ICE01|Black lava, moss, wet sand, glacier, lone farm lights|424|PARTIAL|terrain.lava_coast viewed; styles farmhouse, barn|P8: build on loc/iceland|
|ICE02|Basalt mouth, truss bridge, shore, farm, falls, pass|426|PARTIAL|route.json 12 segments; truss, basalt unviewed|P8: choose lap|
|ICE03|Broken 35, mist 30, windy rain 25, snow 10; steam|428|PARTIAL|Catalog; lighting.json; Effects/plume|P8: steam plume in wind|
|ICE04|Seabirds along shore or wind-lifted waterfall|430|PARTIAL|events.json data only; no birds|P8: needs P3 birds|
|ICE05|Faint distant fissure glow under cloud|430|PARTIAL|events.json data only|P8: glow patch at low light|
|ICE06|Crosswinds, bridge seams, low waterfall|432|PARTIAL|audio.json cues; amb_nature|P7: add waterfall|
|ICE07|Volcanic rock turns to pale concrete, snow markers|432|PARTIAL|one lining per tunnel|P4: lining blend|
|ICE08|Steam, birds, mist share wind; frost carries on|434|MISSING|no scene or frost state|P8: one Wind object, frost residue|

### Swiss Alps
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|ALP01|Pass, village, reservoir, cable cars, snow texture below clipping|438|PARTIAL|terrain.mountains viewed, chalets, clock tower viewed|P8: build on loc/swiss-alps|
|ALP02|Gallery, switchbacks, reservoir, covered bridge, saddle, tunnel|440|PARTIAL|route.json 11 segments; validate.py|P8: choose lap with hairpin|
|ALP03|Sun 35, snow 30, cloud 25, fog 10; tracks refill|442|PARTIAL|Catalog; snow_state.TrackRefill|P8: snowy loop first|
|ALP04|Gondola overhead or two hikers by trail|444|PARTIAL|events.json; plan_hikers; pack_gen gondola data|P8: model and render|
|ALP05|Distant powder slide with delayed rumble|444|PARTIAL|events.json data only|P8: patch plus sound cue|
|ALP06|Snow crunch, cowbells, hollow gallery echo|446|PARTIAL|audio.json cues only|P7: three sounds|
|ALP07|Snow stops in tunnel, stays on body into limestone|446|PARTIAL|snow_state tunnel preset; no visuals|P8: snow on departure clip|
|ALP08|Rear tyres track hairpin; seams felt axle by axle|448|PARTIAL|Motion supports both; no scene|P8: verify in render|

### Amalfi
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|AMA01|Limestone, stacked pastel villas, lemons, bougainvillea, turquoise sea|452|PARTIAL|amalfi style, vegetation viewed; cliff coast unrendered|P9: scene.py|
|AMA02|Sea bend, compact village, arched bridge, cloudy ravine|454|PARTIAL|route.json 14 segments|P9: choose lap|
|AMA03|Sun 55, haze 25, rain 15, low cloud 5; damp arches|456|PARTIAL|Catalog weights|P9: sun loop first|
|AMA04|Ferry with white wake or scooters turning off|458|MISSING|no ferry or scooter generator|P9: needs P3|
|AMA05|Three sailboats round headland, wind-consistent|458|MISSING|no sailboat|P9: needs P3|
|AMA06|Village echo, sea wind, gulls, boat engines|460|PARTIAL|amb_coast|P7: gulls and boat one-shots|
|AMA07|Deeper arches, then natural rock into Elysium|460|PARTIAL|rock lining, Stone portal|P4: natural mouth|
|AMA08|Same residue dries through first bends; keeps lane by buses|462|MISSING|no scene|P9: use the snow residue in arrival clip|

### Elysium
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|ELY01|Floating peaks over cloud sea; real light, shadow, undersides|466|PARTIAL|terrain floating_rock unrendered; no scene|P10: scene.py; hero still early|
|ELY02|Root cavern, cedar forest, stone span, meadow, pale passage|468|PARTIAL|elysium_route_author.py; no route.json|P10: generate route; choose lap|
|ELY03|High sun 40, broken 30, mist 20, shower 10; lichen nights|470|PARTIAL|Catalog; lichen in terrain_mat|P10: high-sun loop|
|ELY04|Bird flock or moving sun shaft on falls|472|MISSING|no birds; no shaft|P10: needs P3 birds|
|ELY05|Giant ribbed glider banks once, shadow on cloud|472|MISSING|API text only|P10: needs P3 glider|
|ELY06|Canopy wind, falls, low wingbeat|474|PARTIAL|amb_nature|P7: falls and wingbeat|
|ELY07|Stone turns to concrete, humid haze to Miami|474|PARTIAL|concrete hood lining|P4: lining blend|
|ELY08|Believable depth; bridge meets rock at both ends|476|MISSING|nothing rendered|P10: verify in still|

### Miami
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|MIA01|Bay causeway, palms, Art Deco, white sun, towers|480|PARTIAL|deco_hotel, condo and palms viewed; no scene|P9: scene.py|
|MIA02|Bay crossing, deco boulevard, canal road, port tunnel|482|PARTIAL|route.json 13 segments|P9: choose lap|
|MIA03|Clear 40, broken 30, shower 25, storm 5; fast sheen|484|PARTIAL|Catalog; wet_road|P9: clear or after-shower loop|
|MIA04|Speedboat under bridge or convertible alongside|486|MISSING|no speedboat, no open car|P9: needs P3|
|MIA05|Faint rainbow after shower, hidden by buildings|486|PARTIAL|sky.rainbow state; not seen|P9: sky patch|
|MIA06|Expansion joints, motorboats, palms, port|488|PARTIAL|amb_coast exists; app maps Miami to city bed|P7: coast bed and joint ticks|
|MIA07|White waterproof strips, warm ventilation chamber|488|PARTIAL|strip_cool lining|P4: chamber detail|
|MIA08|Palm shadows sweep car; road dries gradually|490|MISSING|no scene; drying needs more clips|P9: shadows in loop; two wetness bands|

### Dubai
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|DUB01|Desert to glass city, tapering supertall at true scale|494|PARTIAL|terrain.dunes, glass_tower viewed; super_tower|P8: build on loc/dubai|
|DUB02|Desert highway, tower corridor, marina, flyovers, tunnel|496|PARTIAL|alignment.py, generate_pack.py; no route.json committed|P8: choose lap with growing skyline|
|DUB03|Dry 50, haze 25, dust 20, rain 5; sand ribbons|498|PARTIAL|Catalog; no blowing-sand effect|P8: sand ribbons on asphalt|
|DUB04|Metro on viaduct or aircraft over skyline|500|MISSING|metro not modelled; no aircraft|P8: needs P3|
|DUB05|Two different exotics align beside the car, then leave|500|PARTIAL|exotic_mid, exotic_gt stand-ins; flow.companions|P8: branch or patch|
|DUB06|Dry wind, rail hum, tower echoes|502|PARTIAL|amb_city, wind|P7: rail hum|
|DUB07|Brushed panels become riveted ducts, cooler lamps|502|PARTIAL|tiled lining|P4: themed lining|
|DUB08|Dust trace reaches New York; reflections follow towers|504|MISSING|no scene|P8: dust residue in departure|

### New York
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|NYC01|River skyline, cable bridge, avenues, water towers, theatre lights|508|PARTIAL|tenement, prewar, deco_tower, water_tower viewed|P9: scene.py; bright signs without brands|
|NYC02|Bridge approach, signal avenue, warehouse side, riverside tunnel|510|PARTIAL|ny_route.py, research; no route.json|P9: choose avenue lap with red light|
|NYC03|Dry 30, recent rain 30, rain 25, mist or snow 15|512|PARTIAL|Catalog has snow only, no mist outside winter|P6: add mist option by season|
|NYC04|Crossing cab or small helicopter past rooftops|514|PARTIAL|taxi_yellow; no helicopter|P9: cab crossing in loop, needs P3 helicopter|
|NYC05|Two original aerial performers cross on anchored lines|514|MISSING|API text only|P9: patch, needs P3 figure rig|
|NYC06|Grates, steam, far sirens, sidewalk murmur|516|PARTIAL|amb_city|P7: siren and grate one-shots|
|NYC07|Tiled tunnel; hidden change to left-hand traffic|516|BUILT|newyork tiled lining; single-lane dark join||
|NYC08|Red light reflects, cross traffic clears, 20:00 lands here|518|PARTIAL|testEveryMinuteAndBoundary; no scene|P9: verify in render|

### Tokyo
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|TOK01|Rain-polished district, small warm shops, correct short signs|522|DONE|hero2.png and look.png viewed; gen_signs.py||
|TOK02|Elevated road, compact district, canal, ribbons, tunnel|524|PARTIAL|loop.py is district, rail bridge, tunnel; no expressway or canal|P11: second loop later: expressway or canal|
|TOK03|Light rain 35, heavy 20, wet 30, dry 15|528|PARTIAL|Catalog; loop fixed at rain|P11: wet-no-rain variant is cheapest|
|TOK04|Parallel train or umbrella group crossing|530|BUILT|loop.py train, people(), umbrellas in hero2||
|TOK05|Synchronised lit boats under canal bridges|530|PARTIAL|events.json data only|P11: needs canal view|
|TOK06|Panned rail joints; rain softens under deck|532|PARTIAL|evt_train_pass.wav is never triggered|P7: cue from clip data|
|TOK07|Exit to right-hand traffic on separated roadway|532|PARTIAL|loop.tunnel, ROAD_API join; departure not rendered|P11: scene.py departure clip|
|TOK08|Steady car at signal; midnight closes without restart|534|PARTIAL|closure check nearly exact; no moving clip yet|P11: finish test, watch it|
|TOK09|26 s signature: stop, train, green, tunnel, midnight arches|526|PARTIAL|signature.json data; not rendered as one shot|P11: order loop events to match before departure|
|TOK10|Dry variant of the signature approach|526|MISSING|rain only|P11: optional dry loop|

### Tunnels
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|TUN01|Physical tunnel on all ten links|92|PARTIAL|tunnel.py lining, portal, 12 s halves; ten clip pairs unbuilt|P8: departure and arrival in every scene.py|
|TUN02|Shared dark section matches speed, lane, camera, exposure|92|BUILT|ROAD_API join; Motion tunnel spec; check_join||
|TUN03|Cuts at the dark join, last 24 s of slot|179|DONE|testScheduledChangeIsGaplessAndCutsAtEveryJoin||
|TUN04|Next place revealed on the boundary|179|BUILT|RouteSchedule.tunnel; 6 s inside after boundary by later decision||
|TUN05|Destination signs inside the world|92|MISSING|tunnel.py: no signs are generated|P4: plain-text approach signs|
|TUN06|Lining gradually takes on next place character|92|PARTIAL|LOCATIONS gives one style per place|P4: blend last 60 m before dark|
|TUN07|Thick mouth, markings, reflectors, drains, fans|292|PARTIAL|headwall, concrete viewed; hood, fans, drains not|P4: view and fix|
|TUN08|Lamp pools sweep across car in order|262|PARTIAL|lamp positions exist; no car clip|P4: one short test|
|TUN09|Occasional supercar near tunnel|92|MISSING|none|P8: add in departure where lanes allow|
|TUN10|Rain stops at roof; wet tyre spray enters|305|BUILT|rain shelter; tokyo Shelter class||

### Events
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|EVT01|Secondary event each 1-3 minutes, seeded with jitter|98|PARTIAL|fixed in 60 s loop; core has no event type|P6: event selector, patch and branch clips|
|EVT02|Rare chance per place, once per visit, 12 min gap|388|MISSING|no code in Sources (worker started 20:18)|P6: add rarity, cooldown, exclusion|
|EVT03|Check hour, season, weather, visibility before event|390|MISSING|data only in events.json|P6: eligibility filter|
|EVT04|Alternate ordinary events; never same twice running|388|MISSING|none|P6: history-aware choice|
|EVT05|Skip missed events after sleep; keep joins clear|390|MISSING|none|P6: rules plus tests|
|EVT06|Patch clips: re-rendered rectangle locked to loop frame|98|MISSING|EVENTS.md text only|P1: border render, manifest type, compositor draw in P7|
|EVT07|Full randomised catalogue, about 65 events|98|MISSING|EVENTS.md list; none rendered|P8: 6-8 per place, second pass|
|EVT08|Original supercars pass or fall behind|94|PARTIAL|two generic exotics|P3: four designs plus classic|
|EVT09|Original characters only, no copied costumes|98|DONE|EVENTS.md, LIFE_API rule||

### Calendar, seasons, climate
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|CAL01|Weather weights per place, impossible states removed|296|DONE|Catalog; planner weights; season.weather_weights||
|CAL02|Weather regime held 12-28 min, blended 45-120 s|296|CONFLICT|planner draws once per 144 min; season.pick_weather unused|see list|
|CAL03|Day length and light follow date, Mac hours kept|100|PARTIAL|Daylight.swift chooses band; sky.py; one light per place|P1: extra light bands as optional loops|
|CAL04|Continuous light change inside each slot|134|CONFLICT|one baked loop per slot|see list|
|CAL05|Seasonal snow, blossom, autumn leaves|100|PARTIAL|season.py, vegetation states; no footage|P5: cheap patch or optional loop|
|CAL06|Holiday, Halloween, festival decorations|312|PARTIAL|calendar_rules.json 33 cues; no props modelled|P5: prop set; patches by date|
|CAL07|New Year's fireworks, meteor showers|100|PARTIAL|fireworks_schedule, meteor_schedule; no drawing|P7: live sky layer behind sky mask|
|CAL08|Optional birthday effect, date typed locally|312|PARTIAL|UserPreferences.birthday; no menu, no effect|P7: date field and one small cue|
|CAL09|Persistent wetness, dirt, dust, snow, temperature, drying|308|MISSING|Checkpoint has none|P6: small state, choose nearest rendered band|
|CAL10|Weather evolves with real time during sleep|308|MISSING|none|P6: elapsed-time update|
|CAL11|Snow from Alps carries into Amalfi, then melts|303|MISSING|no clips or state|P9: snowy arrival, damp and dry Amalfi variants|
|CAL12|Wind agrees across plants, spray, smoke, snow, waves|292|PARTIAL|vegetation Wind, FXState wind, Water separate|P5: one helper feeding all three|
|CAL13|Puddles in low points, tyre tracks dry first|292|PARTIAL|wet_road, water.wetness; too uniform (STATE 18:43)|P4: dry tracks, patches|
|CAL14|Snow plough edges with height; dust by barriers|292|PARTIAL|add_snow; STATE: snow has no height; unrendered|P4: raised banks|
|CAL15|Lightning lifts far clouds, no strobe|262|PARTIAL|sky.lightning_envelope; not in a scene|P10: one test in Nocturne|

### Traffic and people
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|TRA01|Varied ordinary cars, taxis, vans, buses, trucks, plough|342|BUILT|traffic_cars/large.py; life/cars.png viewed||
|TRA02|Scooters, bicycles, boats, trams, trains, metro|98|MISSING|TRAFFIC_API lists them; traffic_small.py absent|P3: build; merge Tokyo rail.py ideas|
|TRA03|Aircraft, helicopter, gondola, birds, whales, animals|98|MISSING|creatures.py absent|P3: build shared pieces|
|TRA04|Lane and headway planning, no overlaps, looped|342|BUILT|traffic_flow.stream, oncoming, check||
|TRA05|Signals, cross traffic and crossings share one clock|94|BUILT|tokyo loop.signals, vehicles assert green||
|TRA06|Pedestrians: locked feet, seasonal clothes, umbrellas, clear in time|342|BUILT|people*.py; life/look.png, hero2||
|TRA07|Traffic density follows hour, weekday, season|94|PARTIAL|MIXES by place; loop is fixed|P3: density input; variants only where re-rendered|
|TRA08|Real named exotics if properly licensed|94|CONFLICT|TRAFFIC_API: no licensed models|see list|
|TRA09|Correct side of road and markings per country|524|PARTIAL|trafficSide, marking styles; only Tokyo viewed|P8: check in each scene|

### Sound
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|SND01|Flat-six from layered idle, low, mid, high|269|BUILT|Audio/synth.py; cache/audio; testSound||
|SND02|Pitch follows gear and rpm; shift dip and blip|269|BUILT|SoundDirector; pack_run.sound_track||
|SND03|Independent engine, weather, ambience buses plus master|146|BUILT|MixTargets.bus; MenuView sliders||
|SND04|Muted at first run, soft first unmute, no clicks|280|BUILT|UserPreferences.muted; beginQuietly||
|SND05|Tunnel echo builds in half a second, fades at mouth|276|BUILT|Convolver.swift, ir_tunnel, enclosure||
|SND06|Road hiss changes on wet; silent at stop|274|BUILT|SoundDirector road gains||
|SND07|Startup sound on launch|269|PARTIAL|engine_startup.wav never triggered|P7: trigger with startup cue|
|SND08|Cooling ticks after a hard run|269|BUILT|evt_heat_ticks trigger||
|SND09|Passing vehicles and trains panned in place|275|MISSING|no positional cues in clips|P7: cue list per clip, needs P1 export|
|SND10|Distinct ambience for each place|404|PARTIAL|three beds for ten places|P7: about 25 short original one-shots|
|SND11|Peaks below about -2 dB true peak|280|BUILT|MixerCore; synth.py; testSound||
|SND12|One stereo master, never doubled by second display|280|BUILT|single SoundOutput in AppModel||

### App and menu
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|APP01|Native 992 menu bar item, no Dock icon|356|BUILT|App.swift MenuBarExtra; LSUIElement||
|APP02|Place, condition, time; hand sign when manual|360|BUILT|MenuView.main||
|APP03|Previous, pause, next; exact freeze; clicks coalesced|361|DONE|testPauseHoldsOneFrame..., testController (logic)||
|APP04|Volume and one-click mute remembering level|362|BUILT|MenuView; toggleMute||
|APP05|Follow Mac time clears manual locks|363|DONE|follow(clock:), requests; testManualChangeUsesTheTunnel...||
|APP06|Location and weather pickers with Automatic|366|BUILT|SettingsView||
|APP07|Pending change shown; unavailable weather explained|306|PARTIAL|pending place only; picker hides unavailable weather|P7: show closest choice note|
|APP08|Quality choice, lower power, second display, real 60 fps only|368|PARTIAL|no quality picker; others present|P7: add Quality or remove from scope|
|APP09|Behaviour: reactions, calendar, birthday, quiet, login off|368|PARTIAL|only login and quiet mode in menu|P7: three toggles and date|
|APP10|Liquid Glass with fallback; Reduce Transparency, Reduce Motion|144|PARTIAL|system window style; Reduce Motion stops menu fade and live rain|P7: check on Mac; honour in picture cues|
|APP11|VoiceOver labels, Tab, Escape, text size, localisation|368|PARTIAL|labels, onExitCommand; fixed 316 pt; no strings file|P7: English strings table; large text check|
|APP12|Reversible preview before desktop presentation|116|MISSING|app opens straight on desktop|P7: first-launch preview window with Enable|
|APP13|Broken scene skipped, last frame held, note in menu|378|DONE|testDamagedFilesAreReplacedAndAnEmptyLibraryIsQuiet||
|APP14|Manual place keeps Mac-local daylight|366|PARTIAL|planner uses local band; one light rendered|P1: night and day fallback per place|

### Mac reactions
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|MAC01|Plugging in gives gentle acceleration on open road|147|MISSING|SystemSignals reads power; nothing reacts|P6: spirited branch clip|
|MAC02|Never accelerates against a red light|147|MISSING|depends on branch clips|P6: allow only from open-road frame|
|MAC03|Unplugged or below 20%: calm, fewer extras|147|PARTIAL|PowerPolicy flags calmDriving, secondaryEvents have no user|P6: connect flags to selector|
|MAC04|Focus mode makes it quieter when allowed|149|PARTIAL|manual quiet toggle only|P7: manual toggle is the allowed fallback; label it|
|MAC05|Optional subtle music reaction via public interface|149|MISSING|none|P7: off by default; likely OPEN on Mac|
|MAC06|Heat trims live extras first, keeps clarity|376|PARTIAL|PowerPolicy density; reflectionDivisor unused|P7: remove or use divisor|

### Power, wake and clock
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|PWR01|Ten 144-minute slots, midnight, clock change, zone jumps|77|DONE|ScheduleTests: every minute, DST, ClockMonitor||
|PWR02|Sleep saves once, stops sound and decoding|376|BUILT|AppModel.willSleep||
|PWR03|Wake returns to right place, no replay|148|DONE|testSleepComesBackFromTheDesktopAtTheRightPlace||
|PWR04|Pauses decoding while desktops hidden|148|BUILT|VisibilityGate, occlusionState||
|PWR05|Preloads only next clip; frees memory under pressure|376|BUILT|preloadSuccessor, flushCache||
|PWR06|Manual skip through neutral tunnel, then return|183|DONE|testManualPlaceAndTransit; fades if clip missing||
|PWR07|Same seed reproducible; separate random streams|181|DONE|testDeterministicAndSeeded; StableRandom||

### Displays and desktop
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|DSP01|Click-through window behind Finder icons, every Space|118|BUILT|WallpaperWindow; never compiled||
|DSP02|Mission Control, Stage Manager, full screen, lock screen safe|118|BUILT|collectionBehavior; needs Mac check||
|DSP03|Quit restores normal desktop at once|118|BUILT|AppModel.stop closes windows||
|DSP04|Same timeline on second display, late join, unplug|372|BUILT|rebuildWindows, one player set||
|DSP05|Never stretched; safe crop for each shape|372|DONE|Framing; HostTests framing||
|DSP06|Steady 30 fps at 2560 x 1664|63|PARTIAL|settings.json, pipeline; no real clip or Mac|P13: time and measure on Mac|
|DSP07|4K output path for external display|63|PARTIAL|sampleSharp upscaling; source stays 2560 wide|P7: report source and output size in Display|
|DSP08|True 60 fps only from matching frames|63|CONFLICT|30 fps source, half interpolated|see list|
|DSP09|10-bit HEVC, one-second keys, no banding, tagged colour|248|BUILT|pack_encode, dither in Compositor.metal||
|DSP10|Live rain hidden behind geometry and car|133|BUILT|farRain with depth and mask; used only if not baked||
|DSP11|Live snow, mist, dust and distant extras|133|MISSING|only farRain exists|P7: small Metal layers|

### Storage and production
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|STO01|Hard 100 GB ceiling, reservation before each batch|61|BUILT|storage_ledger.CAP_BYTES, reserve||
|STO02|Resumes after interruption, no repeated frames|117|BUILT|pack_run; self-test log stops at frame 500 of 816||
|STO03|Checks and safely imports finished packs|117|DONE|testImport; test_pack_common||
|STO04|Manifest, version, checksums, path safety, damaged pack rejected|168|DONE|StorageTests rejections; Validation.swift||
|STO05|Segment records full pose, lane, grade, surface, acoustics|158|PARTIAL|schema 2 dropped these; route.json holds some|P1: add optional entry/exit block|
|STO06|Side depth and mask files within size budget|249|BUILT|CompositeLayers; pack pipeline||
|STO07|About 167 min distinct footage ceiling, varied segments|130|CONFLICT|plan is about 10 min of loops plus clips|see list|
|STO08|Never claim unique minutes; report repeat interval|197|MISSING|no metric tool|P12: small manifest report|
|STO09|Author, licence, checksum, changes for every asset|140|PARTIAL|assets_sources, terrain, sky, veg, tokyo sources|P12: merge into one credits file, include sound|
|STO10|Only free, allowed or original assets|140|DONE|fetchers verify CC0 checksums; own geometry||

### Install and removal
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|INS01|One command checks, builds and starts|116|BUILT|MacApp/build.sh --open; uncompiled||
|INS02|One scene-preparation command with estimate|117|BUILT|Tools/setup-mac.sh, render_mac.sh; Linux only||
|INS03|No silent tools, login or wallpaper changes; no tests|116|DONE|build.sh, setup-mac.sh read||
|INS04|Uninstall and exact removal steps for media and settings|565|PARTIAL|build.sh --uninstall keeps scenes|P12: document paths and full removal|
|INS05|README with launch, settings, credits, removal|565|MISSING|no README; only RENDER-ON-MAC.md|P12: write it|
|INS06|Reproducible cloud setup, pinned versions, small fixture|109|PARTIAL|setup-cloud.sh; manifest-minimal; portable test command not documented|P12: one test command|

### Privacy and cost
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|PRV01|Works offline after setup, no accounts or analytics|104|BUILT|no network calls in MacApp/Sources||
|PRV02|No location, calendar, contacts, microphone, screen, accessibility access|100|DONE|SystemSignals; no such keys in Info.plist||
|PRV03|No personal identifiers or private paths in notices|378|BUILT|MenuState notices are plain text||
|PRV04|Zero extra spending|60|DONE|CC0 assets; ad hoc signing; Vault not used||
|PRV05|Project stays private, nothing pushed|112|CONFLICT|repository is public by later user approval|see list|

### Tests and hand-over
|ID|Requirement|Line|Status|Evidence|Work needed|
|---|---|---|---|---|---|
|TST01|Exactly one final run, one record, never repeated|538|MISSING|Tests/Integration is empty|P12: once-only runner with record file|
|TST02|Portable part: clock, links, events, weather, licences, repeats|541|PARTIAL|Swift and Python unit tests cover some|P12: assemble one command|
|TST03|Mac part: ten-minute scripted session with counters|543|MISSING|no scripted session or frame counters|P12: test clock and counters behind a flag|
|TST04|Honest PASS, FAIL, OPEN report with owner|544|MISSING|none|P12: generate from record|
|TST05|Assertions: seams, stopped wheels, plate, scale, duplicate effects|350|PARTIAL|Motion/check.py, Effects/checks.py, render_loop --check|P12: collect them|
|TST06|No tests or previews while building|31|CONFLICT|unit tests and stills already used|see list|
|TST07|Sixteen roles, at most three workers|27|CONFLICT|later user order: full swarm|see list|
|TST08|Cloud, simulated and Mac evidence kept apart|111|DONE|STATE, RENDER-ON-MAC state this||
|TST09|Real Mac build, frame time, power, desktop behaviour proven|62|MISSING|nothing has run on a Mac|P13: needs the user Mac|

## 2. Conflicts and the closest achievable version
|Rows|Brief asks|Blocked by|Closest version|
|---|---|---|---|
|CAR07|The original plate text|User chose RXK 723 later|Keep RXK 723. Resolved.|
|MOT08|Different waits at lights|One 60 s loop|Stop only in city loops; branch clips skip or lengthen it now and then.|
|MOT13|Half-frame shutter|Every second frame is rendered, with one full 30 fps frame of blur (twice the brief's middle value)|Compare both in the moving test. If blur looks heavy, use 216 degrees and render every frame in fast places (about double time there).|
|LOC02|Several districts and alternates per place|About 60 s per place|One lap with the best landmarks now. Unused route data can become extra loops rendered while idle.|
|CAL02, CAL04|Changing weather and moving light within a slot|Same; weather is baked|Slow app-side grade within a believable range, live rain or mist where depth allows, and later a second loop per place. Join them through a short fade.|
|TRA08|Real named supercars|No permitted free models; public repository|Original designs with the same feeling, never named as real cars.|
|DSP08|Real 60 fps|30 fps source, half of it interpolated|Hide the option (the app already does).|
|STO07|Up to 167 minutes of distinct footage|User wants nights, not weeks, of rendering|About 10 minutes of loops, 4 of tunnels, 5 of branch clips, plus patches. Report this honestly.|
|PRV05|Private, unpushed project|User approved a public repository|Scan before every push; no photos or personal data. The user can make it private at any time.|
|TST06, TST07|No tests or previews; three workers|Later user orders|Keep only the final-run rule: once, at the end.|

**Limits of this Linux machine** (not conflicts with the brief, but nothing here can close them): compiling or running AppKit, AVFoundation and Metal code; frame time on Apple graphics; Finder, Spaces, displays, sleep and power behaviour. These rows can reach BUILT here and DONE only on the Mac.

**Also at risk:** the 8 s per frame estimate is unproven. All 65 events fit only if most are patches; about 10 s of a quarter-frame patch costs roughly as much as 2.5 s of full frames, before the fixed cost of loading each scene. The plug-in acceleration, named characters from films and music reactions also have limits: branch clips must exist first, characters must be original designs, and macOS may offer no permitted music signal.

## 3. Work packages, in priority order
Owners never share a folder. A row listed once under a location package applies to all location packages.

**P1 Clip formats and pipeline.** Owns `Tools/`, `Motion/`, `Shared/schema/`. Needs: none; first. Separate cloud machine: Yes. Patch and branch rendering, light, weather and surface variants, wing and wiper channels, sound cues, optional entry/exit block, shutter fix.
Rows: CAR 11, MOT 06/17, LOC 05, EVT 06, CAL 03, APP 14, STO 05.

**P6 Portable core.** Owns `Sources/`, `Tests/P992CoreTests/`. Needs: agree on formats with P1. Separate cloud machine: Yes. Event selector, rarity, cooldowns, reactions, weather memory.
Rows: NYC 03, EVT 01/02/03/04/05, CAL 09/10, MAC 01/02/03.

**P3 Shared moving things.** Owns `World/traffic*`, `people*`, `creatures*`. Needs: none. Separate cloud machine: Yes. Supercars, figure rig, trains, boats, two-wheelers, birds, whales, glider, helicopter, gondola.
Rows: EVT 08, TRA 02/03/07.

**P8 Alps, Norway, Iceland, Dubai.** Owns their four folders. Needs: running; events wait for P1, P3. Separate cloud machine: Yes, four machines. First: loop, departure, arrival, still. Second: event clips. Shared LOC, TUN, EVT and TRA rows apply to every location package.
Rows: MOT 09, LOC 01/03/04, NOR 01/02/03/04/05/08, ICE 01/02/03/04/05/08, ALP 01/02/03/04/05/07/08, DUB 01/02/03/04/05/08, TUN 01/09, EVT 07, TRA 09.

**P11 Tokyo.** Owns `Locations/tokyo/`. Needs: P1 for variants. Separate cloud machine: Yes. Turn loop.py into scene.py with departure and arrival; watch the moving test; match signature order.
Rows: TOK 02/03/05/07/08/09/10.

**P9 Amalfi, Miami, New York.** Owns their three folders. Needs: P3; snow look from P2. Separate cloud machine: Yes, three machines. Same two passes. New York first: it is the opening scene of the brief.
Rows: AMA 01/02/03/04/05/08, MIA 01/02/03/04/05/08, NYC 01/02/04/05/08, CAL 11.

**P10 Nocturne, Elysium.** Owns their two folders. Needs: P3. Separate cloud machine: Yes, two machines. Same two passes.
Rows: NOC 01/02/03/04/05/08, ELY 01/02/03/04/05/08, CAL 15.

**P2 Weather on the car.** Owns `Vehicle/`, `Effects/`. Needs: wiper channel from P1. Separate cloud machine: Yes. Snow, melt, dust, wipers, heat shimmer. Body shape stays frozen.
Rows: CAR 12/14, WET 03/04/05/06/08.

**P4 Roads, tunnels, ground, water.** Owns `World/road*`, `tunnel*`, `terrain*`, `water*`. Needs: none. Separate cloud machine: Yes. Destination signs, themed linings, drying road, snow banks, unviewed bridges and falls.
Rows: NOC 07, NOR 07, ICE 07, AMA 07, ELY 07, MIA 07, DUB 07, TUN 05/06/07/08, CAL 13/14.

**P5 Seasons and dressing.** Owns `World/sky*`, `season*`, `calendar*`, `buildings*`, `vegetation*`. Needs: none. Separate cloud machine: Yes. Holiday props, leaves and blossom, shared wind helper, commit calendar_light.json.
Rows: CAL 05/06/12.

**P7 Mac app and sound.** Owns `MacApp/`, `Audio/`. Needs: P1, P6. Separate cloud machine: Portable half only. Startup and wake cues, patch drawing, live layers, settings, preview, place sounds.
Rows: MOT 15/16, NOC 06, NOR 06, ICE 06, ALP 06, AMA 06, ELY 06, MIA 06, DUB 06, NYC 06, TOK 06, CAL 07/08, SND 07/09/10, APP 07/08/09/10/11/12, MAC 04/05/06, DSP 07/11.

**P12 Checks, credits, hand-over.** Owns `Tests/Integration/`, `Tests/tools/`, `Handoff/`, `README.md`. Needs: P1, P6, P7. Separate cloud machine: Yes. Once-only run, repeat report, credits, removal notes.
Rows: CAR 16, STO 08/09, INS 04/05/06, TST 01/02/03/04/05.

**P13 Proof on the Mac.** Owns no source files; writes the run record only. Needs: all, but compile and time a frame NOW. Separate cloud machine: No, user Mac. Compile, time one real frame, then render, install and do the final session.
Rows: DSP 06, TST 09.

## 4. Extra ideas, cheapest first
Cost class: **0** no rendering, app or sound only; **1** small patch, up to a tenth of the frame; **2** larger patch or a few full seconds; **3** full clip.

1. Menu symbol shows the current moon phase on clear nights. **0**
2. Menu line "Next: Norway at 02:24", so the route feels like a journey. **0**
3. A tiny ten-dot route line in the menu with the current place lit. **0**
4. Distant thunder arrives seconds after a flash, by its distance. **0**
5. Church bell or clock-tower strike on the hour, only in places that have one. **0**
6. Tyre tone changes briefly on bridge joints and painted lines. **0**
7. Rain drums lower and softer when the car passes under a bridge. **0**
8. Heating ticks and a last drip after a rainy stop. **0**
9. Very slow warm-to-cool grade across a slot, limited to a few percent. **0**
10. Picture and sound soften together late at night, as an option. **0**
11. Shooting star on clear nights, drawn behind the sky mask. **0**
12. Drifting far mist or snow grains drawn live behind the car mask. **0**
13. One apartment window goes dark while the car waits. **1**
14. A neon sign with one tired tube that flickers, then settles. **1**
15. A cat on a wall turns its head as the car passes. **1**
16. Aircraft navigation lights crossing between towers. **1**
17. Lighthouse or harbour beacon sweeping far away. **1**
18. A shopkeeper pulls down a shutter near midnight. **1**
19. Puddle ripple when a passing bus crosses it. **1**
20. Hot-air balloons far above the Alps or Elysium at sunrise. **1**
21. A lone cyclist's blinking rear lamp on a parallel path. **1**
22. Driver of an oncoming classic car flashes its lamps once. **1**
23. Leaves or blossom petals lifted by the car's wake in season. **2**
24. The driver raises one gloved hand to a passing supercar. **2**
25. A full-moon variant of the Norway water, once a month. **3**
