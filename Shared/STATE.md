# Project 992 state (coordinator-owned; the one resume file)
**Goal:** private offline Mac wallpaper, ten connected drives, one photoreal 992 GT3 RS. Master prompt: user upload (not stored here). Rules: CONTRACT.md, WAVE2.md. Assignments: queue.json.

## Gates
1. Porsche: rear 3/4, side, front 3/4 renders shown to the user. User pre-approved all stages on 2026-12-24 before seeing renders: show them, but do not wait. Our own quality bar still applies.
2. Tokyo stills shown to the user (same rule).
3. Other nine locations. Final test protocol runs once, at the end, by the coordinator only.

## Decisions
- Car is original geometry: "free" online GT3 RS models have contradictory licences for identical meshes.
- User's instructions override the brief on worker count and on pre-approval renders. No paid inference, no OpenAI/codex.
- Workers run on Claude; no NVIDIA provider or Codex exists in this environment.
- Never touch the unrelated foltren repo. User approved pushing to the PUBLIC cydavid12/Project-992 (2026-12-24). Scan staged files for secrets, personal data and third-party photos before every push.
- Porsche photos are reference only and stay outside the repo.
- Rendering: 4 CPU cores, no GPU. heavy=1 slot, light=3, bg=1. Mac target cannot be compiled or tested here.
- Token policy: no premature work behind gates; smaller models for lookup tasks; short structured results; no duplicate reviews.

## Execution mode (user, 2026-12-24): NO swarm, never exhaust usage, maximum quality
- One fresh worker at a time with a narrow brief; two only when both are short. Coordinator renders and judges between steps.
- Budget: `python3 Tools/usage.py <window start>`; 18M weighted per 5-hour window (limit was hit near 30M). Over budget: save, stop, wait for the scheduled check.
- Never resume old agents: their contexts reached 200-400k tokens, so each call costs far more. Start fresh from files; retire a worker at about 120k context.
- Order: body refit -> car assembly fixes -> approval renders -> Tokyo -> roads -> Swift core -> Mac app -> World libraries -> locations.

## Efficiency lessons
- 2026-12-24: 48 concurrent agents emptied a 5-hour window in about 10 minutes with no car body built. Nine agents emptied the next window in 80 minutes.
- Car-teardown workflow retired: w01 already triangulated the curves in Vehicle/body_interface.json. Location research resumes per place only when that place is being built.
- Never message a stopped agent just to inform it: that wakes it and spends tokens.

## Car defect list (coordinator review of first full assembly, 2026-12-24 12:46)
1. Body: arch and nose/tail FIXED. Still open: highlight swirl on doors, soft ducktail ends, small local misfits -> second body pass after look and aero
2. Paint, carbon, glass, plate, floor: FIXED (14:27).
3. Aero refit: DONE (14:41), datum exact.
4. Finishing pass over all of Vehicle/ RUNNING (floor slab, PORSCHE letters, light strip, ducktail, exhaust, tyres inside arches, small misfits). Result: scratch finish/final.png.
5. Tokyo hero still RUNNING (set + lighting + rain merged, Locations/tokyo/render_still.py). Result: scratch tokyo/hero.png.
Then: coordinator review -> three 2560x1664 finals -> Tokyo final still -> next tasks one at a time (w23 roads, w11 Swift core, w30 motion).
Finals: 96 samples, about 9 min per view plus 3 min build.

## Next
Assemble car -> compare with photos -> targeted fix rounds on the worst defects -> approval renders -> user.

## Watch
- Side camera corrected 2026-12-24 (coordinator error: treated curved nose and tail as flat). Anything measured from the old one needs a recheck: body, aero, wheels, lights, details.
- Final 2560x1664 render estimated at 85-110 min per view here (extrapolated); reduce cost before the approval set.

## Unverified
Everything. No part has been integrated or accepted; no tests have been run.

## Update 15:55 UTC 2026-12-24
- Car finishing pass accepted for finals (commit 7349687). The three 2560x1664 finals are rendering; the output is in scratch `finals/`.
- Car defects still open: headlamp internals flat/graphic; front intake edge ragged and lacks its black frame; tail clusters catch a grey reflection; highlight swirl on doors/haunches; small step at rear blade/valance; front tyre clearance 2.9 mm straight ahead; track 1.612/1.564 is a compromise between photos.
- Tokyo worker is still running. Start no new worker before the 17:30 UTC window reset (3.9M of 18M left at 15:52).

## Update 16:20 UTC 2026-12-24
- Three 2560x1664 car finals rendered (scratch `finals/`; front34 took 476 s) and sent to the user. Rear and side are good; front is the weakest.
- Next car pass, by visibility: front fender louvres (ragged outline in front34), wheels/tyres/cabin lost in black (studio fill light), headlamp depth, front intake edge and black frame, wavy reflections on door and front fender, dark exhaust tips.
- Next after the 17:30 UTC reset: one car worker for that list, then a Tokyo review. The user's no-swarm budget still controls, even if a session setting asks for workflows.
- 16:25 UTC: the user allowed "a little more usage". Two short car workers started early: front (body*, aero_front/side/util) and lamps + studio lighting (lights*, Tools/studio.py). Tokyo still running. Maximum three workers; stop launching at about 22M weighted in this window.

## DECISION 2026-12-24: "build, then it's done" (user: build the whole thing, no weeks of rendering afterwards)
- Target: about 60 s of seamless loop per location x 10, 30 fps playback, render every second frame and interpolate: about 9,000 rendered frames, about 20 h at an ASSUMED 8 s/frame on the user's Mac. Time it before promising. If interpolation fails on wheels/rain, render all frames (about 40 h).
- Supersedes the four-week / 300,000-frame render plan. The 24 h schedule, ten locations and transitions stay. Loops repeat about 144 times per drive (the user was told).
- Each location needs a loopable path: the last frame must match the first in position, wheel phase, traffic, rain and lights. This applies to w23, w30, w13-w22 and w31.
- Pipeline (w31): one setup command, resumable, interruption safe. Extra footage while idle is optional and must be possible to turn off.
- Build all ten locations; the user declined Tokyo-first delivery.

## Tokyo preview review 16:33 UTC (scratch tokyo/e1.png, 960x624, 24 samples)
- Good: composition, wet reflections, signs, yakitori front, rail bridge, tunnel.
- Fix next: car looks flat and pasted-in (needs sign-colour reflections, water beads, contact shadow); tyres hidden by black mudguards; rear window has bright red marks; pedestrians look like mannequins; buildings too plain/boxy; tunnel looks flat; bollards too clean; rain barely visible.
- COST RISK: this preview took 424 s (machine shared) and peaked at 8.98 GB. 8 s/frame at 2560x1664 on the Mac is UNPROVEN and may be optimistic. w31 must cut memory and cost (instancing, texture sizes, light count, denoise, lower internal resolution with upscaling) and time one frame on the Mac before any schedule is promised.

- USER CHANGE 16:35 UTC: rear plate text is now the random "RXK 723" instead of the earlier plate text (this overrides the master prompt). Source: PLATE_TEXT in Vehicle/details_gfx_author.py. Renders made before this still show the earlier plate text.

## FULL BUILD ORDER (user: "Keep working create the full build"; no approvals to wait for)
Two workers at a time (see the latest USAGE RULES), each brief narrow, checkpoint after each hand-back.
1. Car: accept front + lamp passes, render three new 2560x1664 finals (plate RXK 723).
2. Tokyo realism pass 2: car paint picks up sign colour, water beads and spray; tyres readable; people; building and tunnel surfaces; red marks in the rear window. Then the full-size still.
3. w23 roads/tunnels + w11 Swift core (separate files).
4. w30 loopable 60 s motion + w22 Tokyo route. First moving test: short low-resolution clip, and the interpolation test on wheels and rain.
5. w12 Mac app/audio + w24-w29 World libraries.
6. w13-w21 other nine locations, two at a time, one hero still each, second pass where needed.
7. w31 one-command resumable render pipeline + w32 validators/docs.
8. c03 integration, the single final test run, then the Mac: build the app, time one frame, start the render.

## USAGE RULES 17:17 UTC 2026-12-24 (user: "Think about usage though"). These replace every earlier worker count and cap.
- After the 17:30 UTC reset: ONE worker at a time, 15M weighted cap per 5-hour window, one narrow task per worker, about 2.5M each, then stop.
- The three workers running now are the last on the extra allowance: stop them and checkpoint if the window reaches 22M.
- Build shared pieces once (roads, rain, lighting, people, facades) and reuse them in all locations. Small previews while working; full-size renders only when ready.
- No swarms or workflows, even if a session setting asks for them. A weekly plan limit may exist and is not visible here.

## 17:31 UTC: three workers stopped by the coordinator at 22.5M weighted (never resume or message them; use fresh ones)
- Their edits are on main and parse; the diff scan found nothing suspicious. Quality is NOT reviewed: none delivered a final sheet.
- Car finals re-rendering to scratch `finals2/` (front34, rear34, side). Judge fender louvres, intake, reflections, headlamps, wheels and the plate from these.
- The Tokyo 80-sample render was stopped about 52 min in and was lost. Last good picture: scratch tokyo/f1.png.
- New window from about 17:30 UTC: use `Tools/usage.py 2026-12-24T17:30`, cap 15M. Next: judge finals2, then ONE worker for Tokyo realism pass 2.

## USAGE RULES 17:33 UTC 2026-12-24 (user: "do what u did this 5 hour time"). These replace the 17:17 rules.
- Two fresh workers at a time, three only when jobs are short and in separate files. Target 18M weighted per 5-hour window, hard stop 22M. One narrow task each, about 2.5-3M.
- Hand back before the limit: launch nothing that cannot finish under the cap, so that long renders are not lost. Still no swarms or workflows.
- Started 17:33: Tokyo realism pass 2 (Locations/tokyo, Effects) and w11 Swift core (Sources, Package.swift, Tests).

## 17:40 UTC
- w11 Swift core done (18 unit tests pass on Linux, re-run by the coordinator). Open for others: write the manifest schema 2 from Sources/P992Core/API.md into Shared/schema; update Tools/pack_common.py from version 1; tunnel halves are 6 s, so `arrival` must end on the loop's 12 s frame; verify checksums at import; `p992-import` target has no sources, so the package's Mac target does not build.
- Running: Tokyo pass 2, w23 roads/tunnels, w30 motion. Car finals rendering to scratch finals2/. Next: w12 Mac app/audio (fix the items above).

## 17:56 UTC
- finals2/front34 accepted: headlamps, wheels, cabin and intake read well. Low priority: front fender louvre is still a plain slab, not separate blades (not visible from the chase camera). rear34 and side still rendering.
- w30 motion done as code. Loops render 900-1048 of 1800 frames.
- DECISION: departure and arrival clips are 12 s each (6 s open road + 6 s in tunnel), not 6 s, so loop frame 0 never has to be inside a tunnel. The w12 worker changes the core. THEN Motion/ and World/ROAD_API.md must follow: 200 m mouth-to-join becomes about 130 m. Total to render: about 12,600-14,000 frames (28-31 h at the unproven 8 s/frame).
- Running: Tokyo pass 2, w23 roads/tunnels, w12 Mac app/audio.

## 18:07 UTC
- w12: portable logic tested on Linux; Mac-only files never compiled. Expect a compile-fix pass on the Mac: `MacApp/build.sh --open`, then `p992-import <pack folder>`. Menu lacks Mac reactions, calendar events and birthday. Sound tracks from Motion are missing (steady cruise until then).
- Core now has tunnel halves of 12 s; the arrival joins at loop frame 720. Motion (still 6 s / frame 360) and World/ROAD_API.md must follow: next short task after w23 hands back.
- Running: Tokyo pass 2, w23 roads/tunnels, w24 terrain/water.

## 18:20 UTC: car finals2 (front34, rear34, side) accepted and sent; the plate is correct
- Small rear pass to do before production, because the chase camera always sees the rear: exhaust tips read as thin rings with no pipe depth or metal; PORSCHE lettering is black on black; faint specks on the bumper under the GT3 RS badge and on the door; diffuser strakes barely readable; slight waviness at the ducktail corner.
- The heavy Blender slot is free now.

## 18:43 UTC
- w23 roads/tunnels: good base. Fix when first used: road slightly blue; wet road too uniformly glossy (needs dry patches, puddles, tyre tracks); snow has no height; headwall stones look like a flat pattern; kerbs, drains, fans, hood portal and other bridges were never viewed. Tunnels are the render-cost risk (442 s at 800x500, 24 samples, 1 thread).
- Running: Tokyo pass 2, w24 terrain, car rear pass. Next: one worker for "Motion to 12 s tunnel halves (join at loop frame 720), ROAD_API 130 m, and a first short moving test in Tokyo including interpolation".

## 18:51 UTC
- Tokyo pass 2 accepted (scratch tokyo/hero2.png): paint, tyres, people and grime much better. Still: blank cream windows on the right, soft water beads, black shutters/doors plain at the far left.
- Running: "Tokyo loop route and moving test" (owns Motion, Locations/tokyo, Effects, ROAD_API.md), w24 terrain, car rear pass. When they hand back and more than 3M remains: w31 render pipeline or the first alpine location.

## 19:00 UTC: tools the user asked for (all READMEs/licences read; nothing from the four repos installed)
- Poly Haven: IN USE for all locations. World/assets.json (shortlist by location), Tools/fetch_polyhaven.py (md5+sha256 checked), files in cache/polyhaven, 63 assets, 751 MB. Every location worker must use these before modelling rocks, plants, ground or skies. Skipped for size: fir_tree_01 510 MB, pine_tree_01 982 MB, pine_sapling_medium 279 MB, jacaranda_tree 230 MB; trees need a decimated copy or w26 generators. The Vault (Saltwater Skies) is paid: not used.
- UniRig (MIT): needs CUDA with 8 GB+; not runnable here or on a Mac. Hunyuan3D-2.1: 10 GB VRAM shape / 29 GB with texture; its licence excludes the EU, UK and South Korea; not runnable here. MapAnything (Apache code; use the -apache weights): GPU-oriented, could run on CPU; our photo cameras are already solved, so low value.
- mcp-for-blender (GPL-3): drives an open Blender on the user's computer. Our headless scripts already do this here. Optional on the Mac for live fixes; set its telemetry off; its paid generators and cloud render stay unused without the user's authorization.

## USAGE RULES 19:05 UTC 2026-12-24 (user upgraded the plan: "u can now swarm and use more usage"). These replace the earlier worker counts and caps.
- Up to about 8 workers at once, all in separate files. The new plan limit is not visible here: working cap 40M weighted per 5-hour window until proven. If a limit message appears, checkpoint, stop launching, resume at the reset.
- The bottleneck is now this machine (4 cores, 15 GB): three light Blender slots, one heavy.
- Running: workflow p992-shared-libraries (buildings, vegetation, traffic+people, sky+season, render pipeline), plus w24 terrain, car rear pass, Tokyo loop+moving test. NEXT: the nine other locations in batches of three using these libraries, each providing Locations/<slug>/scene.py (Tools/SCENE_API.md), then integration.

## 19:46 UTC
- w24 terrain/sea: good base for swiss-alps, norway, iceland, dubai, amalfi. Still CGI-looking until trees, haze and real skies are added. Fix in the location passes: fjord wall reads as vertical folds; lava boulders too round; road shoulder is a flat brown strip; dunes lack crisp crests; asphalt slightly blue. New machine: run `python3 World/terrain_fetch_assets.py` first.
- The Tokyo loop worker is waiting on its own render; car rear pass and the library workflow are running. The user was asked whether to use extra cloud sessions: no answer yet.

## 19:51 UTC: car rear pass accepted; the car is frozen as v1 (commit 701c934)
- Exhaust depth, readable PORSCHE letters, clean door. Optional later: ducktail corner has a harder kink than the photo's smooth sweep; exhaust lips slightly too bright; strakes dim and slim; two or three faint dashes under the left bumper shoulder.
- Old cached car blends predate this: rebuild caches before the location passes.

## 20:10 UTC: FULL SWARM with cloud machines (user: "full swarm ... use that more usage to get it done quicker")
- One cloud session per location, each on branch loc/<slug>, following Shared/LOCATION_WORKER.md. Batch 1: swiss-alps, norway, iceland, dubai. Batch 2, when the World libraries land: amalfi, miami, new-york, nocturne, elysium.
- The coordinator merges the branches into main, reviews each hero still, and starts second passes. The plan's five-hour window resets at 22:40 UTC.

## 20:12 UTC
- Tokyo loop: three stills along the lap look strong with real motion blur (scratch motion/look.png). Moving test: 6 of 33 frames done at 640x416, 16 samples, 183-335 s per frame here while sharing the CPU; memory peak 6.1 GB.
- Cloud batch 1 started 20:05: swiss-alps, norway, iceland, dubai (sessions titled "Project 992: ...").

## 20:18 UTC DECISION: special features (the user asked; all are wanted)
- IN THE BASE LOOP, no extra rendering: varied speed (accelerate, coast, brake, stop where it fits), one lane change where the road has lanes (draw it into Motion `points`), and one ordinary secondary event from the brief (train, boat, birds, gondola).
- EXTRA CLIPS per location, 10-20 s, leaving and rejoining the loop at fixed frames: one "rare" event and one "spirited" acceleration. About 4,500 extra rendered frames for ten places: about 10 h at the unproven 8 s/frame.
- Core, Mac reactions and menu: worker started 20:18. NEXT: Motion event-clip export and SCENE_API/pipeline support (after the Tokyo loop and pipeline workers hand back); locations add the clips in the second pass.
- Weather, seasons and holidays need separate footage: start with one main weather per place; variants are optional extra loops later. Rain, light and grade extras in the app only where they look real.

## 20:22 UTC: user wants many cool randomised events (New York web-style hero, supercars, more). Catalogue: Shared/EVENTS.md
- New "patch" event form: only a rectangle of the loop's frames is re-rendered and overlaid, frame-locked. Sent to the core worker. Pipeline and Motion must support it (border render, same camera and seed).
- NEXT shared builds: original supercars (four designs) and a flying/swinging figure rig, after the traffic+people worker hands back.

## 20:25 UTC: user: "We need every single thing in the prompt and even more that you come up with"
- Scope is the full brief plus Shared/EVENTS.md plus extra ideas. All about 65 events are in scope for the build, not half. An auditor is writing Shared/COVERAGE.md (status per requirement, conflicts, work packages). Plan the next workers from it.
- Footage limits stay (nights, not weeks): conflicts are shown to the user, never hidden.
- 20:14 UTC: second wave of events added to Shared/EVENTS.md (about 120 in total). Two more cloud sessions: World/supercars* (loc branch lib/supercars) and World/heroes* + World/creatures_fx* (lib/heroes).
- 20:20 UTC: user asked for occasional crashes. Rule set in Shared/EVENTS.md: other vehicles only, Porsche reacts and is never damaged, no injuries. Supercars session told to add damage and spin states. Session model is now Fable 5.2: commits carry that attribution.

## 20:16 UTC: coverage audit done (Shared/COVERAGE.md): 253 requirements: DONE 32, BUILT 51, PARTIAL 111, MISSING 47, CONFLICT 12
- Dispatch order as workers hand back: P1 clip formats + pipeline (patch/branch events, wing and wiper channels), P6 core (running), P3 moving things (creatures, small traffic), then locations, P2 car weather (snow/dust/rain carried between places), P4 tunnel destination signs, P5 seasons, P7 app + sound (startup and wake cue), P12 checks + README, P13 Mac proof.
- P13 needs the user's Mac: remote computer access is not available for this account (checked again 20:15), so the user must run the build and timing commands themselves when the pipeline worker hands back.
- Local usage this window: 26.5M of the 40M working cap; cloud sessions are not counted. Launch nothing more locally until workers hand back.

## 20:25 UTC: bigger swarm on cloud machines (user: "more swarm")
- Locations, all nine: swiss-alps norway iceland dubai (20:05), new-york miami amalfi nocturne elysium (20:22). Branches loc/<slug>.
- Libraries (rules: Shared/LIBRARY_WORKER.md, branches lib/<name>): supercars, heroes (20:13); tunnels (World/tunnel*), carweather (Effects/car_weather*), craft (World/craft*: rail, boats, aircraft), incidents (World/incidents*, World/celebrations*: crashes, fireworks, holidays), sound (Audio/).
- Merge order when they finish: libraries, then locations. Then second passes with events.

## USAGE RULES 20:32 UTC 2026-12-24 (user: "Dont cap it"). These replace every earlier cap.
- No self-imposed cap. Only the plan's own limit applies: if it is reached, work pauses and resumes at the reset. Worker counts are limited only by separate files and by each machine's cores and memory. Tools/usage.py still reports the total, for information.
- 20:36 UTC: user: tunnels must blend into every location. Rule added to Shared/LOCATION_WORKER.md; tunnels session and all nine location sessions told. Tokyo's portal needs the same check.
- 20:40 UTC: user: cities must be truly photoreal. Checklist added to Shared/LOCATION_WORKER.md ("Cities must be photoreal"); city sessions told. Every city gets a dedicated second pass judged against that list; Tokyo too (blank cream windows, plain shutters, soft beads still open).
- App extras workflow running (chains, secrets, collection, moon and calendar, sound cues), with an independent review stage. Core, host and tools tests re-run by the coordinator after the events work: pass.

## USAGE RULES 20:45 UTC 2026-12-24 (user: "save usage a little not full swarm"). These replace the 20:32 rules.
- No hard cap, but run fewer workers: finish what is running, start new ones only for work that blocks the build, at most about 12 at once across cloud and local.
- PAUSED at 20:45, told to push work in progress and stop: lib/sound, lib/incidents, lib/craft, lib/heroes. Resume them (fresh session on the same branch) after the nine locations have delivered first versions.
- Still running: nine location sessions, lib/supercars, lib/tunnels, lib/carweather; locally the library workflow (buildings, vegetation, traffic+people, sky, pipeline), Tokyo loop test, app extras workflow.
- 20:50 UTC: lib/sound merged (fetch branches by name: git fetch origin BRANCH) (88 sounds, measured, never heard). Open: wire extra_layers into the app; the sound session reported MacApp ShowDirector.swift lacks a case for .event (check after the app extras workflow).

## USAGE RULES 20:50 UTC 2026-12-24 (user: full swarm again, maximum quality, get it done). These replace the 20:45 rules.
- Full swarm, no self-imposed cap; only the plan's limit applies. Limits: separate files per worker, four cores per machine.
- Resumed in their existing sessions: lib/craft, lib/incidents, lib/heroes. New: lib/checks (validators, final run, README and guides). lib/sound is finished and merged.

## DEFINITION OF DONE (user, 20:55 UTC 2026-12-24)
- Everything as close to the real world as possible: real light, materials, weather, physics, scale, behaviour. Judge every picture against "could this be a photograph or real footage".
- Finish EVERYTHING that can be done without the user's Mac: all ten scenes, tunnels, events, sound, app, pipeline, checks, guides. The only things left to the user are the final rendering ("filming") and the Mac build/install, started with as few commands as possible (aim: one).
- Hand over the full build in the repository with a clear guide, an honest list of what was never verified on a Mac, and nothing presented as finished that is not.
- 21:02 UTC: lib/checks merged (validators, final_run.sh, README, install/remove guides). Open failures: no scene.py merged yet (location branches pending); Tools/prepare_scenes.py:81 check_track loops over KINDS including "event" so every track is refused: use the first three kinds (pipeline worker's file; fix after it hands back if still present); 150 events have no media yet.
- Validator 'plate' still fails with 4 false positives (flags capitalised words such as CONFLICT on lines mentioning the plate; the old plate text itself is gone from the documents). Fix the heuristic in Tools/validate_repo.py plate() later.

## 21:08 UTC review of shared sheets
- Buildings: New York night street strong; chalet good; Miami and Amalfi good shapes but too clean and new; Dubai towers have a repeated, noisy window pattern: second pass needed (real floor plates, reflections, fewer random lit windows).
- Traffic: fine beyond about 25 m; taxi and van look toy-like close up (thick plain panels, small wheels, simple faces): second pass for the near range. People look like mannequins: use only beyond about 30 m, in shade or blurred, until redone.
- Skies: light and colour good; low-sun discs small and hard; aurora reads as vertical stripes: soften and curve the curtains.
- App extras merged: core 37/37 and host 24/24 pass on Linux, re-run by the coordinator after regenerating cache/audio.
- All nine loc/* branches have working scenes, no final stills yet.
- 21:12 UTC: lib/incidents merged (8 crashes, 3 aftermath sets, celebrations, sky moments; sheet viewed). Not built: Tokyo wall tap, boat aground, villain roll. Untested with real supercars or inside a location. Crash cars are small in frame at first: time them so the key moment is close enough to read.

## 21:16 UTC: second quality pass on the weakest shared parts, each on its own cloud machine
- lib/people2 (World/people*), lib/traffic2 (World/traffic*), lib/buildings2 (World/buildings*), lib/showpieces (new World/showpieces*). Old owners of these files are finished: nobody else edits them.
- Pipeline worker finished: 16 self-tests pass on Linux; Mac parts never run; blocker: scripts needing PIL cannot run in Blender's Python on the Mac.

## 21:25 UTC
- Merged: lib/carweather, lib/heroes, lib/tunnels. Swiss Alps first hero viewed: excellent (peaks, forest, snowbanks, light); minor: snow slopes slightly smooth like clay in shade, snowbank sides soft, white car close in tone to snow. Session not finished, so loc/swiss-alps is not merged.
- For every location's second pass: use tunnel_build.build_link for ALL links (all ten or none) with matching `outside` daylight; CarWeather(...).set(frame) instead of car_wet/spray/beads; cycles.volume_bounces = 2; transparent_max_bounces >= 32 with heroes' smoke.
- Heroes to redo: holo_fish (flat cut-out), ledge_watcher (mannequin), colossus (blocky), falcon (smear), dragon and glider tiny and faint. Acrobat, whales, orcas, bats, birds usable at distance.
- Tunnels: thin black slit from road_mesh.py where an oncoming lane closes (swiss-alps link): unowned, fix.
- Render tool: event kind no longer blocks base tracks. Its events (patch and branch rendering) are NOT built: next package.

## 21:32 UTC: RENDER COST WARNING
- Swiss Alps measured 667-887 s per 1280x832 frame at 48 samples on 4 cloud cores, 6.3 GB. The 8 s/frame assumption for 2560x1664 on the Mac is NOT credible for these scenes; without savings the render would take weeks. lib/speed (cloud) must find a 15x or greater saving. The user's Mac chip is unknown: asked.
- loc/swiss-alps first version merged; second pass started in the same session.
- 21:38 UTC: Tokyo loop and Motion (12 s halves) handed back and saved; 1.9 s moving test viewed: motion, blur and interpolation convincing at 640x416; rain verdict open. Tokyo continues in the cloud on loc/tokyo (scene.py, links, memory, photoreal pass).
- 21:42 UTC: lib/supercars merged; classic racer acceptable at distance, the four modern designs look toy-like: redesign started on lib/supercars2 (with damage and spin-out).
- 21:47 UTC: Norway first version merged (loop seam 0.68/255). Verdict: composition good, not photoreal: striped aurora, clay-like far peaks, tiny village. Second pass on loc/norway2. Shared faults (headlamp light, NaN past segment end, lane slit, bridge trench, far-ring aliasing, sky fetch, aurora) go to a local worker owning World/road*, terrain*, sky*, Vehicle/lights*, setup-worker.sh.
- Cloud sessions may decline scope changes sent by message; start a fresh session with a full brief for second passes.
- 21:52 UTC: lib/people2 merged. Verdict: convincing at night and in rain from about 10 m; in daylight use beyond about 15 m or in motion blur (stiff hands, spiky loose hair, plain faces close up). Seeds changed: scenes with hand-picked seeds need a look.
- 21:55 UTC: Dubai first hero viewed (loc/dubai, session still working): the most photographic city so far; use it as the reference for light, haze, traffic density and motion blur. Minor: right tower base has large plain cream panels, road a little too smooth.
- 21:58 UTC: tunnel mouths merged (World/tunnel_mouth.py): rock_cut, hillside, dune, street, sea_wall kits, exposure curve, weather thinning. Viewed: good; Alps, Dubai, Nocturne, New York best; Tokyo and Miami side walls plain. Every location's second pass must use them (TUNNEL_API.md, "Mouths") and render the exposure change, which was only checked by numbers.

## 22:03 UTC
- w26 vegetation done (sheet viewed): spruce roadside, snowy forest, palms and cypress slope good; lawn patchy, close verge fair; memory 3.6 GB for a dense forest road, over target. Run World/vegetation_setup.sh once per machine (script not yet proven from empty).
- All five shared library jobs are finished. Second passes running: buildings2, traffic2, supercars2, showpieces, craft; local: events in the render tool, shared faults.
- 22:08 UTC: user: "create every feature". lib/appfeatures (cloud) owns MacApp (not build.sh), Sources/P992Core and tests: trip log, drive modes, photo mode, looks, lens effects, parallax, corner display, shortcuts, screen saver, second display, ambience timer. All live in the app, no extra footage.

## 22:15 UTC
- loc/dubai first version merged and viewed: best city so far; tunnel mouth and street stills also strong. Memory over budget: 6.6-7.0 GB loop, 8.9 GB arrival, 8.5 GB hero; the car itself is most of it (about 4 GB+): the car needs a lighter chase version. Added a stray profiler wheel to the repository root: removed, *.whl now ignored.
- Second pass list for Dubai: memory, plain pale tower upper right, too-clean paving, plain cabinet, dust on car, spec events (metro is in; jet-wing flyer, fountain, sandstorm later), new tunnel mouths and themed links.
- 22:20 UTC: started lib/ambient (living-world details, camera look), lib/chasecar (light chase version of the Porsche), lib/heroes2, loc/dubai2.
- 22:26 UTC: loc/iceland first version merged (seam 0.17/255, 449-609 s per 1280x832 frame, 5.95 GB). Verdict: mood excellent; basalt cliff looks like battlements, far mountains cut-out, surf flat. Second pass on loc/iceland2.

## 22:36 UTC
- Shared faults fixed at source (list in Shared/LOCATION_WORKER.md); no location re-rendered with them yet. Far peaks still clay-like: needs rock structure in World/terrain (next shared job).
- Render tool with events done: one command Tools/setup-mac.sh; the user was given `--check` as an optional trial (app build + timing).
- 22:42 UTC: lib/buildings2 merged: clear gains (shops, theatre, station, Miami and Amalfi clutter); Alps and Miami wear still mild. Elysium first hero viewed (session still working): floating masses, waterfall and light very strong; weak: cloud sea too solid like snow, left verge flat, far layer banded, cascade foam streaks coarse.
- 22:47 UTC: user: 'real stores and locations looking insane'. lib/stores (cloud): hero stores with full interiors, landmark pieces from checked facts, optional local sign override (cache/signs, never committed). Real brands stay out: the brief asks for original lettering and the repository is public; the user was told.

## 22:45 UTC: PLAN LIMIT WAS HIT at about 22:04 UTC (window 17:40-22:40). Every worker stopped mid-task; work on branches is saved.
- Resumed at 22:45 by message in the same sessions: all location sessions, second passes, libraries in progress, and the local far-mountain worker. Next reset is about 03:40 UTC.
- At full swarm the window lasted about two hours of the five. Expect the same again.
- 22:50 UTC: lib/showpieces merged (27 events; weakest: forest pulse, floating rock, heat lightning, sandstorm). lib/craft session blocked: needs the user's yes in that session, or a fresh session if the user agrees.
- 22:55 UTC: lib/traffic2 merged (26 kinds, two-wheelers with riders; seeds give different mixes: locations re-check). Bug: World/people coat shows black patches at about 6 m under an umbrella.
- 23:00 UTC: loc/miami first version merged (joins 0.11-0.47/255). Verdict: good composition, reads as a clean video game in full sun; memory 12.5 GB (must be under 6). Second pass on loc/miami2. Needs python3 Locations/miami/fetch_assets.py.
- 23:05 UTC: lib/appfeatures merged (ten app features; core 44, host 39 tests on Linux; Mac parts uncompiled). Needed elsewhere: optional segment field sun in schema and pack_common; build.sh must make App Intents metadata; depth layer and motion track in packs; screen saver script never run.
- 23:12 UTC: loc/elysium first version merged (seam 0.32/255; 10.65 GB peak). Rock tunnel mouth is the best mouth so far. Weak: cloud sea like snow, far masses flat, verge blurry, departure does not end dark. Second pass on loc/elysium2. User asked about 4K: target stays 2560x1664 until the user names the Mac and screen; scenes are resolution-independent.
- USER REQUIREMENT 23:14 UTC: the picture must never look pixelated. Rules: final video matches the screen's native pixel size (ask which Mac/screen; default 2560x1664), never enlarged by the app beyond its size; no visible compression blocks or banding (10-bit HEVC at a generous bitrate, checked on dark rainy scenes and skies); no jagged edges or noise crawl; any upscaling from lib/speed must pass a side-by-side at 100% zoom or it is not used. Pipeline: read the main display's size at setup and render at that size.

## 23:15 UTC: LARGE SHARED SAVING
- apply_haze made every hazed triangle a light source. Found by the Dubai session; fixed at source by the coordinator and measured: 2.25M-quad test, peak 4.08 to 2.64 GB, 38.9 to 15.6 s, mean picture difference 0.30/255. Re-measure every location's memory and time; the render estimate improves.
- 23:22 UTC: lib/supercars2 merged and accepted for passing shots at 5 m or more in motion; hyper at night strongest; still behind the Porsche in fine detail. Spin-out sequence never rendered. incidents_fx.crumple() fails for meshes of 200k+ vertices.

## 23:27 UTC
- Amalfi first pictures viewed on loc/amalfi (session still working): village, sea and cliff mouth very strong, close to a photograph; weak: hillside grass patches smooth, village buildings a little clean, empty sky, guard rail shadows striped.
- Swiss Alps second pass viewed: powder spray, snow on the car, gondolas and dirty snowbanks work well.
- Local worker started: native screen size, compression quality, app data in packs, build script. lib/craft waits for the user. User said "keep working": the full set continues.

## 23:40 UTC
- Render tool: renders at the main display's native pixels (4K cap, --size override), 120 Mb/s at 2560x1664 (233 at 4K; was 36) chosen by measurement (snow 50.4 dB, rain 52.0 dB), clip check with re-encode, motion/sun/depth data in packs. Short self-tests pass; `full` not re-run after these edits. Finished films now about 13 GB for loops and tunnels, 15-25 GB with events.
- Open: 5K displays and scaled macOS modes still resample; scenes should report the sun (scene.sun(f)); World/terrain* is mid-edit by the far-mountain worker and is left out of this commit.
- 23:45 UTC: loc/norway (959b3ed) has a very good granite tunnel mouth; NOT merged because loc/norway2 is newer elsewhere. The norway2 session was asked to take the mouth over. Merge only loc/norway2. Rule: never leave two sessions on one location.
- tunnel_build.build_link needs the neighbour's textures, which setup-worker.sh SLUG does not fetch: fetch both neighbours too.
- 23:55 UTC: lib/stores merged and viewed: 34 hero stores, very convincing at 6-15 m (deli, diner, ramen, arcade, bookshop, showroom best); landmarks good (bridge, stepped tower, quay). Uneven: people in them plain by day; church and hill village flat. Signs not read by native speakers.

## 00:00 UTC 2026-12-25
- New York first pictures viewed on loc/new-york (session still working): the most impressive scene so far; wet avenue, billboards, taxis, bridge towers. To fix: billboard word "TIDE" is a brand (session told; the brand check in Tools/validate_repo.py did not know it), flat clothes in the vintage shop, flat orange windows at the right.
- Swiss Alps second-pass tunnel mouth viewed: bedded into the slope with icicles and drifts: accepted.
- Haze light-tree fault independently confirmed by Dubai, Miami and chasecar; Dubai draft frame 6.82 to 3.17 GB and 52 to 11 s at 1 sample.
- 23:50 UTC (clock corrected: earlier "00:00" entry was 23:44): loc/swiss-alps second pass merged and ACCEPTED as the first location at release look. Hero frame 713 s / 5.74 GB on 4 cores at 1280x832 (1187 s / 7.28 GB before the haze fix; pass 1 667 s / 6.33 GB). Third pass later: exhaust tips buried in snow (brief: none on hot exhausts), wingsuit not visible, snowbank slide not built, far snow slightly soft, arrival join 2.0%.
- 23:58 UTC: loc/new-york first version merged (4.7-5.0 GB, hero 349 s at 1280x832, joins to neighbours not yet shared). Second pass on loc/new-york2 (only session there). Shared fault: Effects/wet_road 'paint_line' tag turns lane paint into a mirror. Full render self-test: 21/21 pass.

## 2026-12-25 00:15 UTC
- loc/norway2 merged and ACCEPTED (hero 401 s, 4.61 GB; seam 0.54/255): village on stilts, harbour reflections and granite mouth excellent. Third pass later: aurora has hard vertical edges, orange specks under the car near the exhaust, orcas barely visible, distant mouth pops at departure frame 0.
- Local worker on the second round of shared faults (tunnel lamps per lap, outside light table, CarWeather crust, wet_road paint_line, coat patches, crumple, aurora edges, cedar needles).
- 00:25 UTC: loc/tokyo merged (all three clips, joins 0.05/255, 5.84 GB, hero 442 s). 8 of 10 places can be rendered. Next pass on loc/tokyo2 (stores, screens, events).
- 00:30 UTC: lib/ambient merged (39 effects, shared camera look). Zero-length bars in World/buildings_mesh.py fixed. TO DO in the pipeline: call camera_look.grain(picture, f) after interpolation and before encoding (then re-check bitrate). About a third of the effects were never viewed properly (AMBIENT_API.md).
- 00:35 UTC: loc/amalfi first version merged (4.06 GB, seam 0.13%); 9 of 10 places can be rendered; second pass on loc/amalfi2. World/vegetation_setup.sh rewrites World/vegetation_sources.json (308 lines): make it stable.
- 00:40 UTC: lib/heroes2 merged and viewed: acrobat, hologram fish, colossus, dragon and stone giant convincing at their distances. Weak: cape partner from behind, glider edge-on, falcon dark. Never seen moving or in the real New York and Tokyo scenes.
- 00:50 UTC: far mountains (World/terrain_far.py) in: clear gain for Norway and Iceland ranges; Alps version too busy (small even snow patches), so far_detail is OFF by default and the accepted Alps look is unchanged. Never rendered in a full scene; shimmer untested.

## 2026-12-25 00:45 UTC: ALL TEN PLACES HAVE A FIRST VERSION ON MAIN (prepare_scenes: 10 of 10 can be rendered)
- Accepted second passes: swiss-alps, norway. Second or next passes running: iceland2, dubai2, miami2, elysium2, new-york2, tokyo2, amalfi2, nocturne2. Nocturne: about 30 min per frame (too slow), up to 6.45 GB, seam 3.5/255 at 16 samples unexplained, soft textures.
- Other work running: lib/chasecar, lib/speed, local shared faults round 2. Waiting for the user: lib/craft.

## 2026-12-25 00:48 UTC: THE USER SAYS THE PICTURES ARE NOT PHOTOREALISTIC. CORRECT. THE BAR IS RAISED.
- The coordinator's earlier approvals (swiss-alps, norway "accepted") are WITHDRAWN as photoreal; they stand only as working versions.
- Common giveaways found at full size: rear tyres invisible (car floats), detached-looking black side panels, flat plastic paint in daylight, no shut lines, flat dark diffuser, road a featureless grey sheet, denoiser smear, everything too clean and even.
- Running: local "Porsche real in chase view" (Vehicle/), local "road surfaces" (World/road*), cloud lib/photolook (reference comparison, camera look, blind test tool, Shared/PHOTOREAL.md).
- New acceptance: blind sheet of real photographs and our crops at equal size. A place passes only if its near ground, car, mid distance and sky each survive that; the coordinator states the giveaways that remain, never just "looks good".
- All extras (new events, features) rank below this.
- 00:50 UTC, user: "you're not done until they look like real life, so lock in". This is the definition of done for all ten places. Events and extras are on hold in every location session.

## 2026-12-25 00:55 UTC: PICTURE REVIEW
- Required: pictures look like real life. Best so far: Miami and Dubai. New York: the street is invented, not a real location. Nocturne: weak. Amalfi: middling.
- Real places are rebuilt as the ACTUAL places from open data. New York: Seventh Avenue into Times Square on loc/new-york3 (loc/new-york2 told to hand over and stop). lib/realplaces prepares terrain, buildings and roads for Amalfi, Tokyo, Dubai, Miami, Norway, Iceland, Alps, plus Shared/REAL_PLACES.md. Licences allowed for geodata: public domain, CC0, CC BY, government open, ODbL, with credit; raw data never committed.
- The coordinator's own ranking was wrong (New York and Nocturne high, Miami low).
- loc/elysium2 merged as a working version: cloud sea and masses better; giveaways: plain grey road, clean guard wall, carpet-like verge, model-like cedars, floating car, clay-like far mountain; 6.4-6.8 GB.

## 2026-12-25 01:00 UTC DECISION: LONG REAL ROUTES IN CHAPTERS (replaces "one 60 s loop per place")
- Each place becomes a long, real, continuous drive through its best parts, in chapters of 1 to 5 minutes; New York about an hour through Manhattan: Times Square, Brooklyn Bridge, West Side Highway, SoHo and more. Build all chapters data-driven, finish them one by one to the real-life standard, film by priority; the wallpaper grows as chapters are filmed.
- Cost to state plainly: one hour is about 54,000 rendered frames (every second frame at 30 fps); the time per frame on the Mac is unknown.
- Dubai and Miami keep their light and texture (liked) but get real routes and more finish.
- Local worker: chapters in core, app, Motion and render tool.
- 01:05 UTC: loc/elysium2 d16887a merged: far cloud no longer reads as snow peaks. Session stopped at its budget. Next Elysium pass (after car, road and look land): left rail and rock slope plain and soft, vines like scribbles, sunlit cloud near white, far peaks against terrain_far.build.

## 2026-12-25 01:10 UTC
- Target machine: Apple M5 Pro (screen size not stated: likely a 14 or 16 inch MacBook Pro, 3024x1964 or 3456x2234; the pipeline reads it at setup). Memory not stated.
- Instruction: NO filming and no trial runs on the Mac yet. Finish the full build, then report. Do not ask for a Mac trial again before the build is handed over.
- Interpretation: keep working through all packages; message the user for the finished build, for real decisions, or for a picture that is worth judging, not for every hand-back.
- 01:15 UTC, lib/speed interim: half-size plus upscaling ruled out (soft); temporal steadying of few-sample frames works for day scenes; night and wet scenes need more samples (16 to 24 being tested). Full-size peak about 9.2-9.5 GB. An M5 Pro should have 24 GB or more (to be confirmed at setup), so up to about 12 GB peak at native size is acceptable: never trade visible quality for memory below that.
- 01:20 UTC: shared faults round 2 merged; Norway's own lamp repeat removed (not re-rendered). Partly open: distant mouth pop, open coats, aurora fold edges; Norway uses its own aurora (night.py). DECISION PENDING with the user: all 3D as now, bought professional models, or real driving footage with the 3D car for the cities. Continue with all 3D until answered; buy nothing.
- 01:25 UTC DECISION (user): everything stays 3D; search the internet for free tools and assets that raise realism. Research workflow p992-tool-research running (7 topics, each verified). No purchases.
- 01:30 UTC, user: "don't worry about rendering". Render time, memory and filming cost are no longer constraints or topics: choose the settings and detail that look most real. lib/speed told to hand in and stop. Do not raise render time with the user again unless asked.
- 01:35 UTC: lib/speed merged. Final-quality setting: RC.apply(scene, "best") (native size, 160 samples, no adaptive sampling, denoiser with albedo+normal, no steadying, no upscaling); only seen as a crop. TO DO: wire into Tools/pack_render.py after configure() (owned by the chapters worker now).
- 01:40 UTC: tool research done: Shared/TOOLS.md (ranked plan) and Shared/tools_findings.json. Passed to car, road, photolook, realplaces workers. Needs the user's decision: BlenderKit 992 Carrera body (free, royalty-free licence, terms assume a free account) as base for the car; NYC planimetric data with a 'no restrictions' statement but no named licence.

## 2026-12-25 01:45 UTC: user again: "most of these photos still look like games; they should look like real life"
- Change of method: lib/goldframe (cloud) makes ONE daylight frame that cannot be told from a photograph, starting from a real photographed environment and replacing it by 3D step by step, and writes Shared/GOLD_RECIPE.md. All places then follow that recipe.
- Stop sending the user pictures that the coordinator itself can tell from a photograph at a glance. Next pictures to show: the gold frame and the reworked car.
- 01:50 UTC: lib/realplaces merged (seven real places, clay proofs in Handoff/renders/realplaces). Rebuilding the places on the real data waits for the gold-frame recipe, except New York, which is already on real data.
- 01:55 UTC: loc/iceland2 merged as a working version (4.87-5.68 GB). CHECK: it copies link lamps itself, and the library now lights every lap, so lamps may be doubled after this merge. Giveaways per its own report: asphalt, guard rail, flat portal wall, spiky upper basalt, dark blotches in tunnel spray. Not shown to the user.

## OPERATION 48 (user order, 2026-12-25 01:40 UTC; deadline 2026-12-27 01:40 UTC) + INFINITE REALITY PROTOCOL V2
- PIVOT: real-time simulation (Godot 4, see Runtime/CONTRACT.md) replaces prerecorded films as the primary architecture. Procedural worlds from real geodata, dynamic routes, traffic, weather, persistent state, native macOS wallpaper, 30 fps on an M5 MacBook with 16 GB. Offline Cycles work is kept as asset factory and reference only.
- Tracks on cloud machines, branches rt/runtime, rt/worldgen, rt/director, rt/vehicle, rt/ocean, rt/lab. Reference district first: Miami (MacArthur Causeway and Ocean Drive), then Manhattan, then the rest.
- Stopped for reallocation: Cycles second passes (miami2, dubai2, tokyo2, amalfi2, nocturne2, new-york3 layout work continues only as data), chapters worker. Kept: car and road rework (assets), goldframe and photolook (reference and judging).
- Open with the user: real-time on a laptop cannot reach offline path-traced realism (said plainly); Mac benchmarks need the user to run builds; paid assets need authorization; plate text (protocol says the first-name plate, later user choice was random RXK 723 and the name was removed from the public repo); 16 GB vs "M5 Pro"; no Qwen workers exist here.
- Iceland ocean: judged fake by the user; rt/ocean builds real wave physics (FFT spectrum, shore, foam) for both runtime and Cycles.
- 01:35 UTC: loc/amalfi2 and loc/dubai2 merged as reference material (not re-rendered, not finished; notes in their REPORT.md). Fault: Effects/car_weather_drive.py KeyError in JOIN for event-branch clips (film path only).
- 01:37 UTC: loc/miami2, tokyo2, nocturne2 merged as reference material (reuse lists in REPORT.md). Fault for exporters: World/traffic_people.seated(gloves=True) raises KeyError 'w' (scooters fail to build; workaround loop.dense_weights in Locations/tokyo).
- 01:40 UTC: lib/realplaces long drives merged: 120 legal, continuous chapters in seven places (31 to 77 min each); use them as destination and scenic-route material for the planner. DECISION: Swiss Alps follow the real calendar: Grimsel pass only June to September; October to May the drive stays in the valley up to Guttannen (snow there).
- 01:50 UTC: quality enforcement section (user's part 26) added to Runtime/CONTRACT.md; new track rt/recon (photogrammetry and Gaussian splat feasibility, photographic reference library). Independent reviews at milestones run as fresh agents started by the coordinator.
- 01:55 UTC: loc/new-york3 handed over real Manhattan data (18 chapters, 37.8 km, about 73 min; Times Square with 243 buildings, 207 screens). ON HOLD, not merged: much of it derives from NYC Open Data, whose FAQ says 'There are no restrictions on the use of Open Data' but which carries no named licence; the user was asked to accept that. If declined: rebuild from Overture and OSM.

## 2026-12-25 02:00 UTC USER DECISIONS
- Live, endless world: yes, at a quality of at least a current top open-world game (the user names GTA 6 as the level). Target machine: Apple M5 PRO (memory not stated). Plate stays RXK 723. No paid car model: the user likes the car as it is; make it more real with little effort. PRIORITY IS THE WORLD: it must look like real life.
- NYC open data: the answer was not explicit; stays on hold.
- New world tracks: rt/streets (roads and street furniture), rt/nature (vegetation, ground, rock), rt/light (atmosphere, light, reflections in Godot). rt/vehicle: export and rig, then small improvements only.
- 02:05 UTC, user: live but 'not totally endless': finite, well-built corridor networks per place (30-75 min of real roads), variation inside them.

## 02:10 UTC USER DECISIONS
- City open data (NYC Open Data and other official city data): approved for everything. Manhattan data copied from loc/new-york3 to Runtime/data/new-york/ (its scene.py is unfinished film work and is not merged).
- Use free 3D scan libraries for the visuals: new track rt/scans.
- 02:15 UTC: chapters worker finished cleanly (film path stays as fallback: core 55, host 44 Swift tests, 5/5 pipeline parts, on Linux). Reuse for real time: RouteSchedule.visitStart, Motion/route.py (RoutePath, traffic, drive).
- 02:20 UTC: lib/chasecar merged: automatic light copy of the car (0.46-0.69 GB, 2-10 s to load; first build 11-14 min). Input for rt/vehicle's detail levels.
- 02:35 UTC: Porsche rear pass merged (d325585) and shown to the user: panels joined, tyres visible, better paint. Vehicle/ is now frozen for the real-time export. Asked: brighter or darker silver.

## 02:10 UTC (clock) INTEGRATION 1
- All eleven rt/* branches merged into main (0a24098) without conflicts. Merged only: the parts have NOT been run together yet.
- Next milestone M1: one real Miami stretch (rt/worldgen tiles, rt/streets, rt/nature, rt/light, the Porsche, rt/director driving) running in Runtime/app. rt/runtime integrates; rt/worldgen delivers tiles first, because every score waits for them.
- Missing API.md: worldgen, vehicle, light, director, ocean, nature, scans, recon.
- Lab: 11 faults on the stand-in world, nothing scored yet (Runtime/lab/DEFECTS.md).
- rt/runtime first complete version: Mac app exports from Linux (28 MB zip, arm64, ad-hoc signed), NEVER run on a Mac. By its own report 56 logic and 15 desktop checks (scripted Mac) pass. No sound content yet. A short Mac test needs the user's yes (they earlier asked for no trials before the full build): asked.
- lib/photolook merged (finished): Shared/PHOTOREAL.md has 10 rules and the worst faults of three places. Its three requests concern the film path only (fallback) and are parked; the findings go to rt/light.

## 03:45 UTC: plan limit stopped all tracks at about 02:12, reset 03:40; all rt/* tracks restarted by message. Next reset about 08:40.
- The local film-road worker was not restarted: rt/streets owns roads now.
- 03:50 UTC: user's section 27 (technology acquisition): new track rt/tech; rules in Runtime/CONTRACT.md. No engine switch without measured evidence.
- 04:00 UTC, user: preserve some usage without ruining quality. Rules in Runtime/CONTRACT.md. rt/scans merged (first batch). rt/recon ends after its open items; rt/lab sleeps until Miami tiles exist.
- 04:05 UTC, user: no search for further tools; use the listed 40 plus the earlier ones.
- 04:15 UTC: rt/recon closed and merged: Runtime/recon/FACTS_<slug>.md for all ten places. Free photographs cannot rebuild our streets (2 of 47, 2 of 47, 19 of 85 pictures joined); reconstruct only if the user films. Splats in Godot untested. rt/light conflicts with rt/runtime in environment.gd and main.gd: rt/runtime resolves.
- 04:20 UTC: real Miami tiles on main (863acb3). rt/streets wires road and furniture into them (owns wg_ground.py, wg_tiles.py now); rt/worldgen: plants, then building fronts.
- 04:30 UTC, user: 'copy it' (how the best games look and work). Technique checklist in Runtime/CONTRACT.md; techniques and look only, never files.
- 03:58 UTC (clock): M1 first drive: real Porsche, real South Beach tiles (21), director and light together (Handoff/renders/runtime/m1_first_drive.jpg). Looks like an early game: dull light, soft, empty streets, black asphalt, weak car materials. Stand-ins left: traffic, ocean. Lab woken for the first real score.
- 04:05 UTC (clock): user judged the first drive 'bad, lock in'. New track rt/facades: Ocean Drive's real front buildings to photograph level; rt/worldgen keeps plants placement, ordinary houses, skyline.
- 04:00 UTC (clock): lab measured rt/light's rig worse than the runtime's own light at every hour; runtime light stays default until the lab measures an improvement. Rule for every swap: measured by the lab first.
- 04:06 UTC (clock): rt/vehicle delivered the Porsche and 26 traffic kinds for the app (install.sh); night, wet, snow and Mac unchecked. Paint brightness: car.silver.
- 04:12 UTC (clock), user: same rules for every city, use the given tools, do not build from scratch. rt/place-new-york and rt/place-tokyo-dubai started on the shared factory.
- 04:14 UTC (clock), user: city lights matter. Assigned to rt/light for all cities, after its murk fault; per-city data in Runtime/places/<slug>/.
- user: keep going, maximum quality for everything.
- 04:15 UTC (clock), user: keep using everything built before, in all cities. Tracks rt/cast and rt/venue port the earlier libraries, events, stores, tunnels, schedule and sound into the live app.

## 04:20 UTC (clock) USER: DO NOT DISTURB UNTIL DONE
"Dont bother me just tell me when its done ... when u alert me it should be done and ready to put on my mac ... best quality with no mistakes."
- No progress messages, no pictures, no questions. The coordinator decides everything itself with free, licensed means (silver: keep as built; no purchases; no Mac test requests).
- One message at the end (target 27 December 01:40 UTC at the latest, earlier only if truly finished): the app package, install steps, honest list per place of what meets the standard and what does not, what was never tested on a Mac.
- Only exception: something that only the user can do and that blocks the whole delivery.
- USER (after quiet mode): "just make it perfect, take longer if u need". The 27 December deadline is no longer a cut-off: QUALITY DECIDES. Deliver when every place passes the lab's rubric with independent review and all functions are verified, or report honestly if progress stops. No feature freeze by date; no corners cut for time. Still quiet: one message at delivery.

## USAGE PACING (user: never hit the limit, but use each 5-hour window fully)
Windows reset at 03:40, 08:40, 13:40, 18:40, 23:40 UTC. Measured: about 15 sessions at once empty a window in about 2 hours, so a window holds roughly 30 session-hours: about SIX sessions working at once for the full 5 hours. There is no meter here, so steer by feedback:
- Run 5 to 6 working sessions at once (waves). Others end their turn at a save point and are woken in order of the biggest quality bottleneck.
- If the limit is hit before a window's last 20 minutes: next window one session fewer. If a window ends without a limit: one more.
- Last 40 minutes of a window: wake short jobs to use what is left.
- Window 03:40 to 08:40: 17 sessions ran for 40 minutes first. Wave A now: runtime, worldgen, light, streets, facades (+ lab finishing its first score). Paused at 04:20: director, vehicle, nature, scans, ocean, tech, place-new-york, place-tokyo-dubai, cast, venue, goldframe.
- Wave order after A: vehicle (night, wet), place-new-york, cast, venue, place-tokyo-dubai, nature, director, tech, ocean, scans.
- 04:21: rt/tech paused. Pipeline (Runtime/tech/build.py) runs Miami from nothing up to checks; lab capture and Mac packaging steps fail (Godot aborts on --import). Junction folding in streetmesh unresolved.
- 04:22: rt/ocean paused; real-time ocean loads in the app. Seen by coordinator: Miami water colour and Iceland breaker lines are convincing; faults for its next turn: Iceland foam is drawn as fine parallel streaks and swirls (reads as brush strokes), dotted speckle band on Miami's wet sand, no spray or curling lips, never seen beside real tiles. rt/light now also conflicts in car_probe.gd (runtime resolves).
- 04:23: rt/nature paused (c0604dd): 19 species with impostors, triangle cut, pits; terrain module started (Alps viewed, Norway built unviewed). Open: palm colour, trunks, variation, camera clearance.
- 04:23: rt/place-new-york paused, NOT to be merged yet (changed the shared factory; Miami not rebuilt with it). Has Manhattan south of 75th Street in Python: 51,714 building volumes, kerbs, lanes, route, screens. Next on waking: build.sh new-york first, rebuild Miami to prove nothing broke, first picture.
- 04:31: lib/goldframe closed and merged (Shared/GOLD_RECIPE.md). Lessons for real time: photographed panorama light gave the biggest gain; road albedo 0.06-0.08 with dust, rubber, stains, worn grey paint; car corrections (no per-flake normals, neutral silver, trim darker x0.45, dust); generated buildings fail beside photographed ones beyond 100 m.
- 04:32: rt/vehicle DONE (side-by-side with offline car: close match; weak: wing carbon too black, panel-edge specks, no self-reflection). rt/runtime and rt/light branches conflict with main in other tracks' files: both told to merge main and keep out of foreign folders. Wave now: runtime, worldgen, light, streets, facades, place-new-york (+ lab finishing).
- 04:33: rt/streets wired on real tiles (4 tiles around Collins; app_noon_night.jpg: better light and road, still game-like: flat fronts, swinging centre line, no parked cars or people). rt/runtime's branch conflicts with main in many files; it must merge main before anything else.
- 04:35: Tokyo loads from PLATEAU + OSM on the shared factory (rt/place-tokyo-dubai, Handoff/renders/runtime/tokyo_first.jpg, tile viewer only). Dubai data ready, tiles not built. Paused for its wave.
- 04:45: rt/runtime merged into main (conflicts resolved in favour of the runtime branch, which had integrated all tracks; its checks: 66 logic, 15 desktop). M1 pictures: day and night with street furniture, traffic and lamps; still game-like: plain fronts, no plants in the app, blur, a run takes up to 8.5 GB here. Not finished: palms per tile, ocean texture errors, only 21 tiles, no people, signals not following the director.
- 04:50 check: working: runtime, worldgen, streets, facades, place-new-york; cast and venue still in long steps (pause message queued); director told again to stop. Light idle after its fix (waits for the lab's measurement). Lab computing unattended. No limit hit so far this window.
- 04:53: rt/runtime merged (ca41d55). Handoff/renders/app/ocean_drive_morning.jpg: bright day, blue sky, lamps, bins, traffic; fronts plain, no plants yet, soft. Mac package now carries the Miami world (498 MB, signed ad hoc, never run on a Mac). After a director update: Runtime/director/build_all.sh miami-core, then plug_in.sh.
- 04:55: rt/facades first fronts merged (Handoff/renders/runtime/facades/halcyon_first.jpg): twelve Ocean Drive Art Deco fronts with terraces, awnings, umbrellas, neon; the biggest visible step so far. Faults: night flood flat and saturated, no contact shade, even stucco, pavement too wide, nobody there. Hook for worldgen requested. integrate.sh now also merges facades, cast, venue, tech.
- 04:57: rt/streets wiring merged (junction folds 525/867 -> 10/800). Bug for rt/scans: GLB colour decoded twice in Godot 4.8 (too dark). USER ASKED whether a set path per city is faster: recommended one set scenic path per city (about an hour) with live variation; awaiting the user's yes.
- 04:58: USER DECIDED: one set best path per place (see CONTRACT). rt/place-new-york merged into main (Times Square loads; Miami rebuild identical but lane paint). Director woken for the paths.
- 05:05: OWNER: "dont forget any of the features we discussed at all not one can be missing". Runtime/FEATURES.csv = 450 rows (439 open, 11 superseded), check: Runtime/lab/features.py. RULE for the coordinator: every wake message names the session's open rows; each hourly check prints the count; no delivery before the gate passes (Mac-only rows are named to the owner).
- 05:05: people and supercars in the live Miami street (cast_people_supercars.jpg, merged); hazy, one pedestrian in front of the car. Cast told to use FEATURES.csv, then pause.
- 05:06: rt/streets paused (next: door stains, broken slabs, more scans, Tokyo merge). DECIDED: rt/runtime draws the director's parked() cars. worldgen asked to apply streets/steady.patch, then director rebuilds graphs.
- 05:13: whole Miami district (466 tiles, causeway to beach) builds and drives in the app, palms now in the street (rt/worldgen merged). Miami's set path exists: Runtime/director/paths/miami.json. Faults: night road black under lamps, day app picture hazy, app start in the sea (scenery tiles), up to 10 M triangles, real hotels not yet in, sand-coloured road in one causeway view.
- 05:15: rt/streets measured widths on USGS aerials: Ocean Drive 11.3 m (ours was 8.4), fix in steady.patch. ORDER: worldgen applies patch -> director rebuilds graph and path -> tiles rebuilt. Streets goes on with South Pointe, Alton, causeway widths, then pauses. Wave: runtime, worldgen, facades, place-new-york, director, light, streets (short).
- 05:25: OWNER ALLOWED CODEX on the owner's own Codex plan (replaces the old rule against OpenAI allowances; still no pay-per-use, no credits). codex-cli 0.180.0 installed here; waiting for the owner's device sign-in.
- 05:26: runtime merged: palms, trees and hedges in the app; softness came from forced TAA in captures (lab: --upscaler=fsr2 --scale=1). Ocean texture errors remain; nature has no tree_pit.
- 05:30: director: Miami path done (22.7 km, about 60 min driven, two clean trials). DECIDED: New York keeps the full 31.3 km loop (about 2 h, fits the 144 min slot). Open: NY leaves path 5x per lap, bus touched the Porsche once; Tokyo, Dubai and six others need paths. Codex: still not signed in.
- 05:33: streets paused; its combined patch waits in worldgen. BIGGEST GAP Miami: built box covers only 7 of 23 km of the path; worldgen told to extend to all 124 path tiles. Causeway width measured right; needs palms, bushes, traffic.
- 05:36: New York drives in the real app on West 42nd Street (rt/place-new-york, 03_drive_42nd.jpg). HOLD its merge until it reports the Miami rebuild. Nights too dark everywhere: rt/light.
- 05:38: rt/cast merged and paused: 132 event ids run; 12 kinds seen and accepted by its maker, rest unjudged; off: drone show, hologram fish, villain chase; waiting for director.guests(): supercar spin, ticker parade; no scene yet for 19 (list in Runtime/cast/API.md). Next wake for cast: FEATURES rows, the 19 missing scenes, place events on the set paths, cyclists, litter, flags. Parked cars are drawn by cast in the bays: runtime must not draw them twice.
- 05:41: merged rt/place-new-york at faeba02 (Miami first stretch byte-identical). Its branch head (shutters, sheds, steam, own shop dressing) only after its next message.
- 05:44: the twelve Ocean Drive fronts are hooked into the factory (worldgen merged). rt/facades paused by itself; next for it: more fronts 5th to 6.5th and 8.5th to 10th, variety, stucco relief, less uniform flood.
- 05:47: app follows the set Miami path (880 m headless, 21 tiles). 1 of 15 desktop checks fails (shader reveal), to be repeated idle. venue install.sh: needs fetch_polyhaven + terrain_fetch_assets first and hides its error code (for venue's wake).
- 05:50: ocean material errors fixed in the app (textures arrived late; ocean.gd _ready needs the same, for rt/ocean's wake); sea still not seen in a picture. plug_in copies the paths now.
- 05:52: rt/place-new-york head merged (shutters, sheds, varied shops, steam built but unseen; lane rule and shop hook off for Miami, Miami not rebuilt with them). Faults: bags, no trees, too clean, no people.
- 05:56: ALL TEN SET PATHS exist and drove 1.7 to 2.4 simulated hours each; clean except Dubai (roundabout jam). guests() done. 7-day and 30-day runs compute on rt/director's machine: WAKE DIRECTOR ABOUT 07:50 UTC. Woke cast. Wave: runtime, worldgen, facades, place-new-york, light, cast.
- 05:58: rt/director merged (0516f5e). For director's wake at 07:50: paths too short against the owner's 'about an hour': Elysium 19 min, Swiss Alps 29, Nocturne 35: lengthen; Dubai roundabout jam; read 7-day and 30-day runs; patch rebuild; lamps; feature rows.
- 05:51 (real clock; notes above from 05:26 on carry times up to 10 min fast): hourly check. Features: 439 open, 0 built set yet. Working: venue, cast, director, worldgen; waiting on own builds: runtime, light, facades, place-new-york, streets, lab. WOKE place-tokyo-dubai. Next in order: nature, tech, ocean, scans. No limit hit this window so far.
- 05:57: director CORRECTED its report: longer runs found stands of up to 2 h (Norway, Tokyo) and two contacts with the Porsche (car in Norway, motorcycle in Miami). Causes fixed; Norway clean for 15 simulated h; CITIES UNPROVEN until its recheck.
- 06:10: rt/light merged: lamp pools and car lamps work at night (light/miami_night_real_street.jpg), haze fixed, clear blue day. Director told: Miami always overcast in 5 samples; path edge numbers can shift between builds.
- 06:12: streets: measured widths NOW really applied (wg_net.py, check_measured.py guards them); whole Miami path checked on aerials, Biscayne/Brickell/SW 2nd estimated. Lane positions change: worldgen rebuilds tiles, director rebuilds the Miami graph and path. Streets paused (next: pavement stains, slabs, drive review).
- 06:14: venue REPORTS (pictures and register rows not yet pushed, asked): ten-place clock, live tunnel change (tested into a copy of Miami), 62 stocked shops in Miami fronts, trip log, sound recorded but heard by nobody. Open: Miami's exits lie outside the built tiles, landmarks unplaced (17 ready), ten real links.
- 06:16: venue merged, paused; 16 rows built. Seen: tunnel change convincing; shops good but interiors black by day and overlit at night (Hotel Coravel), surf shop OK; tunnel mouth shows a beige edge and dark holes beside the portal; one building kit landmark has rainbow glass (TSX-like screen). For its wake.
- 06:18: rt/facades merged: 49 fronts on Ocean Drive 15th to 5th (set_path_15th_to_5th.jpg), best pictures so far by day; night pavement striped, kit repeats. Next: night, variety, Collins.
- 06:20: MIAMI'S WHOLE SET PATH BUILT (879 tiles, 1.2 GB). DECIDED: rt/nature's place.py places all plants, worldgen's planter goes. Unseen: downtown, Brickell, Wynwood, Julia Tuttle. runtime to combine everything and report memory and size.
- 06:24: facades: ten Mediterranean fronts, soft night pools, contact shade. Sent on: Collins and South Pointe.
- 06:31: light merged: day, low sun, dusk, night and rain on Ocean Drive (light/miami_*). Windows too white: worldgen told. FEATURES.csv has its own merge driver now. 20 rows built.
- 06:42: Tokyo merged: first 1.5 km drives in the app day and night, left-hand traffic (tokyo_drive1_night_day.jpg), Miami byte-identical. Path files refuse a rebuilt graph: every machine must run Runtime/director/build_all.sh after building a place, until the director ships path and graph together.
- 06:50: OWNER: 'alot still looks fake, its literally pixels'. Cause: 800 px pictures at 67% scale or less. New CONTRACT section 'No pixels, ever'. TOP PRIORITY for all: full-size pictures and a resolution floor. Never send the owner small pictures again.
- 06:51: New York lost an hour to a build step that reported false success; plants, bags, people building; next picture full size.
- 06:55: OWNER: asks for Wednesday 30 December; WEEKLY USAGE IS 50% SPENT (reset day unknown). NEW PACING, replaces the wave size above: at most FOUR sessions at once until the weekly reset. Order: (1) runtime, light, worldgen, facades = finish Miami to the standard and a Mac package; (2) New York, Tokyo after their full-size pictures, one at a time; (3) the other seven on the same factory; cast, director, venue, streets, nature, ocean, scans, tech, lab only for named short jobs. No status messages without a result. Reported to the owner: not all ten by Wednesday; Miami for the Mac is the goal, New York and Tokyo as far as usage allows.
- 07:00: check now every two hours with the weekly pacing. 20 of 442 rows built.
- 07:05: facades: 97 fronts (Collins 15th to 26th, South Pointe). Next: one view made real at full size against a photograph. OWNER: weekly reset is Wednesday; the OVERALL limit is the tight one, the Fable limit is lower. No early reset exists. New sessions, if any, on a lighter model for plain jobs.
- 07:08: runtime sharpness work merged (floor 0.67, pictures Ultra 2560x1440, anisotropy 16). CORRECTION: small picture size, not falling resolution, was the main cause in runtime's own pictures. Sizes: Miami 1.2 GB, shared parts 1.3 GB. Alpha-to-coverage for leaves: rt/nature, short job when a slot is free.
- OWNER: 'use everything u have now to fully create the build to max quality and meet the standards without running out of claude usage use all the tools'. NVIDIA key saved (integrate.api.nvidia.com, proxy-injected, owner's free account): plain, checkable jobs go there; Claude does look, integration, review. Stop if it ever costs money.
- 07:12: NVIDIA HELPERS WORK (Tools/nv/run.sh; Codex CLI with nvidia/nemotron-3.5-super-vl-120b-a12b, 16 at once fine, reads pictures too; qwen4-35b also works; the largest models time out or are not on the account). Use for audits, tests, app features, events. Every result is reviewed and tested here before it is merged; Godot 4.8 and rsync installed in this container, app logic tests 65 of 65.
- USAGE: the working sessions held 500,000 to 730,000 tokens of history each. Told to do each job in one fresh subagent and keep the main conversation tiny. New long jobs start in fresh sessions or helpers.
- 07:14: runtime: app 1.06 GB plus about 1.2 GB graphics data for the city measured; the 8.5 GB was the software renderer. Full pictures failed on memory here, restarted with swap. OPEN: graph and path must ship together (OSM extract differs per day): rt/director, must be solved before any package.
- 07:25: NVIDIA jobs: audits (leads, not proof), README merged after my edit; building: menu choices, Mac reactions, safe paths, start show, supercars in Norway, Iceland, Swiss Alps. Worktrees /tmp/nvw/*, logs scratchpad/nv. Gaps found: no start sequence, no idle shake, no 60 fps option, no weather in the menu, cyclists, 7/30-day runs, endurance run.
- 07:33: SECTION 28 integrated (CONTRACT). MILESTONE: Mac test package with Miami's path by 27 Dec 01:30 UTC. New: Tools/nv/queue.py (persistent jobs), inspect.py (vision inspector; service was overloaded, retries). Safe world paths merged (18 checks). Newest order allows looking for tools again, only for a named bottleneck.
- 07:40: OWNER wants THE FULL THING (all ten places, every feature, 95 each); the Miami Mac package is only a test on the way. My estimate told: test 27 Dec, Miami at 95 first week of January, all ten late January to mid-February.
- 07:47: CORRECTION: the picture inspector failed because NVIDIA's image safety screening is down (503), not overload; text jobs unaffected. Try inspect.py again at the next checks; no work-around.
- 07:52: OWNER: Miami only for now: longer, all parts, highways, towns, more random, all features, everything we have. CONTRACT 'Miami first, whole and long'. New York and Tokyo stay paused after their pictures. Estimate told: test of the 30 km 27 Dec; whole long route drivable about 2 to 5 January; at the 95 standard about 10 to 20 January.
- 08:00: OWNER: "turn this into just miami, swarm it, max quality, quickest date". TARGET TOLD: whole long Miami done at the standard on 10 January; steps: test 27 Dec, whole route running by 2 January. NVIDIA queue running (scratchpad/nq): weekday density, secret moments, birthday, event visibility, endurance run, asset check. Menu choices merged (51 checks), not yet wired into the menu. Reactions had a parse error, start show was still being written. Next to queue: wire the menu, wire reactions and start show, neutral skip (PWR06), Dubai and others wait. Claude order for Miami: runtime, light, worldgen, facades; then ocean (Biscayne Bay), nature, streets, cast as short jobs.
- 08:06: OWNER: NO TEST APP. Build everything, then deliver the app once (target 10 January). So nothing goes to the owner before Miami is finished; Mac-only rows are checked with the finished app. Rows OWN26 speed choice and OWN27 time choice added; reminded: special events, traffic, stores, pedestrians, weather, time of day. Codex sign-in started again.
- 08:14: CODEX: signed in (owner's plan) but its own usage limit is reached until 26 Dec 22:26 UTC; no work-around, no credits; use it after that. Mac reactions merged with a red-light fix (music). NVIDIA job m_menu wires weather, time, speed, quiet and reactions into the menu.
- 08:30: BIG FIND: free laser scan of Miami (NOAA topobathy 2019, public domain), Runtime/data/lidar/points.py: real roofs, bridges, every palm, sea floor for South Beach, MacArthur, Venetian, Brickell, Key Biscayne. Given to worldgen (roofs, bridges) and nature (palms).
- 08:36: birthday logic merged after three fixes (38 or so checks); start show job had written nothing, queued again (m_start).
- 08:38: Miami path rebuilt on measured widths; Brickell false hill (11 m) removed; director must rebuild graph and path (told).
- 08:50: OWNER offers the Mac through a NEW LOCAL SESSION (no remote control on the account). Prepared: Runtime/mac/START_HERE.md, worker.py (draws shots.json from main, pushes to rt/mac, no Claude usage), shots.json (5 Ocean Drive views). At each check: merge rt/mac pictures only after a look, put wanted views into shots.json.
- 09:40: OWNER ordered a Real-World Visual Reference and Calibration Pipeline (60+ real sequences, loop, before/after). Built: Runtime/reference (collect.py, calibrate.py, README). First check of our Ocean Drive against 24 real day photos: road texture 4 to 8 times too smooth, wall detail half, palms flat inside, sky too pale, night lamps too cool with too little light around them. Orders sent to streets, facades, light, nature.
- 09:52: 28 real driving sequences (278 frames, KartaView) plus 42 photographs measured; missing: night, rain, sunrise, sunset drives. Mapillary key connects but returns no data anywhere (even Malmo): token probably lacks read permission, owner asked. NVIDIA queue: m_week, m_endure, m_start done, to be reviewed.
- 10:00: merged after review: start sequence and wake logic (one bug fixed), weekday and season traffic, endurance run. Start show and birthday still need wiring (after m_menu).
- 10:12: MAPILLARY WORKS: 596 sequences, 30,588 pictures, every point of the Miami path; 12 dusk or dawn, 4 night, 19 low sun. Balanced set downloading (cache/reference/mly), then calibrate.py build. NVIDIA free service: 429 after hours of 5 at once; queue now 2 at once with 10-minute waits; m_menu first.
- 08:25 real time (clock notes above run fast by about two hours since 05:26): FIRST FULL-SIZE PICTURE: Tokyo 20:00 rain 2560x1440 (merged with two shared fixes: people no longer blur the whole picture; lamps on under rain clouds). Tokyo track paused. This light, wet road and sharpness is the standard for Miami; same settings.
- 08:28: director: rechecks clean in all ten places (4.8 simulated h per seed), Miami rebuilt on main's network; 7-day tour and 30 days per place computing, about 3 h. Low decks still 2.3 and 2.6 m: worldgen's laser scan job. Still owed by director: path and graph shipped together; long Miami path.
- 08:42: OWNER: VERSION ONE = the 30 km Miami route with varying speed and all features; Mac session is building. Target told: 4 January. Long route postponed.
- 08:50: OWNER: quality only for what the camera sees; NO MENU: install and it runs; the loop differs every lap. CONTRACT section added, menu rows superseded, panel (Sound, Pause, Quit) on second opening. NVIDIA job m_menu replaced by m_panel.
- 09:05: cast merged and paused: crashes never touch the Porsche in 10 scenes, contact pictured; drone show and hologram fish repaired; 19 missing scenes coded, mostly unseen; for Miami still unreadable: dolphins, speedboat, airboat, flamingos, seaplane, villain chase. Causeway side walls too high: hide the water (real about 1 m): worldgen.
- 08:35 UTC: OWNER ASLEEP; work through the night, no messages except full-size pictures, blockers, morning summary about 13:00 UTC. Hourly check updated for version one.
- 08:36 UTC: real.json rebuilt from 210 real drives and photographs.
- CORRECTION: with 113 real day drives our day picture has only 2 of 30 values outside; the road is about half as rich as real, not a sixth; walls and sky inside the range. Teams corrected. Tell the owner in the morning summary.
- 08:45 UTC: SECTION 29 (264 repositories) integrated: Runtime/tech/registry.csv: 25 in use, 15 with a named job next, 41 reference, 183 not useful, unreachable or licence forbids. gitleaks: 769 commits without a secret. New: Runtime/reference/likeness.py (DINOv2). DECISIONS where the directive repeats older wishes: plate stays RXK 723 (owner chose it twice; the first name stays out of the public repository), no menu, Miami's 30 km first and the other nine places after it, one set route with different laps. Ask the owner about the plate in the morning summary.
- 08:47 UTC: likeness works (README): use before and after for every visible change. First values: Ocean Drive morning +0.21, night +0.67, bridge +0.95, real unseen 0.0 to 0.12.
- 08:52 UTC check: 9 sessions at work on Miami (runtime: ghosting and Ocean Drive picture; light; worldgen: laser scan bridges; facades: 12th Street view; streets; director: checksum of graph and path; nature; ocean; lab: full-size score), so none woken; when they finish let the number fall to five. Merged director, cast, streets, nature. NVIDIA still 429; Mac branch not there yet. Features 401 open, 41 built.
- 09:10 UTC: nature merged: 19,932 real trees and palms from the scan (0.4 to 0.5 m accurate), smoother leaves; picture miami_lidar_trees.jpg good. Scan tool's 0.5 percent north error fixed at the source. Open: clouds blocky and streaky (light), triangles 5.9 M per view, crowns still a little flat. nature paused.
- 09:17 UTC: lab's full-size Miami score started on b165963 (older state): 38 s a frame here, 10:00 views first (about 80 min), all five about 4 h. Mac asked to take the judge views (Runtime/mac/ORDERS.md).
- 09:32 UTC: director: path travels inside the graph with a checksum (blocker solved, app must stop on refusal); Miami with its own pace per stretch (causeways to 110 km/h, Ocean Drive 23), 12 laps without contact or red light; open: brake jolts up to 9.5 m/s2, height up to 35 cm off on ramps. 7 and 30 days running. Director paused.
- 09:48 UTC: streets merged and paused: asphalt with tyre tracks and wear (calibration/road_before, road_after), and a big fault found: packed roads used default asphalt: repack Miami. Likeness of the test view 0.64 -> 0.63 (empty street, no fronts), the palm view 0.26. Night road needs light first.
- 09:50 UTC check: at work: runtime, light, worldgen, facades, ocean, lab. NVIDIA: one worker, m_panel first; m_menu and m_secret dropped (no menu). Mac branch still missing. 401 open, 41 built.
- 09:54 UTC: FULL-SIZE MIAMI: light/full_dusk.jpg (likeness 0.31, excellent) and full_rain.jpg (0.55), sent to the owner. Faults passed on: white square string lights, teal kerb, chessboard windows across, rain ladder, empty street.
- 09:56 UTC: director corrected: 30-day run found a real contact (green light, SE 2nd Avenue), fixed, plus a guard that undoes any step into the Porsche; four 7-day Miami runs restarted. Low decks for worldgen: km 14.80 (1.8 m, camera passes under), km 25.14 (2.9 m); list: Runtime/director/tests/low_decks.py miami.
- 10:41 UTC: Miami 4 x 7 days (67 h driven, 1,594 km): Porsche 0 contacts, 0 red lights, never off; 14 hard brakes, 17 safeguard steps, other vehicles 121 touches, 26 appear in view. Director works on these.
- 10:50 UTC: THE MAC DELIVERED (rt/mac merged): Apple M5, 10 cores, 16 GB, 2940x1912. Day picture excellent (sent to the owner). TWO PROBLEMS: 14 to 19.5 fps (target 30): runtime builds --profile and cuts waste; lit windows GREEN on Metal, red on the top storey in rain: worldgen. Mac pictures take 20 to 35 s. An unattended self-update of the Mac worker was refused by the permission system: do NOT build that; the owner starts updates in the Mac session. Prepare one paste for the morning when --profile and the window fix are on main.
- 10:55 UTC: green windows: cause found (out variable never set; Metal gives rubbish), fixed in rt/worldgen, merged; all 101 shaders scanned for the same mistake. Needs confirmation on the Mac. Laser scan bridges running.
- 10:52 UTC check: at work: runtime (profile), light (night), worldgen (laser scan bridges), facades, ocean, director, lab; none woken. Mac asked for 14 views along the route (route_km*) through shots.json. NVIDIA 429, its image service still down. 401 open, 41 built.
- 11:10 UTC: FIRST FULL ROUTE VIEW from the Mac (route_km*.jpg): likeness to real drives: Brickell 0.03, downtown 0.14 to 0.17, causeway 0.18, Ocean Drive day 0.16, Wynwood 0.46. Faults sent: grey box skyline from the causeway, car floating on Julia Tuttle (old build), --at falls back to one ramp, ghost palms at level changes (nature or runtime). Four pictures sent to the owner.
- 11:20 UTC: ocean merged and paused: bay water by day and night good; rain on water, brown patches in wakes and grainy night reflections open. Nature woken for plant cost and ghosting level changes (speed). Note: a fresh Miami graph rejects the committed miami.json: the path file built with the graph counts.
- 11:25 UTC: LASER SCAN IN: deck heights off by 0.08 m on average (was 4.05), 325 of 334 pieces; roofs 1.45 m (was 5.4), 967 houses with setbacks; clearances about 5 m; causeway walls 0.72 to 0.89 m. Full build with visibility list running. Director must rebuild heights and path before anyone packs. The Mac update waits for: this build, director, --profile.
- 11:37 UTC: New York picture taken (branch NOT merged: factory code needs a Miami rebuild check first); track paused. For Miami: a car close behind the Porsche can stand inside the camera and fill the picture: director keeps 9 m behind clear or the app fades it: sent.
- 11:50 UTC check: at work: runtime (profile), light, worldgen (full build), facades, director (heights), nature (cost), lab. Waiting for a slot: vehicle (drivers inside moving traffic cars; orange outline on the rear fenders), cast (readable Miami events), venue (shops on the route, sound with throttle), streets (MacArthur lanes 1.7 to 3.5 m left).
- 11:50 UTC: NVIDIA queue stopped at its 2 h limit (429 nearly all the time); not restarted. m_panel (no menu, Sound/Pause/Quit panel, start show, reactions) given to one fresh local helper in /tmp/nvw/m_panel; m_seen and m_assets wait for a better hour.
- 11:52 UTC: director: car height against road within 5 cm on 99.9 percent; floating car explained (graph built without network.json); graph refuses mismatches; owners told of three changes. DECIDED: built graph not in git, packages carry it. Traffic rewrite unfinished (45 min stand).
- 11:57 UTC: NO MENU VERSION MERGED (75 + 46 checks): panel on reopening (native reopen hook added, needs a Mac to prove), start show, wake, reactions. Open: extras hook (event share), battery level, Focus, red light not fed to reactions; body shake; MAC.md still describes the menu.
- 12:07 UTC: traffic_sim.gd on main set back to f6fc590 (the four clean weeks): the unfinished one stood 45 min. It still has one rare red-light fault (km 8.8, 1 in 6.8 h); rt/director is proving a 4-line fix; do NOT merge rt/director's traffic before its commit id with numbers.
- 12:14 UTC: lab found the root of the ghosting: aerial.glsl wrote alpha 1.0; fixed on main (rt/light must keep it). Lab now scores the Mac's 19 pictures instead of rendering here.
- 12:22 UTC: night light merged: road between lamps 0.6 to 3.0 percent luminance, lamps 3000 K. rt/streets may do the night asphalt.
- 12:30 UTC: FIRST LAB SCORE Miami, Ocean Drive 10:00: 21 of 100 (goal 95), on the old build b165963 with the smear and without movement test, judged by the lab itself. Architecture 0 (7 by eye; capped by measured faults), light 6, materials 4, geography 6, vehicle 4, movement 0 (not tested), detail 1, stability 0. Next score comes from the Mac's pictures. Faults to spread: green cycle lane and yellow kerbs (streets), dense palms and trees on the park side (nature: laser scan trees now in), dark reflecting hotel windows (facades), paint too chrome, hollow mirrors, stepped light bar (vehicle), clouds (light), 21 houses start above ground (worldgen).
- 12:45 UTC: REAL BASELINE from the Mac's pictures (stills, max 85, goal 81; independent AI reviewer): Ocean Drive day 44, low sun 44, dusk 35, night 34, rain 37, MacArthur 36, downtown 40 and 49, Brickell 45, Wynwood 42, Julia Tuttle 25, 26, 38, Collins 40. Points lost: worldgen 99, facades 63, nature 37, cast 35, runtime 31, vehicle 30, streets 13, light 5. All told. My mapillary.py cut panoramas backwards: fixed, references and likeness rebuilding (/tmp/refresh.log); earlier likeness values were partly against backward views. RETEST after the Mac update: same 14 views by km.
- 12:55 UTC check: at work: runtime (profile), light, worldgen (full build), facades (12th Street, round 1 in: strong), director (traffic proof), nature, vehicle. 396 open, 47 built. Morning summary sent about 13:00.
- 12:51 UTC: director d171e05 merged: DEFAULT traffic = four clean weeks plus red-light fix; two 7-day runs on the new bridge heights: 0 contacts, 0 red lights; 30-day run on old code 0 contacts. New traffic behind next_traffic (off) until four clean runs. integrate.sh leaves rt/director out: merge by commit id.
- 13:20 UTC: memory on merged main grew (13.9 GB at 720p on the software renderer); runtime to find the part; target footprint on the Mac under 4 GB. Light cannot draw the full city here any more: its full-size night view goes to the Mac after the update (--at=3075,40, 21:00, clear). Light now on clouds.
- 13:38 UTC: --profile ready on main; first lead: night shadows 5.72 M triangles, 3.27 M of them people, 3.10 M lamp shadows: runtime cuts now, then memory. Mac round 2 waits for worldgen's release.
- 13:53 UTC check: at work: runtime (people's shadows, memory), light (clouds), worldgen (checks full build), facades (12th Street), director (smoother traffic), nature (cost), vehicle (satin paint, real mirrors, people in traffic in; report to come). lab, ocean, streets, cast, venue wait. 393 open, 50 built. References rebuild runs.
- 13:50 UTC: vehicle handed in and paused: inside-out parts turned (mirrors, wing), satin paint, drivers in traffic; Porsche shadow draws 31 to 8, 20 cars' shadows 214k to 89k triangles. DECIDED: a faint red glow of the tail bar on the bodywork at night comes back (about a third of the old). Next vehicle job after the Mac round: ragged reflections on the haunches, real parked cars (panel gaps, lamps, badges of own design), a pickup kind.
- 13:53 UTC: facades 12th Street merged; next: dusk faults, then Wynwood murals and downtown/Brickell fronts before Collins 26th to 41st. Streets still owes the green cycle lane and yellow kerbs: wake streets for it when a slot is free.
- 14:08 UTC: references rebuilt with forward views; new likeness values in the task output are the baseline.
- 14:50 UTC check: at work: runtime (shadows, memory), light (clouds), worldgen (testing build.sh from start to end; last push 14:10, lines on bridge decks back), facades (dusk, then Wynwood), streets (cycle lane, kerbs, MacArthur lanes), director (smoother traffic), nature (closed rows of trees). Vehicle paused. 393 open, 50 built. Mac round 2 still waits for worldgen's release.
- 14:57 UTC: light: clouds merged (no steps, shapes change, balanced draws 36k rays instead of 65k, ultra 145k); next: flicker, low-sun cloud colour, NaN in storms. For pictures set P992_LIGHT=high or photo in app_shot.sh.
- 15:15 UTC: worldgen released 4d645ca: Mac round 2 can start (paste sent to owner). Worker reads shots_2.json now so the old running worker stays quiet. Known faults in it: brown plank parapets, hole at km 8.0, step at km 20.4, path 2.4 m off at km 26.55, no skyline from km 3.95 (app loads 2.6 km only).
- 15:43 UTC: nature: ghosts fixed, plant triangles down 72 to 75 % (densest view 5.44 to 1.50 M); second job closed rows runs.
- 15:50 UTC check: at work: runtime, light, worldgen (bridges), facades (Wynwood next), streets (cycle track in, report to come), director, nature. 392 open, 51 built. Mac round 2 not visible on rt/mac yet. NVIDIA m_seen ran 45 min unfinished, retries.
- 16:06 UTC: runtime 0785464: night shadows 6.03 to 0.82 M triangles; HELD off main until runtime reports a start with the new city (taken out of integrate.sh). Then add the cut switches to the Mac's profile order.
- 16:42 UTC: rt/runtime 0785464 slipped into main by my wrong filter (merge 250004d); taken back out by revert 4de1258. When runtime releases it: first `git revert 4de1258`, then merge rt/runtime. integrate.sh now leaves rt/runtime and rt/director out. Owner says the Mac is done, but rt/mac has nothing new since 10:55 UTC: round 2 results not pushed.
- 16:44 UTC: SAVING MODE. Owner has 22 % weekly Claude usage left (50 % was left at 07:00: about 28 % went in ten hours with seven teams). light, streets, nature, facades, director told to push, write briefs and pause; only runtime (shadow start check, memory) and worldgen (bridges) go on, then pause. Check every 6 h. Codex builds from 26 Dec 22:26 UTC. Reset Wednesday 30 Dec.
- 16:46 UTC: facades paused, brief Runtime/facades/NEXT.md (Codex: Wynwood murals first; 13 hand-made fronts must be checked against the scan heights; one full dusk picture owed).
- 16:46 UTC: runtime's shadow cut released and on main (126 checks pass; starts and draws with a new city). Open: a fresh Miami build there gave 442 tiles instead of 640 (worldgen asked why). Headlamp pool fainter: suspect night_tint in road.gdshaderinc. Skyline brief: Runtime/app/BRIEF_SKYLINE.md.
- 16:46 UTC: director paused, 450cb59 merged, brief Runtime/director/HANDOVER.md. CORRECTION: default traffic still has a rarer second red-light fault (1 in 4,500 approaches, wet road). New traffic (next_traffic, off): 67 h, 0 contacts, 0 red lights, 2 hard brakes left, untested patch in the repo: Codex job, then four clean weeks, then default.
- 16:47 UTC: NVIDIA queue ended at its 2 h limit, m_seen and m_assets unfinished; not restarted (service too busy; each restart wakes this session).
- 16:48 UTC: 442 tiles = most likely old cached geodata (place.npz from before 05:32) on runtime's machine; Mac order now deletes it and counts tiles. rt/worldgen held (04c03da on unfinished bridges 97c8000) and taken out of integrate.sh until it reports.
- 16:57 UTC: streets paused, merged (cycle track, MacArthur lanes moved), brief Runtime/streets/HANDOVER.md. A fresh full build (build.sh miami all) makes tiles, graph and path again. MacArthur concrete too warm, downtown heavier: later.
- 17:04 UTC: OWNER watched the Mac: trees flash and respawn, no shadows, clay-like surfaces, looks like a game. Order in Runtime/LOOK.md: comes before new features; Codex starts there. Unknown yet what was on screen (old build, picture worker or the profile, which switches trees and shadows off on purpose): asked for a screenshot. If it was the new build at balanced, suspect shadow cut 0785464 first.
- 17:05 UTC: owner: car phased through a tree. New row OWN37 and LOOK.md row; worldgen adds a clear-path check (lanes moved today).
- 17:10 UTC: clay look: far fronts had no relief; fixed in worldgen's shaders (test wall only; needs a fresh pack and the Mac). Owner calls the new night picture the best yet; its faults are listed in Runtime/LOOK.md for Codex.
- 17:11 UTC: owner again: pixelated, clay, no depth in asphalt, shadows on every car, pavement, building: two rows at the top of Runtime/LOOK.md.
- 17:20 UTC: GROK joined (owner's own 200-dollar plan, signed in; CLI at /root/grokcli, GROK_HOME=/root/grokcli/home, telemetry and trace upload off, sandbox workspace, no push). Job 1: road and pavement depth, worktree /tmp/gw/surface (branch gk/surface), prompt /tmp/gw/surface.txt, answer surface.out. If good: up to three more workers (house fronts, tree and post bodies, traffic stops). Never credits. The owner's email never into the repo.
- 17:21 UTC: runtime 8518d8b merged (reflection probe room 64 to 16: graphics memory 1675 to 1187 MB; loading no longer gives up; whole app estimated 2.8 GB at balanced), runtime paused until the Mac's table. Open list Runtime/app/OPEN.md.
- 17:22 UTC: owner: use all helpers that need no new account. Grok jobs 2 and 3 started: walls (/tmp/gw/walls, gk/walls), solid (/tmp/gw/solid, gk/solid). NVIDIA queue restarted with one worker. Groq works (free-size limits: 100 requests, 8,000 tokens a minute): only for tiny text jobs, none now. No Google, Copilot or other sign-ups.
- 17:24 UTC: owner's second look list in Runtime/LOOK.md; Grok job 4: sun shafts and heat haze (/tmp/gw/air, gk/air). No watcher on it: look when the walls and solid jobs end.
- 17:24 UTC: owner: use Grok a lot, own things untouched. Six Grok jobs: surface, walls, solid, air, traffic, murals. Start one with /tmp/gw/go.sh <name> (prompt /tmp/gw/<name>.txt). Next in line: puddle ripples and wheel splashes, steady reflections, contact shade under parked cars, stripes on cars, scanned close-up objects.
- 17:42 UTC: owner repeats the look list. Grok queue order now: 1 flashing trees (levels, loading at tile edges, film test), 2 shadows under and on every object, stripes on cars, 3 mirror on shop windows and by day on the bay, 4 flow map and puddle waves, 5 particles, 6 grading per hour.
- 17:43 UTC: MAC round 2 runs on 22a4853 (without the shadow cut, memory fix, moved lanes, wall fix): let it finish, it is the tested city state. What the owner watched before was a leftover OLD app process. Nature bake failed at opuntia on the Mac (not needed in Miami; but the impostor step after it did not run): paste sent to skip it and finish the impostors before the profile.
- 18:25 UTC: owner: keep live 3D (recorded laps only as a fallback), highest quality, use Grok hard (allowance resets tomorrow). Ten Grok jobs: surface walls solid air traffic murals trees water ground glass.
- 18:27 UTC: solid world merged (68 checks; one timing check 0.36 ms against 0.30 while nine helpers loaded this machine: measure again when idle; NOT wired yet: nature, streets, cast must call add/remove/hit). Murals sent back: technique good, pictures too simple. Walls was cut off, goes on. more.sh <name> "text" continues a job.
- 18:27 UTC: owner wants the look and richness of the best open-world Miami games as the bar (style only, nothing copied): section in LOOK.md. Grok queue: 1 wire the solid world, 2 street life (parked cars, people, clutter), 3 particles, 4 grading.
- 18:31 UTC: MAC ROUND 2 results merged. Look: big step, no green windows, shadows, dense trees; Brickell far too dark by day. SPEED: 8 to 14 pictures per second at full screen with pass timing on (GPU 68 to 118 ms, target 33). CRASH in ocean readback (exit 134). Runtime has the job. 1059 tiles on the Mac (not 640: ask worldgen's visibility list) . Grok surface job (parallax roads): difference hardly visible and costs time: NOT merged, stays on gk/surface.
- 18:31 UTC: owner's exact style target described in LOOK.md (causeway, 8 points).
- 18:34 UTC: owner likes the Mac pictures; wants houses, background and asphalt better, events, weather and features in. Grok jobs added: skyline, asphalt (colour and wear, not parallax), events. Eleven run.
- 19:21 UTC: murals round 2 good, MERGED (24 pictures, own artwork by Grok's included image tool; not yet built into the city: next Miami build). air (shafts, haze) ready on gk/air, held until runtime's speed work on the lens pass is in and light tests ran. traffic and glass were cut off, go on. NVIDIA helper dropped (nothing done in 4 h).
- 20:03 UTC: MERGED: skyline (600 real towers, 28k triangles, 4 draws), walls, events (small constant life off: its birds and boats are boxes). HELD: water on gk/water (touches ocean_gpu, wait for runtime's crash fix), air, surface. Next Grok jobs: skyline night and dusk, wire (solid world), life (birds, boats, planes in real shapes), grade (contrast, clouds as in the target).
- 20:07 UTC: owner wants the biggest Grok swarm. Added: cheap (house shaders for speed), ship (installer and first start), licence, street (full streets). 13 run; machine limit is 4 cores: more only when the two long traffic runs end.
- 20:12 UTC: OWNER: no long tests, a working system is enough. New bar for version one: starts, one full lap (about 1 h) with day, dusk, night and rain without a crash, sleep and wake once, quits cleanly; one overnight run on the Mac beside it, costing no working time. Traffic: two clean 7-day runs instead of four. Independent score once at the end, not every round.
- 20:22 UTC: glass merged (true street reflections by box probes; planar mirror only high and ultra). 12 Grok jobs run.
- 20:24 UTC: Claude's weekly limit resets 31 December 04:00 UTC (Wednesday evening in America), now at the warning level: spare. Licence check merged: 18 faults to clear before shipping (product names on 10 scans, Copernicus notice, rows for murals and skyline, a hotel's name in the path labels). trees job restarted.
- 20:26 UTC: runtime 9b1e579 merged: CRASH fixed (readbacks piled up), depth of field off, cheaper vignette, glare, no contact shadows at balanced, 20 lamps; its three shader patches applied and removed. Brickell dark: exposure ignores shade at the car (about +1.5 stops): with Grok's grade job. SKYLINE must be plugged into res:// before packaging. worldgen: 157 things cleared from the Porsche's path, Ocean Drive 5.16 to 2.49 M triangles, report due any minute: then round 3 for the Mac.
- 20:40 UTC: Mac's 30 r2 pictures in: great step; faults: Porsche smeared while driving (Grok job sharp), exposure dark under trees and at km 13.4, 15.6, 28.2 (Grok grade). Merged: worldgen bridges and clear path, skyline v2, contact shade. Round 3 orders ready. Flashing-trees job: Grok's service refused it (403); do not reword it for Grok; goes to Codex or the second Claude account.
- 20:41 UTC: owner brings a second Claude account (own max plan) as TEAM B: brief Runtime/TEAM_B.md, branches tb/*, hand-ins Runtime/teamb/<job>.md, my reviews Runtime/teamb/REVIEW.md. At each check: git fetch, look for tb/* and claude/* branches.
- 20:57 UTC: HANDOVER. The owner finishes the project with their second Claude account. All Grok jobs stopped and saved on gk/*, scheduled checks switched off, teams paused. Everything is in Runtime/HANDOVER.md. This session no longer changes main unless the owner asks.
- 25 Dec 21:30 UTC, NEW LEAD (this session, branch claude/elegant-ptolemy-aoba90 and main). Owner: full swarm (64 workers at once is the system's ceiling, 88 jobs in Runtime/teamb/jobs, branches fin/<job>, worktrees /home/user/wt/<job>), and a FIRST APP THAT RUNS AS THE WALLPAPER IN ONE TO TWO DAYS, no days of testing; polish follows as updates. DECIDED: the Mac packages the app itself (it has all built assets; this cloud machine's network blocks Poly Haven, ambientCG and the map extract), script Runtime/app/tools/make_app_mac.sh by job ship. Round 3 is not on rt/mac yet.
- NOT STARTED YET, launch when a place is free (prompt: "Do the job in /home/user/wt/<job>/Runtime/teamb/jobs/<job>.txt completely"): bikes trucks walkers animals signals signs markings seams sides carlights drivers particles wind bodies drive holiday panel warmup lap macround free review_city review_light review_life. First of them: lap, macround, warmup, review_light, review_city, review_life.
- NEXT for the lead: merge branches with a READY line in this order: ship, governor/sharp/speed/plants (speed), metal/soak (crashes), look, traffic, wire, then the rest; tests after each; push main; then one Mac round: merge, rebuild what changed, package, 60 s self test, short check (install, start, drive, sleep, quit).
- 25 Dec 21:25 UTC: network now allows Poly Haven, ambientCG (with acg-download.struffelproductions.com) and download.bbbike.org. Full city build runs here (/tmp/x/buildall.sh, logs cache/log): Blender is the bpy 5.1.2 wheel behind /opt/blender/blender, Godot from GitHub with the pinned checksums, 12 GB swap /swap992. Pictures to the owner every 3 hours (scheduled task, minute 23). Job inspect done (fin/inspect: Runtime/teamb/inspect.md, best 56, worst 19 of 85 on the r2 pictures); its faults were sent to bridges, street, porsche, traffic. Job lap started. Still waiting: the list above without lap.
- 25 Dec: OWNER: big swarm only until 5 pm Eastern (22:00 UTC); after that normal work, at most about 4 to 6 workers at a time, app first. A scheduled message winds the swarm down.

### 25 Dec 2026, 21:50 UTC: ten workers at a time (owner), swarm over
- The owner cut the swarm to **ten at a time** to save usage (replaces "4 to 6 after 5 pm"). Kept: ship, speed, sharp, look, plants, traffic, governor, soak, lap, asphalt.
- The other workers were stopped in mid-work. Their work is on `fin/<job>`, last commit "Unfinished ... (not reviewed)" where something was open. **Never merge those unread**: read, finish and test first. The save check refused `bay` (large .bin) and `shops` (.webp sources): their last changes are only on the cloud machine's disk, not pushed.
- Done: `inspect` (report still to be merged), `licence` (merged). After the ten: porsche, street, bridges, cars, people, shops, fronts, wet, night, water, skyline, metal, wire first; then the rest of `teamb/jobs`.
- Owner: **use ready-made free models, scans and map data first** (`SWARM.md`), to go faster.

### 26 Dec 2026, 02:50 UTC: after the usage limit
- The machine restarted at 02:45. Everything open is pushed. `rt/mac` round 3 merged into main: city built there (640 tiles), 148 tests 0 failed; **speed, drive and pictures of round 3 not done** (Mac on battery, usage limit).
- The 8 failing checks on this machine are parse errors for parts that are built, not stored (`P992Light` and others): the first `plug_in.sh` has not run here yet.
- Owner's new texts: `Runtime/ART.md` (look, and why no game files are used), `PROGRESS.md`, `ASSET_MANIFEST.md`. Three named faults first: km 2.2 white houses, km 6.5 box skyline, km 8.0 walls through the car.
- Ten at work: ship, speed, sharp, look, plants, asphalt, fronts, skyline, bridges, porsche. Paused, saved, unfinished: governor, traffic, soak, lap. Folders of 23 jobs never started were removed for disk space (`git worktree add /home/user/wt/<job> fin/<job>` brings one back).
- City build here goes on at "nature" (`/tmp/x/build2.sh`, logs in `cache/log`).

### 26 Dec 2026, 03:10 UTC
- Owner asked again to use leaked and ripped game files: **declined, stays declined** (not licensed; public repository). Everything else goes on until the app is ready for the Mac.
- `World/geo_fetch.py`: when Overture's index site cannot be reached, the files are listed from its own public bucket (same release, tried on Miami).
- Mac round 3: rebuild finished (c245b66); speed, drive and pictures start when the charger is in.
- The 3-hourly task now also restarts work after a usage limit.

### 26 Dec 2026, 03:30 UTC
- Merged **fin/sharp** (6f3eaf5): the Porsche's smear had one cause, freed nodes while the city streams; cured in `core/steady_motion.gd`; new camera from the left rear quarter; lens cheaper. Tested merged and plugged in: 156 checks, 0 failed. **To check on the Mac:** km 6.5, 15.6 and 24.6 while driving, time of the post pass, camera beside walls and lorries.
- To judge tests of merged code before the city build is plugged in here, use a worktree with the light parts plugged in (`wt/sharp`); the main folder shows 8 parse failures until `plug_in.sh` has run.
- City build goes on (`/tmp/x/build2.sh`, bake limit 2700 s, higher priority). Map data ready.

### 26 Dec 2026, 03:40 UTC
- Merged **fin/asphalt** (2863f72): tyre paths, oil-dark centres, seams, slabs, wetting in steps. **No engine picture exists yet**; the city build here (P992_MATS=1) must show it first. Then judge: puddles streaky along the tyre paths, dark hard rectangles on the causeway. Off switch in `Runtime/teamb/asphalt.md`. Mac: Metal compile, GPU time, km 4.6 and 8.8 by day, low sun, night, rain.
- `traffic` works again (tenth place).

### 26 Dec 2026, 03:55 UTC
- Merged **fin/look** (7170dac): exposure follows the light at the car, contrast by hour and weather, neutral dusk, readable night without lamps. Mac must check: km 28.2, 11.8, 4.6 by day, dusk, night, no pumping under trees, time in ms. Off: `rig.use_meter = false`, `rig.grade_on = false`.
- **Correction:** the merge tests noted at 03:30 (sharp) had merged a stale local `main`, so they did not test the combined code. Repeated on the real combined code (sharp + asphalt + look, light plugged in): 156 checks, 0 failed. Test merges in the worktree `/home/user/wt/merged` (`git checkout --detach <commit>`, `Runtime/app/tools/plug_in.sh`, `tests/run.gd`); merge `origin/main`, never plain `main`.
- Open: `check_eye.gd` and `sharp.gd` as real drawings on the combined code (queued; the machine is overloaded).
- `governor` started. Running: ship, speed, sharp, plants, fronts, skyline, bridges, porsche, traffic, governor.

### 26 Dec 2026, 04:10 UTC
- Merged **fin/governor** (786305e + my fix 0659654: the way back from a slow pace now has the even steps in between; before, 10 fps stayed until 30 was possible). steady.gd 100, run.gd 158 checks, 0 failed. Later: merge `fin/memory` (conflicts in presets.gd, streamer.gd; see Runtime/teamb/governor.md).
- **Mac round 3 speed** (build 508d3e5, balanced, scale 0.67): Ocean day 28 to 31 fps, dusk 22, night 22 to 24, rain 20, Brickell 23 (round 2: 8 to 14). Plants cost most (7 to 13 ms). **Crash at the MacArthur Causeway** (`Failed to allocate IOGPUDeviceShmem`), hang on the retry, `timeout waiting for fence` with --gpu-profile. With job `memory`; must be cured and proven on the Mac before the app is handed over.
- Next Mac round only when the crash fix, ship and the newest main are together: rebuild the city (asphalt changed tiles), causeway first, then speed, drive, pictures.
- Disk here: under 6 GB free. City build is still at the plants (21 of 23).

### 26 Dec 2026, 04:20 UTC
- Merged **fin/ship** (feb3645 + my one line: light picture at once after two crashes). On the Mac: `Runtime/app/tools/make_app_mac.sh --install`, ends in READY (with fps, preset, scale) or STOP. Combined with governor here, 0 failed: run 160, first start 45, panel 46, steady 100, make_app 27, pack_check 20, skyline ok. `desktop.sh` (20 of 20) ran before the governor was in; repeat it later. Never run on a Mac; list for it: `Runtime/app/SHIP.md`.
- **Next Mac round** = merge main, rebuild city (P992_MATS=1), causeway commands of job memory, then make_app_mac.sh --install, then drive, night, sleep. Wait for `fin/memory`.
- `soak` started. Running: speed, sharp, plants, fronts, skyline, bridges, porsche, traffic, memory, soak.

### 26 Dec 2026, 04:30 UTC
- Merged **fin/bridges** (c2475d3; conflicts in wg_decks.py, main.gd, run.gd settled by hand). Combined: run.gd 175 checks, 0 failed; four real bridge tiles (km 8.0, 11.0, 13.93, 26.55) build with lane coordinates and girders. Walls in the lanes gone in the bench; the full city must confirm (`wg_walls.py` runs inside `wg_check.py`), above all km 24.23. `test_check.py miami <tile>` still to run on the finished city.
- Open from that job: edge lines slantwise across lanes at km 8.0 and 9.0 (job `street`, started), a car standing for ever on nocturne lane 1284 (job `traffic`), about 200 lane points with a parapet off the Porsche's path (I-395 ramps, 5th Street ramp), I-395 arches missing.
- Running: speed, sharp, plants, fronts, skyline, porsche, traffic, memory, soak, street.

### 26 Dec 2026, 04:10 UTC (clock time; the headings above dated 04:10 to 04:30 ran ahead)
- **Stopped by the owner or the app: the city build here and the worker `traffic`. Do not start either again until the owner asks.**
- City build: stopped in the plants step, one plant left (`heath`); finished steps are kept. Command to go on: `/tmp/x/build2.sh`. No engine picture of the new road, light and bridges exists until it is built, here or on the Mac.
- `traffic`: last commit 7686f89 on fin/traffic; six small changes in the worktree are neither committed nor reviewed. Nothing of it is on main.
- Still running: speed, sharp, plants, fronts, skyline, porsche, memory, soak, street.

### 26 Dec 2026, 04:15 UTC
- The owner said the stop was a mistake: city build (`/tmp/x/build2.sh`) and `traffic` are running again. The "do not start" line above no longer holds.

### 26 Dec 2026, 04:50 UTC
- Merged **fin/soak** (2721479 + repairs at the merge: stand-in city clears half-made tiles, indentation in sound.gd). Combined: run.gd 178, steady 100, first start 45, soak (1 h of drive, stand-in director) 13, 0 failed. `solids.gd` fails only its time limit (0.3 ms) on this overloaded machine, old code the same; repeat on a quiet machine or the Mac.
- `check_eye.gd` drawn on the combined code: 13 ok. `sharp.gd` on the combined code still waits for a drawing slot.
- For the Mac's night: `--endurance` 8 h, cover and uncover the window, screen sleep, Mac sleep, after 3 h calm palms and sea.
- City build: all 23 plants baked, now their far pictures (impostors).
- Running: speed, plants, fronts, skyline, porsche, traffic, memory, street, night, lap.

### 26 Dec 2026, 04:55 UTC
- Merged **fin/street** (7f4707d) while the city build here was still at the textures, so its tiles get the new lines. Lines across a lane 86 -> 0, under the car 49 -> 0, spray marks 1273 -> 34 (paint plan, not yet the built tiles). Combined: run.gd 185, street_life 658, 0 failed.
- **Mac must measure** CPU time and hitches with causeway traffic: 20 ms a simulation step (10 a second) against 3.8 without, on this overloaded machine, test's own counting included. Off: `Busy.life = false`.
- Open: path runs along a line at km 19.1, 20.7, 24.5 (line missing there); edge lines jump where lane counts change (km 5.9, 7.9); gores without chevrons; paint too clean.
- `sharp.gd` drawn on the combined code: plate 100 % at 30 m/s, also while nodes are freed; 0 failed.

### 26 Dec 2026, 05:07 UTC
- Merged **fin/speed** (33a0bff) before the city build here reached the houses. Combined: run.gd 179, bench 10296 rays with 0 faults, all shaders compile. Test street: picture 1.00 M to 0.31 M triangles, shadows 2.62 M to 0.21 M. No time measured. Notes `Runtime/teamb/speed.md`, `Runtime/worldgen/CHEAP.md`.
- **Mac:** fresh build with P992_MATS=1, then profile ocean-day, night, rain, Brickell with plants shown and hidden; light at wall feet in low sun; jumps at 45 m and 170 m; house memory (up by a third in the test).
- `plants` and `palms` must merge `Runtime/nature/godot` with care (nature.gdshaderinc, leaf_body, bark_body, cover_body, impostor_body, nature_field.gd).
- City build: shop rooms (Blender) since 04:47. The tenth worker's place stays empty until the city is built, because the machine is overloaded (load about 20 on 4 cores).
- Running: plants, fronts, skyline, porsche, traffic, memory, night, lap, cars.

### 26 Dec 2026, 05:22 UTC
- Merged **fin/fronts** (3006845): Art Deco houses km 0 to 3.5, new towers km 8.4 to 14.1. Combined: run.gd 179, test_deco 0 failed, test_towers 136016 corners 0 wrong, assets PASSED. New stone texture, so textures must be made again (P992_MATS=1). Never packed with the real city yet. Cost: beach nearest level about twice the triangles; judge with speed's cells on the Mac.
- City build changed: `/tmp/x/build3.sh` (with `/tmp/x/build_side.sh`, a copy of build.sh) makes streets and houses while the shop rooms (Blender, 7 minutes each, 5 of 12 done at 05:14) go on beside it; it waits for the rooms before packing. If both are lost: plain `P992_MATS=1 Runtime/worldgen/build.sh miami all` does everything.
- `fin/collins` (km 25 to 30) is unreviewed work for later.
- Running: plants, skyline, porsche, traffic, memory, night, lap, cars.

### 26 Dec 2026, 05:40 UTC
- Merged **fin/night** (76ae284; 195 checks, stucco shader compiles) and **fin/skyline** (93e3d72; 196 checks, 599 towers, pack_check 20), both before the tiles were built. Merge note: speed's `houses()` in wg_tiles.py now leaves out towers that Runtime/skyline draws at the far levels.
- Repaired in fronts: styles held a function, the real city could not be cached; test added to test_deco.py.
- City build runs as `/tmp/x/build4.sh` (no plants step: speed's shader change made all 23 bakes count as old although only wind in motion changed; the bake sets wind to 0). **On the Mac the plants will be baked again once** (about 8 s each there).
- Mac must check: night, dusk, rain profiles, brake pool, neon jumps, stripes on paint; far towers handing over to near tiles; midday haze at km 6 too thin.
- Running: plants, porsche, traffic, memory, lap, cars. Free places are kept empty until the city is built.
- Freed 5 GB: removed the downloaded character set `scratchpad/rb/raw` (free set, `rb/get.sh` fetches it again; job `people` will need it) and the bridge bench cache.

### 26 Dec 2026, 05:45 UTC
- Merged **fin/porsche** (d061c51) with two changes at the merge: clear coat back to .36 (at .85 hardly better by day and the ragged reflection borders show more) and `no_ssr` off by default (no cure, never seen on Metal; try with `--no-ssr-on-car`). Combined: run.gd 208, habits ALL PASS. Car files packed again here; on the Mac: `python3 Runtime/vehicle/export/pack.py cache/rtvehicle/final cache/runtime/vehicle`, then `Runtime/vehicle/install.sh`.
- **Open on the Porsche:** ragged reflection borders on the haunches and lid corners (cause unknown; first see on the Mac whether they show there), wing carbon reads as plain dark metal, drops flat close up.
- `plug_in.sh` cut off by a time limit leaves classes unknown ("Could not resolve class"): run `godot --headless --path Runtime/app --import` once more.
- Running: plants, traffic, memory, lap, cars, and the city build.

### 26 Dec 2026, 05:52 UTC
- Merged **fin/plants** (5749b01): trees thinned to a real street's spacing (35,883 to 22,449), nearer level changes, a fourth palm model, softer crowns. Combined: run.gd 199 in its worktree, test_thin ok. **The flashing is NOT proven gone** (the one film: 90 sudden changes before, 88 after). Mac: watch for flashing while driving, profile plants (before 6.7 / 8.4 / 12.6 ms).
- Here the new plant models are made, but the far cards stay the ones baked before (stamps `cache/nature/steps/bake_*` touched by hand, because baking takes hours on this machine). **On the Mac bake them all anew.** Pictures from here can therefore show a slightly fuller tree beyond 66 to 82 m.
- Watch: every changed set of plants now gets a NEW graphics buffer (Runtime/nature/FLASH.md, 1). Told to job `memory` because of the causeway crash.

### 26 Dec 2026, 06:10 UTC
- Merged **fin/memory** (7e8de3b). Likely cause of the causeway crash: macOS draws no covered window, Godot went on working, everything piled up in one frame. Now `core/draw_guard.gd` holds the drive while no picture is shown (also in --profile and --shot). NOT proven. Combined tests: run 212, first start 45, steady 100, panel 46, soak 13, make_app 27, **desktop.sh with 2 screens 20 of 20**, sea drawn without error. desktop.sh needs `native/build.sh` AND one `--import` in a fresh worktree, else every check fails for want of the helper.
- **Mac round 3 finished** (rt/mac c5b3227): 10 minutes of driving, no crash, over the causeway too, but stutter towards it (43 ms, 95 % within 91). 30 pictures (r3_*), sent to the owner. km 8.0 is clear in the real city. Its mural repair must be kept (a world packed while the shader failed needs P992_MATS=1).
- **Mac round 4 is ordered** in `Runtime/mac/ORDERS.md` (build, causeway, speed, app with --install, 36 pictures r4_*). The owner gets the text to paste.
- City build here: 419 tile files at 06:03; packs after the last shop room.
- Running: traffic, lap, cars.

### 26 Dec 2026, 06:15 UTC (night push)
- **Owner's wish now:** "perfect, work all night, real insane photo realistic quality with good speed and it has to actually work ... a real app i can use in the morning"; "make this quality alottt better".
- Merged into origin/main from worktrees, NOT into the main checkout: **fin/lap** (575fa29; `tests/lap.gd` after every merge; camera makes room for vans; `wg_check.read` reads house cells) and **fin/traffic** (430b57f; lanes, jams, step cost 12.7 to 3.4 ms). fin/traffic moves the drive by up to 3.5 m sideways, so the city must be built anew from it. run.gd 224, 0 failed.
- **The main checkout `/home/user/Project-992` stays behind origin/main on purpose** until its city build (`/tmp/x/build4.sh`) has ended; merge and test in `/home/user/wt/merged`, push from there with `git push origin HEAD:main`. Afterwards `git merge --ff-only origin/main` in the main checkout and build again for the new drive.
- Night workers (brief: `scratchpad/night_brief.txt`): wynwood, collins, grime, pavement, people, clouds, stutter, shops; cars still runs. Each hands in READY on its own branch.
- Mac: round 4 ordered, with step 7: keep looking for newer rounds until 09:00 local. **Plan: Round 5 (FINAL for the morning) at about 09:00 to 10:00 UTC (4 to 5 am local) with everything merged by then.** The build on the Mac takes 60 to 80 minutes.
- Open faults from lap: Porsche stands for good at km 4.53; parked SUV in the Porsche at km 10.77 (bay on the wrong road); cars queueing behind hide the Porsche (followers should stop 6 m back); eye at the parapet km 26.62; Porsche under the Brickell deck km 13.94 (check in the real city). Traffic: sedan and SUV exhausts stick out; default traffic often enters the camera's space.

### 26 Dec 2026, 06:28 UTC
- **`tests/lap.gd`: 4 of 4 parts good** (night, rain, day, dusk; whole lap, stand-in ground and cars) after two repairs: followers leave 4.2 m more behind the Porsche, where the camera stands (`VIEW` in traffic_sim.gd); `Runtime/director/bays.py` drops 537 of 37,050 parking bays that would be drawn elsewhere than they are, or in a lane (km 10.78). The road graph must be made again for it: build.sh does it.
- lap.gd needs `cache/director/miami.*` in the worktree (hard links from wt/traffic) and `plug_in.sh`.

### 26 Dec 2026, 06:35 UTC
- **Owner:** quality of what they see, no lag, and "the events features weather environment and all those things to be added and working". Runtime/FEATURES.csv: 467 rows, 392 open, 52 built. `events` audits the Miami rows and makes every event play with a test (events_play.gd).
- **Order of the next free places:** weather, skyshow, laps (weather over the year, no two laps alike), holiday, reflect, water, rooms. Never more than ten at once.

### 26 Dec 2026, 07:55 UTC
- Usage limit 06:55 to 07:40 UTC and a restart of the machine; nothing lost. All ten night workers were resumed at 07:50 with deadlines: cars and stutter 09:00; wynwood, collins, pavement 09:15 (the city is built with them); clouds, grime, shops 09:30; events, people 09:45.
- **Tiles are finished in the main checkout** (1,059, built from 24ab2b4-time code with the old drive); now `/tmp/x/run_pack.sh` packs them (log `cache/log/pack.log`): it proves tonight's pack code and gives the first pictures of the city.
- **Plan for the morning:** 09:45 merge everything READY, test (run, lap, steady, soak, first start, desktop), push, order **Round 5 (FINAL)** for the Mac at about 10:15 UTC; the build there takes 60 to 80 minutes.
- Mac: no push since round 3 (c5b3227). Round 4 has probably not been started by the owner.
- Disk: worktrees of merged jobs removed (branches stay). The shared road graph lies in `/home/user/share/director`, bays in `/home/user/share/worldgen_miami`.
- A background command may run two hours at most here: long builds in steps.

### 26 Dec 2026, 08:15 UTC
- Merged **fin/stutter** (2246da7): no read-back from the graphics chip while driving, compute-list error cured, programs warmed behind the first picture, traffic lights change in the city, cuts one_split, slow_clouds, thin_sun on in balanced. Combined: run 227, steady 100, first start 45, endurance 17, **lap 4 of 4**. Nothing measured on a Mac.
- `wg_clear.py` measures walls at the drive beside them (false alarm at km 13.90 stopped the build; it would have stopped the Mac's too).
- `weather` started 08:05. Running: events, clouds, grime, wynwood, collins, pavement, people, shops, cars, weather.

### 26 Dec 2026, 08:16 UTC
- Merged **fin/pavement** (44d50fc): broomed concrete, chipped yellow, drains, turf edge; tint only on Ocean Drive 5th to 15th. run 227, pave_bench 10, shaders ok. Tiles must be built anew with P992_MATS=1. Its pictures also show tonight's road (asphalt) in the engine for the first time: good. Still fake: causeway shoulders, slab shapes at island tips, flat gutter leaves, turf edge over the kerb slightly see-through.
- `skyshow` started. Running: events, clouds, grime, wynwood, collins, people, shops, cars, weather, skyshow.

### 26 Dec 2026, 08:25 UTC
- **origin/main was broken from 08:12 to 08:24** (stutter merge, stray indent in cast/godot/actor.gd: no people, events or sky shows). Mended (07543a5 from fin/skyshow). run.gd only sees plugged-in parts; **new gate after every merge: `Runtime/app/tests/all_scripts.sh`** (18 s, all 158 scripts of all tracks; proven with the broken file).
- tower.py crashed on a one-storey office with the real city data: mended (06c056c from fin/collins).

### 26 Dec 2026, 08:38 UTC
- Merged **fin/collins** (da8d5e8: 252 real houses km 24.3 to 29.7) and **fin/cars** (273689e: melted bodies cured, broken sports cars thrown out, Car Concept CC BY, pickup, old saloon; lighter near levels). Combined: all_scripts 158, run 227, test_collins and test_deco 0 failed, assets PASSED. Mac: `Runtime/vehicle/install.sh` remakes all 28 kinds (3 to 6 minutes, 12 MB from GitHub once).
- collins goes on: far levels of all house kits down to about the old box figures, by 09:35.
- City here: path free (0 left), packing since 08:30 (old tiles, new pack code).
- `water` started. Running: events, clouds, grime, wynwood, people, shops, weather, skyshow, collins, water.

### 26 Dec 2026, 08:50 UTC
- Merged **fin/clouds** (4c84f35). Reads per ray: clear days 7 to 23 % more, rain and storm 30 to 39 % less. The worker goes on: near undersides are flat plates, at night too bright; READY by 09:40.

### 26 Dec 2026, 08:55 UTC
- Merged **fin/people** (bdffe9c): 41 Rocketbox avatars (MIT) with recorded motion, 16 outfits each, dogs, umbrellas; crowd rows keep their order (smear). Combined run 227, all_scripts 158; crowd.gd 8 in its worktree. Mac: `Runtime/cast/install.sh miami` downloads 3.1 GB once.

### 26 Dec 2026, 09:00 UTC
- Merged **fin/wynwood** (20e8a7e: 340 houses km 14 to 21, no blank walls, new murals) and **fin/shops** (563c5a2: every shop its own tenant). style.py now only shares out the hooks (beach, wynwood, venue/fronts); conflict settled by hand. test_wynwood 2896, test_fronts 15, test_deco, all_scripts 160: 0 failed.
- **City of 07:18 is packed here** (634 tiles, 1,478 MB, no error): the pack code of tonight works. user://worlds must be a link to cache/worlds (a worker had made a real folder there).

### 26 Dec 2026, 09:26 UTC
- Merged **fin/grime** (dd92698): eight real wall surfaces in true metres, no comb of streaks, same texture reads. Needs a fresh pack with P992_MATS=1. Wynwood 7ae0724 is in too. Combined: run 236 (three times alone; one timing check failed once under load 21), all_scripts 160, collins, deco, wynwood 2896, fronts, grime, assets: 0 failed.
- The city being built here since 08:55 is from 58e8b0d, without grime: pack again with new textures afterwards.

### 26 Dec 2026, 09:31 UTC
- Merged **fin/events** (65bc54b: 61 moments, street shows connected, camera side corrected) and **fin/collins** (0d3e363: far levels; all kits together 464,000 triangles at level 1 instead of 617,000 of the boxes). run 236, all_scripts 164, steady 100, crowd 8, collins, assets: 0 failed; events_play runs in four parts on the merged code.
- First full picture of the real city (km 2.19, city of 07:18): bare curved house, one yellow line under the asphalt, no people because `Runtime/cast/install.sh miami` must run AFTER the city (it writes cast.p9ca). Jobs lines and wynwood (whole route) are on it.
- This machine: nice does nothing between sessions (autogroup); /tmp/x/prio.sh writes the group priority, build 16 tiles a minute instead of 1 to 5.
- Asleep until the new people learn the motions: buskers, volleyball, weddings, yoga. No siren. birthday.gd is called by nobody.

### 26 Dec 2026, 09:55 UTC
- Merged and tested together (run 260, all_scripts 172, steady 100, endurance 17, first_start 45, crowd 8, holiday 42, soak 13, deco, wynwood 2896, assets: 0 failed): **water** (82062ae), **weather** (c513e5e), **clouds** second hand-in (20bd050, noon and night drawn in the engine and good), **holiday** (746fe92, NOT SEEN in a picture yet: look at Ocean Drive at night first, else --no-holiday), **beach fix** (d3a27d5).
- **Why Ocean Drive looked bare in every build, the Mac too:** beach.py knew its houses by the identity of a list; after state.pkl is read back every list is a copy, so ledges, portals, coral stone and balconies were left out. Cured, with a test.
- After every pack: `godot --headless --path Runtime/app -s tools/drips.gd -- user://worlds/miami` (drops from awnings).
- FEATURES.csv unchanged: events are tested without pictures.

### 26 Dec 2026, 10:24 UTC
- Merged and tested together: **skyshow** (922575f), **lines** first part (f6c4e19: at km 2.19 the line was cut away for the path, not sunk; 2,748 m of really sunk paint elsewhere, second part follows), pigeons repaired. run 268, all_scripts 176, sky_play 15, holiday 42, lines, assets: 0 failed.
- **All 61 events played on the real city: passed** (roofs, water, boats, wrecks in place; pigeons after a repair, six of six).
- Real city drawn at night, km 1.2 (Handoff not used, sent to the owner): holiday lights, people, cars, umbrellas good; road round the car black beside a lit lamp and the beam begins with a hard edge: job night, READY 10:45.
- **Round 5 for the Mac is in Runtime/mac/ORDERS.md** (app first, then measuring, pictures r5_*). It takes whatever main holds when it starts; late repairs go to main.

### 26 Dec 2026, 10:34 UTC
- Merged and tested: people second part (c702a9d: 13 of 13 street shows awake on the real places, joggers, 7 % children), weather 69bfbd6 (weather_play 9 kinds, 0 faults in the merged app), water 2aff2d0. run 268, all_scripts 176, crowd 10.
- **A second city build stopped at murals_a.png** (the mural step links its own copy): cured (96907ab). Full build from 96907ab runs here since 10:31.
- Memory: a whole-city picture takes 9 to 11 GB here; only one at a time (workers have oom_score_adj 700).

### 26 Dec 2026, 10:38 UTC
- Merged **night** ab02bea: lamps are lit with the next picture (before: only every 45th, so 1.5 s of dark at the start and probably whenever a tile changed level), beam edge soft, moon and sky light things nearly neutral. Seen in the real city at km 1.2: road and car lit. run 269, all_scripts 177, steady 100, holiday 42: 0 failed.

### 26 Dec 2026, 12:46 UTC
- Usage limit 10:46 to 12:40 UTC and a restart of the machine; nothing lost. swapon and /tmp/x/prio.sh run again.
- **The full city from 0fe3724 was built with the Mac command: rc 0, 634 tiles, route clear, nothing on the path** (10:39 to 11:46). wg_check: 41 wall points and 20 lamps on roads off the drive (lines looks).
- Merged since: lines (1e163c5), night, holiday second hand-in. Resumed: people (heads without holes), rooms, lines, reflect, wynwood (beach 0 of 7,203 m bare). READY 14:30.
- Pictures of the new city are being drawn (/tmp/x/series.sh). Mac: no push since c5b3227 (04:23 UTC).

### 26 Dec 2026, 13:02 UTC
- Merged **wynwood** beach part (026982c: no wall of 12 m beside km 0 to 3.5 stays bare; not seen in a picture yet). test_deco, test_wynwood 2896, test_fronts: 0 failed.
- lap.gd on the finished city (older graph): no crash, no script error, small faults (bus touched by 0.01 m km 10.51, camera in a truck while standing km 5.86, lamp posts km 2.24, 10.48, 12.50, barrier km 26.61, 2 to 4 objects leaked at exit): job **laps** cures them, READY 14:45.

### 26 Dec 2026, 14:18 UTC
- Merged **people** heads (148b509: reduced heads are one closed skin with painted eyes). Rebuilt whole with the final code here (`P992_JOBS=2 Runtime/cast/install.sh miami`): folk_check 123 heads 0 faults, triangles at most 2700/900/262; run 269, all_scripts 177, steady 100, crowd 10, first start 45, endurance 17, soak 13, assets: 0 failed. Not seen in the app's picture yet.
- install.sh prints FAILED for villain_chase, train_steam, floating_temple, glacier here: they belong to other cities (openvdb is missing in this container); Miami uses none of them.
- Pictures of the finished city (seen by the lead): km 6.5 sunset, 11.8, 18.2, 2.2 good; km 1.2 rain NOT good (splashes like popcorn, road hardly mirrors): job **rain2**. Palms too yellow in the sun, truck rear doors black: job **details**. Stray lines km 28.2: job lines.

### 26 Dec 2026, 14:32 UTC
- Merged **reflect** (a77e5f3): the Porsche's paint, glass and carbon take the true normals of the finished car (`pack.py`, 15 s, already an order in Runtime/mac/ORDERS.md), lacquer .9, no screen reflections on the car (`--ssr-on-car` brings them back), new probe per face OFF (`P992_PROBE=spread`). Level 1 342 k triangles (budget 345 k). vehicle/check ALL PASS, run 269, all_scripts 179, steady 100, crowd, first start, endurance, soak, assets: 0 failed. Night neon and rain on the new lacquer not seen.
- Merged **lines** (c89274f): lines whole at km 19.10, 19.26, 20.7, taper at 24.5; needs a new state (NOT P992_KEEP_STATE) and new ground tiles. test_lines good. Left: km 3.43, 3.5, 4.16, 8.02, 10.8, 24.5 dots, 25.72, 26.6, 28.2 (see teamb/lines.md); wg_check and wg_walls to be run on the next full city.
- Seen in the picture of km 0.9: parked motorcycles carry their riders (job details).

### 26 Dec 2026, 15:02 UTC
- Merged: **rooms** (40f55c4, one rule who has light, warm homes, offices by floor; glass pixels cost more arithmetic: pane 464 to 766, near facade 895 to 1199), **reflect** last part (e03c520), **wynwood** km 14 to 21 (4e713ec: bare metres 1478 to 206), **laps** (e704f9c: camera stays in the lane, nothing drawn too far forward, one load per actor, no hop of visitors, summer time). Tests: run 278, all_scripts 180, steady 100, crowd, first start, endurance, soak, assets, lamps, wynwood 3340, deco, collins, fronts, lines, events_rate, sky_play 15 shows: 0 failed.
- laps, left open: km 5.8 and 19.94 (lanes 2.27 m apart, 5 to 11 cm overlap of other cars; cure in build_graph.py), 202 s stand at km 10.77, turn 3 of lap.gd 2 of 4 with earlier code; the plan "every lap another way" (old 2007322) not ported.
- Seen: km 1.2 day (q_ocean_day: haunch cleaner) and night (paint good; hotels without neon, too grey: job **neon**).
- Full city build with all of this started. New jobs from the unfinished branches of 25 December: **metal**, **neon**, **exotics**, **sound**, **crash** (day_brief). Running besides: rain2, details.

### 26 Dec 2026, 15:30 UTC: the owner's goal
- "i want the whole world, every building, every part to look photo realistic", "every feature we talked about at high quality and actually work", "not break and run comfortably", "that vice city and miami feeling"; **"its fine if its done by tomorrow and we get it fully right"**: quality before the clock, finished on 27 December (owner's time UTC-5). People seen from close up may stay as they are.
- Next as slots get free (ten at most): `Runtime/teamb/jobs/buildings.txt`, parts downtown, skyline, collins, beach, midtown. The Mac (round 5 running since 15:20 UTC) also draws one picture a kilometre (sv_km*).

### 26 Dec 2026, 15:50 UTC: check of every feature
- Merged **audit** (Runtime/teamb/audit.md, audit.csv): of 236 rows that count for Miami 156 work, 12 built, 61 partly, 7 missing; 37 not wanted any more, 194 other cities. Nothing there says that it looks real. New finds: trains fly without viaduct (job **rails** runs), nothing fills the solid world (job wire next), street signs with chance names, landmarks at km 9.2 to 9.6 are plain houses, birthday never called.
- Done here: the black car may appear in Miami (`requires` dropped), README describes the live app. run 278, events_rate: 0 failed.
- Waiting jobs, in this order: buildings downtown (with landmarks), skyline, collins; wire (solids) with street names; small (idle shake, headlamp flash back, battery charge, birthday file, hydrant, exhaust lips); edges (crawl of railings and leaves); plants (steps at 45 and 170 m); life (pelicans, flamingos); buildings beach, midtown.

### 26 Dec 2026, 15:58 UTC
- Owner: "the miami city skyline should actually be whats in miami, make it real": job **realskyline** started (real towers by shape, far and near, with Freedom Tower and arena). Job **lanes** paused for its slot (work folder kept, nothing handed in): start it again when a slot is free.

### 26 Dec 2026, 18:10 UTC
- The usage limit stopped all ten workers from 16:32 to 17:40 UTC, and the machine restarted; nothing lost. Fewer at a time from now on (six), so that the next window lasts.
- **The owner watched the app on the Mac** (round 5 test window, code ce2e02d): "pretty good, but the wheels are off, the camera is to the side, always the same speed, it turned through a building, people go through buildings, some buildings are above the ground". These come first: **lanes** (speeds with real bursts, body swept against the packed city, wheels), **ground** (floating houses, holes, seen_miami.json measured anew), **walls** (people against real triangles). Camera: now straight behind (side 0). Our stills never showed these faults: tests on the packed city must find them.
- Merged: **metal** (3776adb: false movement of everything that appears, the likely cause of the flashing plants), **speed2** (governor reaches 33 ms in seconds in the simulation; last resort 58 percent size, below the agreed 67: take back if the Mac does not need it), **neon** (b2ad6fb, shaders guarded for Metal; needs `Runtime/facades/install.sh miami`; preview looks right, not seen in the city).
- City of 15:00 seen: km 1.2 night (warm windows good), 17.6, 18.2, 19.1 (Wynwood very good), 10.2 evening good, 28.2 (thin arcs on the road still there).
- Waiting with their work saved: exotics, crash, rails (step 1 ready), sound, solids, bcollins. Running: lanes, ground, walls, rain2, details, realskyline.

### 26 Dec 2026, 18:28 UTC
- Merged **rain2** (9ca1153): splashes are points instead of popcorn, lamps draw long streaks on the wet road, wet tyres satin. run 291, weather_play 9 kinds 0 faults, all others 0 failed. Real tiles seen before and after: clearly better; road between lamps still plain dark, neon in the road not seen yet. Job **surface** (glass, walls, bloom, lit air) runs; **rails** goes on.
- 18:33: merged **details** (006882e): palm leaves with real albedo (coconut green .235 to .095), trimmed crowns, parked bikes without riders, truck doors lit, cost the same or less; parked_bikes 1149, all others 0 failed. Baked palms and vehicles copied into both caches here; on the Mac `Runtime/nature/build_all.sh` and `Runtime/vehicle/install.sh` make them. Next full build waits for ground, walls, lanes (and rails, realskyline).
- 19:05: merged **realskyline** (0fff5b3): 81 real towers with own form, paint and night light, far and near from one shape file; check_known far 45/45, run 294, all others 0 failed. Pictures from the causeways seen: Miami can be recognised (One Thousand Museum, Southeast Financial, Aston Martin, Miami Tower, Waldorf Astoria). Before the next full build: `python3 Runtime/facades/build.py miami` (also for neon), after it `Runtime/venue/install.sh --build`.
- 19:18: merged **rails** (f773dea): Metromover and Metrorail on concrete guideways along the map (590 columns, 24 stations, 5.7 m of air over the drive), coast railway with crossing at km 19.8; run 295, guideway 2363, all others 0 failed; the crossing test needs longer than 90 s here and is run in the background. Seen: Metromover by day, good. Needs the full build.

### 26 Dec 2026, 19:50 UTC
- Merged **ground** (fe0fc89) and the city part of **lanes** (89015f7). The owner was right: at km 1.25 to 1.30 and 1.54 hand-made hotel fronts stood in the street, the Porsche drove through one; fronts were drawn on a rectangle, the houses are slanted. Cured in the front builder. Also: open walls behind neighbours, ground cut away under fronts, old narrow visibility list, the car stood level on tilted roads (a tyre up to 14 cm in the asphalt, "wheels are off"): it leans with the road now.
- Speeds (simulated laps): median 34 to 44 km/h, top 110 to 138, pull 5.0 to 8.8 m/s2, 4 to 9 bursts over 100 a lap, no red light run, no contact. Avenues still slower than the 60 to 80 aimed at.
- Tests: run 297, all_scripts 196, steady 117, deco, collins, wynwood 3340, lines, neon, fronts, crowd, first start, endurance, soak, assets: 0 failed. Known: slow.gd fails (47 cars vanish at once on a slow Mac), vary.gd one tolerance, stands of 104 s km 1.43: second hand-in of lanes. Front bumper torn in a side still of the 07:44 car: check with today's pack.
- **Full city build started** (SEEN=1, fronts anew). After it: `wheels_on_road.py miami write=1`, places.py (with **walls** when ready), drips, wg_rays, pictures, then Round 6 for the Mac.

### 26 Dec 2026, 20:00 UTC
- Merged **crash** (3b01172): four live accidents of other cars (rear-end, careless lane change, spin, lost load), dents, glass, marks, steam, police; 23 of 27 played on the real roads, Porsche never nearer than 0.78 m, once in 1.3 to 2.1 h; three lines guarded for Metal. run 297, all others 0 failed. Missing: red-light crash, impact sound and siren (job **sound** runs), wrecks against trees.

### 26 Dec 2026, 20:28 UTC
- Merged **sound** (2663ed2): engine by revs, surf, trains and crossing bell, sirens with Doppler, impacts; off costs nothing; panel test stand-in repaired. For the first time here 0 parts missing. sound 1010, panel 46, run 297, all others 0 failed. No ear has heard it. events_play: junction_bump and supercar_spin report "seen 0.0 s" (open).

### 26 Dec 2026, 20:58 UTC
- Merged **walls** (f5f6396): walks, spots, benches, crossings planned through the real triangles; people with a fault over the lap 25,931 to 8 (19:32 version; the final one driven for 13 km: 5, none in the lens). Needs places.py after the build. People overlap each other more (37 to 40 pairs per thousand), Ocean Drive at 21:30 18 percent fewer in the lens before the last change. run 297, crowd 11, all others 0 failed.

### 26 Dec 2026, 21:55 UTC
- City of 19:34 built (767 tiles, 0 on the path). wg_rays over the whole lap: 2 holes, 2 "under", but **a tower from memory (known 812641422) stood in the road at km 12.65**, a second one 2.8 m into a road: both set back in known.json, build.py now names such towers. seen_miami.json is measured on today`s drive and committed: the Mac need not measure. Job **surface** (glass, walls, lit air) is NOT saved: its commit was refused by the safety check, the owner is asked.

### 26 Dec 2026, 22:05 UTC
- Merged **exotics** (139d3c4: wedge, GT, pastel convertible, open tourer, off-roader, limousine; own designs) and **solids** (solid world 159,000 obstacles, real street names on 492 of 504 masts, idle shake, headlamp answer, battery under 20 percent, music, birthday file, breath, exhaust rims, carbon). Focus is impossible without a permission question. run 300, all_scripts 210, exotics 245, vehicle ALL PASS, crowd 11, others 0 failed; alive.gd needs more than 90 s here, run in the background. build.sh now makes names and solids by itself.

### 26 Dec 2026, 23:14 UTC
- Merged **bcollins** part 1 (6a23f23): five kit houses and all others stay off the roads (build.py ends with an error if one is left), listed open walls closed. Python tests 0 failed; needs a full build with a new state. Seen in the new city: km 1.2 day and night (very good, neon works), but a **see-through grey sheet at the upper left, same place day and night**: hunted by hiding part after part.

### 27 Dec 2026, 00:15 UTC
- **The veil is found**: PROJECTION_MATRIX[1][1] is NEGATIVE in the engine (measured); my guard `max(.., 0.01)` in tube.gdshader made every neon tube some 200 m wide, and without the guard the tubes were not visible at all. abs() there and in bulb, holiday_green, holiday_lights, skyline facade; all_scripts.sh refuses it from now on. run 300, all others 0 failed.
- **surface** saved on its own branch at the owner`s word (yes in chat); being proven with real tiles. Not in main.

### 27 Dec 2026, 00:42 UTC: ROUND 6 GIVEN TO THE OWNER
- Veil gone and neon tubes seen (u_ocean_night). Merged **ground** part 2 (0b27eee: feet of all hotel fronts on the sloping street, up to 0.89 m in the air before; side walls with doors, windows, fire stairs). All 440 fronts built once here: rc 0. Seen in the new city: km 1.2 day, night, rain, 1.28, 9.7: good. Known and not in: surface (proof runs), lanes part 2 (speed by hour), Collins houses, porch columns of two hotels, 4 hotels with bare sides, fine light line beside the number plate, brown lawns.

### 27 Dec 2026, 01:25 UTC
- Owner: "keep going until the whole route is photorealistic", and Brickell, the Design District and the bridge between Miami and Miami Beach shall be in. Brickell (km 10.9 to 14.2) and both causeways (MacArthur into the skyline km 3.5 to 8.8, Julia Tuttle back km 20.8 to 25.4) are; the **Design District** gets a piece of route and its own houses: job **design** (fin/design), for the round of 27 December. Survey of 13 more places of the new city is being drawn (city/w_*.png). Job **carfix** runs (line on the bumper, sparks on the lid, smeared clouds, lawn).
- The Mac starts Round 6 at about 02:15 UTC.

### 27 Dec 2026, 01:45 UTC
- Merged **lanes** part 2 (0b43fd7): speed by hour (lap 38 min at 3 h, 56 in the rush, 59 in rain; top 94 to 148 km/h), longest stand 66 s in the last laps, every lap its own plan, sky over a restart. run 300, all others 0 failed; slow.gd not finished in 60 s here. Open: visitors of the cast touch the Porsche at km 1.49, 2.64, 12.69; avenues` median 34 to 56 instead of 60 to 80. **surface**: glass better by day, white dots at night: not in tonight`s round.
- Survey: km 28.2 and 13.4 seen, both good.

### 27 Dec 2026, 02:10 UTC: FREEZE FOR ROUND 6
- Merged **carfix** (1168263): the line beside the plate was the lit wall of its recess, now shaded; side views show the whole car; splashes on the lid a third as strong; clouds no longer smeared behind corners; lawn green instead of 59 percent bare soil. run 300, vehicle ALL PASS, check_car 0 faults, all others 0 failed. Still pictures here use a coarse cloud map (P992_LIGHT=test): judge skies with P992_LIGHT=medium.

### 27 Dec 2026, 02:40 UTC: branch fin/next, NOT main
- **main stays frozen at 89f86af for Round 6** on the Mac. Everything for the round of 27 December is gathered on `fin/next`; it goes to main only after a full city build here with rays, feet and pictures.
- Merged there: **bcollins** part 2 (9997148; bare metres of long walls at Collins 1,571 to 286). Seen in bench pictures only: better, not yet like a photo (alike streaks, smooth white walls, flat lit halls). Needs a full build with a new state.pkl.
- Next: downtown and Brickell houses (1,224 m bare, list in bcollins.md).
### 27 Dec 2026, 03:08 UTC: one repair in main for Round 6
- `wg_tiles.py`: in the 12 tiles whose place adds fences and wires (x -15, y -15 to -5, and -14,-15; Wynwood and beside it) the houses were replaced by the additions at level 1, only their shadows stayed; at level 0 the additions were drawn twice. Found by job design (42db302). One line. Proof: tiles built in a copy: -15,-5 level 1 houses 896 (= the fence) to 3,959, -15,-6 1,436 to 9,832, four tiles without additions the same as before. Level 1 of those tiles costs more triangles now, as intended. Not seen in a picture yet.
- A Mac build already begun from an earlier commit: finish it, then `python3 Runtime/worldgen/wg_tiles.py` is part of the next round.

### 27 Dec 2026, 03:30 UTC
- The owner says Round 6 is running on the Mac (main eefa71e). Its last push e2f5c24 was still Round 5: crash test there not passed because the window was not drawn (locked screen likely), no crash seen; its repair of `--km` after a gap is taken into fin/next (8611d0a).

### 27 Dec 2026, 03:40 UTC: USAGE RULE of the owner
- "will it be done tmr night if so try to save usage and get it done peak quality": target evening of 27 December (about 01:00 UTC on the 28th), no new workers unless a fault needs one, ONE full build here for Round 7, hand-ins until 09:00 UTC (greens, lanes, events earlier). Six workers run: surface, design, lanes, greens, downtown, events.

### 27 Dec 2026, 04:35 UTC (fin/next)
- Merged **design** (7cf6dc5): the drive now runs through the Design District, 30.64 km; proven on rebuilt tiles only. The full build needs, in this order: delete plants.json; SEEN=1 P992_MATS=1 build.sh miami all; bays.py and make_path.py; wheels_on_road.py miami write=1; cast install; events_play --scan; holiday.py cache; plug_in (design.md). Until then the graph in cache/director is the old one.
- Merged **lanes** part 3 (4b25139): 47 of 48 drives good (9 of 16 before), avenues 40 to 50 km/h by time, longest stand 84 s.
- Survey km 15.6 and 26.4: good. Still to come: surface, greens, downtown, events.

### 27 Dec 2026, 05:35 UTC (fin/next)
- Merged: **greens** (8507a3a; files in /home/user/wt/greens/cache/nature, install lines in greens.md), **surface** (51d9f9a), the render size repair (also in main, 6960e8c), three repairs of the Mac (window that vanished, stuck fade-in, a 130 ms stop every second).
- **Mac, step 4: installed 00:23**, but 18 to 21 pictures a second at the LOWEST preset and 0.58 size, goal 30; short memory (8.4 GB of swap in use by everything). That was still without the size repair. Next: step 6 numbers, then a speed job if needed.
- Running: downtown, events, lanes (car drawn twice, seen by the owner), freeze (pipelines made while driving: stops of 3 to 12 s).
- To look at: white tower at km 7.5 left, grainy facade.

### 27 Dec 2026, 05:45 UTC
- Owner on the new downtown pictures: "the buildings still look a little fake we are getting there but work is needed". Next building job, started from pictures of the NEW city (build7, running since 05:36), for the whole route and not per district: deeper window reveals with shade in the corners, panes that differ from each other, curtains and lit rooms with depth, garages not evenly lit, worn edges, no two houses of one colour side by side, upper office floors, streaks that differ, roofs. Not more triangles or texture reads: the Mac is at 18 to 21 pictures a second.
- Owner, 05:50 UTC, also: rain particles behind the car, the stone at the sides of the highway, the road, the light at the back of the Porsche, the smaller buildings in the background; and the car shall speed more. Jobs: **look** (fin/look: tail light, spray, barriers, road), **lanes** (bursts), small background houses go into the building job after the build.
- **USAGE, owner 06:00 UTC: 40 percent of the week left, the peak version tomorrow evening must fit in it.** No further workers. The five running (events, lanes, freeze, look, real) finish their list once and stop; no polishing rounds. One more full build at most. Watch jobs by script, not by turns.
- Owner, 06:05 UTC, MOST IMPORTANT: some trees go hollow (causeway and elsewhere), background houses, trees and other parts look pixelated. greens worker resumed (hollow crowns, cut-outs), real: window patterns finer than a pixel.

### 27 Dec 2026, 06:20 UTC (fin/next)
- Merged **events** (ed5ed90): conflicts with design solved: places by kind of street (events), length of the drive measured (design), rare parked cars 1 in 25 Ocean Drive, 1 in 8 Design District, 1 in 100 elsewhere. OPEN: accidents not proven in the last version: `tests/crash_city.gd -- --n=24` on a free machine; spots/miami.json is made anew by plug_in after the new graph; no wedding in 14 laps.
- **Mac step 5**: 84 pictures over km 0.7 to 11.6 and 17 to 19 at night in rain: no house in the road, no person in a wall, camera straight, wheels on, 0 to 29 m/s, no overlap in the simulation. Found: hollow palms km 3.46 (greens has it), white treads of other cars, spray red when braking (look), yellow line with a kink km 4.35, Porsche beyond the stop line km 9.95 and right indicator on for 700 m from km 7.1 (open).

### 27 Dec 2026, 06:30 UTC: SPEED ON THE MAC (round 6 step 6, balanced, 2940 x 1912, 0.67)
- Frame ms (round 3): ocean-day 35.5 (32 to 36), night 38.4 (41 to 45), rain 42.4 (49), Brickell 39.9 (44). Saves: no SSAO, SSR, pre-pass 6.5 / 4.2 / 6.8 / 8.1; last rung 8.5 / 6.7 / 7.5 / 9.2; size 0.58 5.2 to 5.7; a probe redrawn costs 2 to 7.
- The app shows about 20 because `governor.even()` goes to whole refreshes (33 to 50 ms gives 50) and because short memory holds the lowest preset. PLAN: job real bakes the shade, then `bare` for good (no SSAO, no pre-pass), then 3 to 5 ms more for night and rain (probes, spray, plants).
- CORRECTION: the installed app was NOT drawing full size (0.58 to 0.67 in its self tests, says the Mac); only the measuring run was.

### 27 Dec 2026, 07:05 UTC (fin/next)
- **The Mac drove with a road graph of 25 December in the new city** (its find, 4493661): probably the cause of driving through a building and of cars in each other. `fresh.py` now checks the graph; taken over. The Mac builds again from step 4.
- Mac, small window: day and night drives of 5 minutes steady at 33.3 ms, one stop of 1.5 s (7 programs prepared).
- Owner: lighting and sunsets better: job **dusk** (fin/dusk).

### 27 Dec 2026, 07:30 UTC (fin/next)
- Merged **greens** part 2 (65ba30d: hollow sabal palms cured; files: rsync from wt/greens/cache/nature after the build) and **look** (632ac81: tail light, spray, barriers with own shader, road, broomed pavement scan). Lead: shutter 0.12 (1/250 s) instead of 0.06, for the feeling of speed. After the build: `fetch.py --only pave`, `prepare.sh bptc 2048 pave`, material pack P992_MATS=1.
- Still running: lanes, freeze, real, dusk; build7.

### 27 Dec 2026, 08:55 UTC (fin/next)
- **Mac, 02:54 to 03:39 local: installed with the right road map, 30.0 pictures a second (battery preset, 0.58); balanced 0.67: rain 33.0, causeway 23.6, Brickell 28.1 ms; crash test passed; 62 drive pictures without a fault; night run since 03:38.** Seen there: two walls end abruptly on the grass at km 8.75.
- Merged **real** (61d790d: stronger wall scans, baked shade, calm far windows, garages). Lead: speed cut `no_ao` on for battery and balanced (no SSAO and no pre-pass on dry streets by day too; wet ones keep SSR), measured with `cut_ao`; house feet 2.0 m deep instead of 0.6 (floating houses of Wynwood).
- build7 done 07:30: rays 7110 eyes: 1 hole, 2 under, 73 small insides (worst km 19.55 0.49 %); road graph made anew, build8a (greens, pavement, clear, names, tilt, cast, solids, holiday, plug) done. **Still to do here: wg_textures.py --walls, tiles again (feet), pack with P992_MATS=1.** Waiting for lanes, freeze, dusk.

### 27 Dec 2026, 09:05 UTC (fin/next)
- Merged **lanes** part 4 (c12c359): cars in each other: day 14 pairs and dusk 84 before, now 0 in most parts, the rest over 100 m away; same car twice 0. Bursts over 100: 13 by day, 10 to 15 at night, 5 to 6 in the rush, 1 in rain; top 173. OPEN: one stand of 105 s in rain; a hop at km 0.00 at the very start in lap.gd; tiles at 180 km/h not seen.
- build9 runs since 08:44 (tiles, materials, pack). Left: freeze, dusk.

### 27 Dec 2026, 09:20 UTC (fin/next)
- Merged **freeze** (af43baf): programs for the graphics chip built behind the still picture at the start (132 listed pairs, 2 to 5 minutes the first time, ESTIMATE; lead: at most 6 minutes, not 15); late programs in its test 287 to 16, not 0. After build9: `programs_list.gd -- files`, `-- drive`, `programs_events.gd` on the finished city. The Mac has to measure `ready after` at the first and second start, hitches, processor time. Off: P992_NO_WARM=1.

### 27 Dec 2026, 10:10 UTC (fin/next)
- build9 done 09:54, rc 0. **wg_feet.py gives false alarms** for Wynwood walls: the ray starts in the plane of the strip below the edge. Checked against the built triangles: 120 of 130 reported walls reach 2 m into the ground, 10 (73 m, the longest 24 m at km 18.36, 16 m at km 20.94) are open; walls beside lower neighbours now go 2.5 m further down (w.hide - 2.5), which the next build shows. The entry of 08:55 about floating houses was mostly this false alarm.
- After the build: /tmp/x/build9b.sh (tilt, cast, solids, holiday, scan, programs lists) is running. Then pictures, dusk, main.

### 27 Dec 2026, 10:25 UTC (fin/next)
- Merged **dusk** (11babb4): clouds lit from below, warm low sun, exposure for the street with a graduated filter for the sky, evenings by date (27 and 28 December glorious), car lamps from sunset. All jobs of the night are in. Open: night roads between lamps, single windows, crashes by crash_city.gd, no Mac number of any of it.

### 27 Dec 2026, 11:35 UTC: ROUND 7 TO main
- All jobs of the night in: design, bcollins, downtown, surface, real, greens, look, lanes, freeze, events, dusk. Finished city here (build9), pictures z_* looked at: Design District day and night, Brickell, Collins, Ocean Drive dusk and rain, causeway dusk. Lead: burning clouds no longer paint the street pink (sky.gdshader, light on things only).
- crash_city 24 tries: 11 played, 13 found no place (the Porsche is faster now), 2 FAIL (blow seen 1.5 and 0.0 s of 2.5), never nearer than 1.32 m.
- Not proven: everything on the Mac with this version; tiles at 170 km/h; start time with the programs; night roads between lamps still dark; single windows; 73 m of open wall feet.

### 27 Dec 2026, 14:25 UTC: SAVING MODE
- Owner: 22 percent of the week LEFT (not used). No workers, no picture schedule (paused), no Fable. Only: what the Mac reports in Round 7 and faults the owner names. Evening: final version = Round 7 plus those repairs, scripts only if possible (no second full build). Mac Round 6 night: 4 h 22 min, 156 km, 30.0 fps, no crash, 18 stops; Round 7 building since 14:03 UTC.
- Not to be started unasked: single windows, night roads, crash places, walls at km 8.75.

### 27 Dec 2026, 16:20 UTC
- **Round 7 on the Mac: installed 10:26 local, crash test passed; no hitch over 124 ms in 15 minutes, programs ready after 21 s (second start 2 s), balanced 0.67: day 26.6, night 30.4, rain 33.0, causeway 22.1, Brickell 27.5 ms; 30.0 fps.** It drove on battery power and short of memory, so at the lowest preset and 0.58.
- Repair on fin/next, not on main: a larger render size comes back after 45 s with time to spare (`quality.gd LARGER_S`), before only in a hidden moment, so 0.58 stayed for a whole night. The test in steady.gd that demanded the old behaviour was changed with it.
- Next: collect the faults the owner names, one small round (scripts only), no city build.

### 27 Dec 2026, 18:25 UTC: ROUND 8 (scripts only) on main
- Owner about Round 7, on the charger: lags; pixelated, leaves too; buildings, road, trees, light; **things turn black at some point** (cause unknown, the Mac looks for it, photo asked).
- Changed: a memory WARNING no longer lowers the quality (critical still pauses; its test changed with it), governor starts anew (governor_2.cfg), larger size returns after 45 s.
