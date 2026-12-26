READY bdffe9c
# People (branch fin/people)
**On the Mac:** `Runtime/cast/install.sh miami` (already a step of every round), then `godot --headless --path Runtime/app -s tests/crowd.gd`. New the first time: it downloads 3.1 GB from GitHub (MIT avatars), converts one person at a time (0.4 GB stay) and bakes. Expected 10 to 15 min, download included; here the dressing took 3 min, the bake 1 min, the Mac time is a guess. A broken download goes on where it stopped when the command is run again. Needs scipy and pillow in the Python of the build. The logs: `cache/log/folk_fetch.log`, `cache/log/folk.log`.
1. **Real people** instead of mannequins: 41 Microsoft Rocketbox avatars (MIT) with recorded motion, all ages of adult, children only with adults. 16 outfits each made in the shader: summer colours, shorts, short sleeves, six tones of skin, five of hair. Beagle and shepherd on a lead with a gait of our own; backpacks, shoulder bags, phones, cups, umbrellas.
2. **Feet** are pinned while they carry weight (up to 3 cm short at the end of a long step); soft shade under each sole.
3. **The fault of FLASH.md point 1 was in the crowd.** Everybody now keeps his row; a change of level fills the new row one frame early, hidden inside the old body.
4. **People appeared beside the car** (17 in 30 s of the test): repaired. Walkers spread over the pavement, groups face each other loosely.
5. Headlamp patches: they were the Porsche's own beam; night's change is in main, nothing done here.
**Cost:** triangles 7400/2700/900/260 (before 9000/3100/900/260); beyond 24 m one draw call for everybody (before one per body), shadows one per light (before one per body); each near body one or two. New: 2 texture reads a pixel (before none), 3 table reads more per corner. Graphics memory about 107 MB (sheets 67, motion 37), file 70 MB (before 3 x 17). Script time of the crowd halved during the work, 2.6 ms for 166 people on this machine.
**Tests:** crowd.gd 8, 0 failed; run.gd 227, 0 failed; check_assets passed. Drawn with the software renderer in a plain street (`view.tscn --street=, --folk=`).
**NOT checked:** the city, the Mac, frame time, the download on macOS, smear in a film, scenes of events with the new clips.
**Still fake:** faces beyond 24 m are smudged when enlarged; bags look like plastic close up; legs of jeans turned into shorts are a little thick; no strollers, hats or long dresses.
**Off:** all four numbers of `density` in `Runtime/cast/godot/cast.gd` to 0.0 (no walkers, no sitters; crossings stay); the old bodies are gone (revert the merge).
Files of others: core/shadow_plan.gd (reads the new rows), tech/check_assets.py and ASSETS.csv, CREDITS.txt (MIT text), tests/crowd.gd new.
