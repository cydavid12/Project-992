# freeze: no picture waits for the graphics chip's programs (branch fin/freeze, from fin/next)
READY @@COMMIT@@

**What stood still, from the source of Godot 4.8 (read, not guessed)**
1. The engine keeps programs per pair of SHADER and VERTEX LAYOUT of a mesh. A thing drawn before its general program ("ubershader") is finished is waited for (`pipeline_hash_map_rd.h`, `wait_for_pipeline`). One new pair is 4 to 8 programs: that is `prepared 7` in the Mac's log. `specialised` ones are never waited for.
2. Our own `core/warm.gd` made it worse: it built each shader on a triangle whose layout no mesh of the city has, and what the first 6 s did not hold came **one a second while driving**.
3. Those builds run at high priority in the SAME few threads that sort out what is visible; the main thread waits for them without helping (`renderer_scene_cull.cpp`, from 1000 things on). So even programs for something unseen could stop the picture.
4. Every kind of car had a shadow shader object of its own (`vehicle/shade.gd`): new programs for each new kind.
5. Two features make the engine build one more program for EVERYTHING when first used: a reflection probe, the sun's map in 32 instead of 16 bits (change of preset). And the finishing layer of the picture first appears at dusk; flat things have no general program at all, so it was waited for (and the old hitch line did not count it).
6. **Godot's own cache of finished programs is switched off on Metal**: `pipeline_cache_create` returns false with a TODO. Nothing our quit or crash could lose, nothing to switch on. What stays on disk: Godot's translated shaders (`user://shader_cache`, written as each is made) and whatever macOS keeps by itself; whether that makes the second start short only the Mac can tell.
Which of 1 to 5 made which of the Mac's long pictures cannot be told from its log; all five are cured.

**Cure**
- `core/programs.json`: the list of all pairs (@@PAIRS@@), collected from every tile and front in all levels of detail, 24 places of the drive in six kinds of hour and weather, all cars, 59 of 63 events (not seen: hydrant_jet, police_crosses, cyclists_pack, new_year_fireworks). `core/programs.gd` reads and makes pairs.
- `core/warm.gd` new: at the start an unseen stand-in for each pair, the features of 5 switched on for some pictures, then it waits until the engine's threads have really finished. Only then the still picture opens (`wallpaper.gd`; at the latest after 15 minutes). The log says `P992 programs: N pairs ... ready after N s`.
- While driving: a tile with an unlisted pair waits unseen, one pair every 2 s, never a tile nearer than 200 m. The log says `P992 program not in the list`, and the pair is part of the next start (`user://programs.json`).
- One shadow shader for all cars (`caster.gdshader`, same formula, the inset is a parameter). Sorting out what is visible stays on the main thread (`threaded_cull_minimum_instances`): cost on the Mac unknown, expected below a millisecond.
- `hitches.gd` counts flat programs too, and starts after the programs are ready. No visible change intended.

**Test** `tests/freeze.gd`, real renderer, counted by the engine: 20 stops along the whole drive, then every kind of car; exit 1 when anything a picture could wait for was made after the start.
@@TEST@@

**Start**: longer the first time. Not measurable here; from the Mac's log (about 8 programs a second) my ESTIMATE is 2 to 5 minutes behind the still picture.

**The Mac must measure** (each start: the `P992 programs` line and all `P992 hitch` lines)
1. First start after installing, then quit and start again: both times `ready after`. If the second is not much shorter, macOS keeps nothing for us and the start needs another idea.
2. `Runtime/mac/stutter.sh`, by day and night: wanted no hitch above 1000 ms and no `prepared` in any line.
3. `P992 program not in the list` lines: send them, they belong in the list.
4. `--profile` at Ocean and Brickell: processor time against the round before (sorting on the main thread).

**After every new city, car, plant or shader** (no picture, 6 + 