# memory: crash at the causeway (suspected cause removed), graphics memory
READY 138b4ec (branch fin/memory, origin/main with soak merged in)

**Suspected cause, from reading, not proven.** macOS draws no covered window, but Godot keeps calling `_process` (at most every 6.9 ms, about 145 a second; main.cpp `wants_present`, os.cpp `add_frame_delay`). Without a drawn picture the graphics device never ends its frame. Every step then adds sea and sky compute, people and plants to ONE frame, until 128 MB of uploads are full; then all of it goes out as one command buffer (rendering_device.cpp, `STAGING_REQUIRED_ACTION_FLUSH_AND_STALL_ALL`). This fits all three signs:
- `timeout waiting for fence`, first from `crowd.gd _send`: that upload is the one that finds the 128 MB full. 6.8 GB held: the endless frame.
- `Failed to allocate IOGPUDeviceShmem`: too much in too few command buffers.
- silent stop after `P992 at km 5.51`: that line is printed AFTER at least 40 pictures of the causeway, so the jump itself had worked; next the profile waits for a drawn picture, and if none is drawn, for ever.
Not explained: why the window was covered in 2 of 2 tries just there. `--profile` was outside every earlier hold: it calls `main._frame` itself, with a fixed step.

**Changed**
- `core/draw_guard.gd`: one step for one drawn picture; otherwise the whole tree is held (also Cast, light, `--profile`, `--shot`, `--bench`, fixed step; the wallpaper's rules and panel run on). It replaces soak's `_nobody_draws` (90 steps, not with a fixed step). Says `P992 no picture is being drawn` after 2 s; pictures and measurements end with code 3 after 120 s instead of hanging.
- A jump: after 48 MB or 12 tiles the engine's frame is ended without drawing the scene (`main.end_frame`), and three times after the old place is dropped, so old and new are not held together. Line: `P992 streamer: N tiles at once, spread over F frames, at most M MB in one`. Plants and ground masks near the car still come in one frame.
- The profile window stays on top.
- Earlier steps: ground masks only near the car, room for 13 probes instead of 16, tile limit follows the engine's figure, sea depth map 41 MB instead of 72 (by calculation; its new shader reads were not drawn here).
Files of others: main.gd, profile.gd, streamer.gd, ocean/*, street_probes.gd, nature_world.gd, nature_cover.gd.

**Tests:** `tests/run.gd` 190 checks, 0 failed (7 parts and the city are missing on this machine); `light/test/probe_room.gd`, `nature/test/masks.gd` pass.
`tests/covered.gd` (software renderer, 10 s without a picture): not finished: waited for a free drawing slot. Run it on a quiet machine

**Graphics memory: not solved, only divided up** (Mac, ocean-day): 2192 MB = textures 1290 + buffers 224 + 677 held by the driver (heaps, upscaler, staging). The counted parts make about 660 of the 1514; about 850 are screen buffers, shadow maps, probes, sky and unknown. `--profile` now names the largest textures.

**Not checked:** Metal, the real city, any picture. A driver fault of its own is still possible.

**Mac, shortest proof** (window may be covered on purpose in the second run):
1. `godot --path Runtime/app --audio-driver Dummy -- --profile=passes --spots=ocean-day,causeway,brickell --out="$PWD/cache/mac/p4_jump"`: must end with `P992 profile written`.
2. The same with `P992_NO_DRAW_GUARD=1` in front and `--out=.../p4_old`; once `P992 at km` appears, cover the window fully (it stays on top: switch to another Space). If it hangs or crashes as before while run 1, covered in the same way for under 2 minutes, says `no picture is being drawn` and goes on, the cause is proven.
3. Only if run 1 fails WITHOUT that line: the cause is another one. Run it once with `GODOT_MTL_SYNC_MODE=none` in front (Godot's other way of ordering work on Metal). Passing then points at the engine's barriers.
Send back: the whole log of each run, exit code, `footprint` while it hangs, and `sample <pid> 5` taken during a hang.

**Switch off:** `P992_NO_DRAW_GUARD=1`; `AT_ONCE_MB` in streamer.gd very large.
