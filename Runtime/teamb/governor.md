READY 786305e

# governor: hand-in (branch fin/governor, main merged)
**What it does**
- Ladder (`core/presets.gd`): between two presets six slides, least missed first: simplified meshes, reach of shadows, reach of tiles, reflection steps, plants, cars. Then the switched settings (shadow map, filters, light), then render size, never under 0.67, then an even slower pace (20, 15 ...; also 24 at 120 Hz). Nothing below "battery" is cut.
- `core/quality.gd` slides slowly, switches one setting every 2 s; richer settings and sizes wait for a hidden moment. `core/pace.gd`: the car moves by whole display refreshes.
- Heat: no climbing from the first warning. Battery, Low Power Mode: ceiling "battery". The last rung is kept for the next start (7 days).
- Streamer: a tile enters in four frames, unseen until the last; one tile freed a frame. Contact shades look only at squares within 55 m.
**Mended in the unfinished work:** the governor cut on while its last cut was still sliding; a smaller render size asked for repeatedly never came; a larger one stayed ordered when pictures became late; `Presets.apply` was gone although four viewers call it.
**Files of others:** `main.gd`, `core/streamer.gd`, `core/speed_plan.gd` (one line), `light/p992_light/contact.gd` (shade turned the wrong way).

**Tests (headless):** `tests/steady.gd` 97 checks, 0 failed (scripted load, not the real picture); `tests/run.gd` 158 checks, 0 failed; app with stand-in world, 2500 frames twice, no script error. `tests/hitch.gd`, 16 made-up tiles: shades 95 ms a frame before, 2.6 ms every fourth frame now (processor of this shared machine, only the ratio counts).

**Not checked:** any speed, heat, look of the slides, MetalFX, the real city. Nothing was drawn.
**Risks:** the governor cannot make 30 out of 70 to 118 ms alone: then it gives everything and holds an even 10 to 20. Going from high to balanced sets the cuts of `speed_plan.gd` in one frame. Apple chips clock down when idle, so times may look long and it stays too low. All slide speeds are guesses.
**OPEN.md:** 2 is done on fin/memory, not here. 3: tile entry is spread, shader building is job warmup. 4: not solved, cause not found.
**Merging:** fin/memory conflicts in `presets.gd` and `streamer.gd`: keep both, and set `tiles.engine_mb = preset.graphics` beside each `tiles.budget_mb = preset.mb` in `main.gd`. fin/speed merges without conflict.

**Mac must check:** a real lap on Automatic: frame times, rung, visible steps; 60 or 120 Hz; steady pace with the limit of 31; tile entry hitches; heat and battery change; sleep and wake.
**Switch off:** choose a preset by hand (`--preset=balanced`): no governor, slides at once.
