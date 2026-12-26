READY dc0a17d
# People (branch fin/people)
**Third hand-in, 26 December 14:05 UTC: the heads from 9 m on**
- Cause: each eyeball is a loose dome before a closed bag, the mouth a cavity behind the lips; the reducer dropped the domes and tore the lips. `export/folk_face.py`: for levels 1 to 3 the bag comes forward to the dome, iris and white are painted into its own hidden piece of the sheet, the cavity goes, the lips are welded corner to corner. Folds that the reducer makes are closed.
- Light: normals are smoothed over the skin of the reduced faces; before, single corners of lips and nostrils drew streaks.
- **`folk_check.py`** reads the finished file: 123 heads (41 people, levels 1 to 3), 0 open edges, 0 turned triangles in the face (the file before: 965 faults). Triangles at most 2700, 900, 262. install.sh runs it and says FAILED people on a fault. Level 0 (under 9 m) is the library's own head, unchanged but for the hidden paint.
- **A new bake is needed**: `Runtime/cast/install.sh miami`, no download when the people are there. Dressing 74 s here on a free machine (9 min on a crowded one), bake 20 to 60 s. On the Mac I guess 2 to 3 min. With little memory: `P992_JOBS=2` in front (one run with 4 was killed here).
- Pictures: `six_heads_before_after_numpy.jpg` (my own drawing, final file); `faces_24m_level_app_shader_before_after_smoothing.jpg` (the app's shader at 5 m, holes already closed above, smoothing below; one step before the final file, which only leaves out earrings and plaits). The final file itself was not drawn in the app's shader: the display was killed twice.
- Still: eyes of the reduced heads are a little wide open (no lashes); the texture of the painted eyes was not looked at below 9 m.

**Second hand-in, 26 December 10:25 UTC**
- **All 13 street shows are awake** (none sleeps in street_shows.gd). Carried over from acts.py to the avatars' own skeleton (`export/folk_acts.py`, two-bone arms and legs, feet flat, soft loops): act_guitar sax drum ready dig set spike yoga vows write camera boom serve, each for 1 to 5 bodies. Recorded by the library: act_clap, and a real run (2.8 m/s) in place of the slow one.
- **Joggers**: 2.7 to 3.3 m/s, 151 to 184 steps a minute, at most 6; from 5:30 to 10 and fewer before dusk; causeway, Ocean Drive, Brickell; they go round walkers.
- **Children**: 7.0 % of the walkers on Ocean Drive by day (test, 1600 parties), about 5 % on Collins, 2 to 3 % elsewhere (not measured); never without a grown-up, who walks at their pace.
- **Faces from 24 m on**: 70 % more of the same 900 triangles sit in the head, eyes show; some have a dark corner of the mouth when enlarged. Not looked at in the app.
- Dogs no longer whip round when their owner turns.
- **Mac: the one command `Runtime/cast/install.sh miami`.** If the first people are already built there it fetches 6 small files, dresses everybody again and bakes (12 min of work here on a machine shared by many; on the Mac I guess 3 to 5).
- Tests: street_shows.gd all passed (places drawn by rule, not `--real`), crowd.gd 10 of 10, all_scripts 164 load, run.gd 231 with 1 failed (skyline not plugged in here), check_assets passed. NOT checked: any show or jogger as a picture in the app (previews in Handoff/renders/people are my own numpy drawing), things in hands against the new grips, the Mac.
- Cost: table of poses 7 % longer (about 3 MB); nothing else.

**On the Mac:** `Runtime/cast/install.sh miami` (already a step of every round), then `godot --headless --path Runtime/app -s tests/crowd.gd`. New the first time: it downloads 3.1 GB from GitHub (MIT avatars), converts one person at a time (0.4 GB stay) and bakes. Expected 10 to 15 min, download included; here the dressing took 3 min, the bake 1 min, the Mac time is a guess. A broken download goes on where it stopped when the command is run again. Needs scipy and pillow in the Python of the build. The logs: `cache/log/folk_fetch.log`, `cache/log/folk.log`.
1. **Real people** instead of mannequins: 41 Microsoft Rocketbox avatars (MIT) with recorded motion, all ages of adult, children only with adults. 16 outfits each made in the shader: summer colours, shorts, short sleeves, six tones of skin, five of hair. Beagle and shepherd on a lead with a gait of our own; backpacks, shoulder bags, phones, cups, umbrellas.
2. **Feet** are pinned while they carry weight (up to 3 cm short at the end of a long step); soft shade under each sole.
3. **The fault of FLASH.md point 1 was in the crowd.** Everybody now keeps his row; a change of level fills the new row one frame early, hidden inside the old body.
4. **People appeared beside the car** (17 in 30 s of the test): repaired. Walkers spread over the pavement, groups face each other loosely.
5. Headlamp patches: they were the Porsche's own beam; night's change is in main, nothing done here.
**Cost:** triangles 7400/2700/900/260 (before 9000/3100/900/260); beyond 24 m one draw call for everybody (before one per body), shadows one per light (before one per body); each near body one or two. New: 2 texture reads a pixel (before none), 3 table reads more per corner. Graphics memory about 107 MB (sheets 67, motion 37), file 70 MB (before 3 x 17). Script time of the crowd halved during the work, 2.6 ms for 166 people on this machine.
**Tests:** crowd.gd 8, 0 failed; run.gd 227, 0 failed; check_assets passed. Drawn with the software renderer in a plain street (`view.tscn --street=, --folk=`).
**NOT checked:** the city, the Mac, frame time, the download on macOS, smear in a film, scenes of events with the new clips.
**Still fake:** bags look like plastic close up; legs of jeans turned into shorts are a little thick; no strollers, hats or long dresses.
**Off:** all four numbers of `density` in `Runtime/cast/godot/cast.gd` to 0.0 (no walkers, no sitters; crossings stay); the old bodies are gone (revert the merge).
Files of others: core/shadow_plan.gd (reads the new rows), tech/check_assets.py and ASSETS.csv, CREDITS.txt (MIT text), tests/crowd.gd new.
