# memory: crash at the causeway (one suspected cause removed), graphics memory
READY 7e8de3b (branch fin/memory, origin/main with soak and plants merged in)

**Suspected, from reading; not proven and NOT reproduced here.** macOS draws no covered window, but Godot goes on calling `_process`. If a step frees nothing, the graphics device ends no frame: sea, sky, people and plants of every step join ONE frame until 128 MB of uploads are full, then all goes out as one command buffer (rendering_device.cpp, `_flush_and_stall_for_all_frames`).
- For it: `timeout waiting for fence` first from `crowd.gd _send` (the upload that finds the 128 MB full), 6.8 GB held, `Failed to allocate IOGPUDeviceShmem`, and a silent stop after `P992 at km 5.51`, a line printed only after 40 or more pictures of the causeway: the jump had worked, next the profile waits for a drawn picture.
- Against it: any freed resource makes the engine draw an unseen picture and end the frame (`frames_pending_resources_for_processing`). So soak's "nothing freed is given back" is not right. In the software run with stand-ins every step freed something: no pile-up, only full drawing work for nobody. And nobody saw that the window was covered.

**Changed**
- `core/draw_guard.gd`: one step for one SHOWN picture, else the whole tree is held, also Cast, light, `--profile`, `--shot`, `--bench` and fixed step, which soak's `_nobody_draws` left out (replaced). Says `P992 no picture is being drawn` after 2 s; pictures and measurements stop with code 3 after 120 s instead of hanging.
- A jump: after 48 MB or 12 tiles the engine's frame is ended without drawing the scene, and three times once the old place is dropped. Line: `P992 streamer: N tiles at once, spread over F frames, at most M MB in one`. Plants still come in one frame.
- Plants: shadow casters and shade cards keep their buffers. Seen plants still get new ones: reusing them rightly needs a ring shown two frames late, not built. Not bounded per frame either: that would leave holes.
- The profile window stays on top. Reflection room 13 instead of 16, tile limit follows the engine's figure, sea depth map 41 MB instead of 72 (calculated, its shader not drawn here).
Files of others: main.gd, profile.gd, streamer.gd, nature_field.gd, ocean/*, street_probes.gd.

**Tests**
- `tests/run.gd` 212 checks, 0 failed (6 parts missing here). One test now waits 1400 looks, not 400: main's new rule keeps a thrown-out tile away for 900.
- `tests/covered.gd`, software renderer, 10 s with drawing off: without the guard 5 turns, all 5 drawn unseen, 4 steps; with it 47275 idle turns, 0 steps, next picture normal. Repeated with the guard after the last merge: the same.
- `nature/tools/calm_test.gd` all good. `nature/tools/buffers.gd`, made-up street, 8 kinds: 14 m/s 371 uploads a second, 221 into new buffers; 31 m/s 894 and 530, at most 31 new in a frame; a jump 48. Before, every upload was a new buffer.

**Graphics memory: not solved.** Mac, ocean-day: 2192 MB = textures 1290 + buffers 224 + 677 held by the driver. Counted parts make about 660 of the 1514; about 850 are screen buffers, shadows, probes, sky and unknown. `--profile` now names the largest textures.

**Not checked:** Metal, the real city, any picture. A normal lap past the causeway.

**Mac, in this order** (from the project folder):
1. `godot --path Runtime/app --audio-driver Dummy -- --profile=passes --spots=ocean-rain,causeway,brickell --out="$PWD/cache/mac/p4_jump"` with the window in view. Good: ends with `P992 profile written ... complete: true`.
2. Only if 1 fails WITHOUT the line `no picture is being drawn`: the covered window is not the cause. Run it again with `GODOT_MTL_SYNC_MODE=none` in front (Godot's other way of ordering work on Metal). If that passes, suspect the engine's barriers.
3. If 1 passes, to prove the cause: the same with `P992_NO_DRAW_GUARD=1` in front; after the first `P992 at km` switch to another Space for one minute. Then once more without the variable. Proven only if the first fails as before and the second goes on.
4. A normal lap: `godot --path Runtime/app -- --world=miami --km=0.7 --window`, until past km 6.
Send back: whole log and exit code of each run; during a hang `footprint <pid>` and `sample <pid> 5`; whether the window was in view.

**Switch off:** `P992_NO_DRAW_GUARD=1`; `AT_ONCE_MB` and `AT_ONCE_N` in streamer.gd very large.
