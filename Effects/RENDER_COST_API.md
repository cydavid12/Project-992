# Render cost: quality tiers and steadying
```python
import render_cost as RC, render_cost_temporal as RT
plan = RC.apply(bpy.context.scene, "best")            # after build() and pack_render.configure(); overrides: RC.apply(sc, "best", out=(3024, 1964), samples=256)
scene.frame(f); RC.jitter(sc, plan, f)                # jitter does something only for tiers below full size
# only if plan["spread"]: outside Blender, on rendered neighbours loaded as pack_interp.Frame
frame = RT.steady([before, this, after], 1)           # new Frame; 4.2 s and 0.8 GB at 2560x1664 on 4 cores
```
Not wired into `pack_render.py` / `pack_run.py`. `render_cost_check.py`: self-test. `render_cost_bench.py`, `render_cost_measure.py`: how the figures were made.

## Best picture, time ignored: tier `best`
Native display size, 160 samples (the most tested), adaptive sampling off, the scene's own light bounces, Blender's denoiser with albedo and normal,
**no steadying, no upscaling**. At 48 samples steadying cut fine contrast from 100 % to 85 % of the reference.
**`preview`, `standard` and `high` are for tests only.** At 200 % zoom (`Handoff/renders/speed/sheet.jpg`) 4 and 8 samples lose the highlights on wet paint,
steadying leaves serrated edges on moving objects, and half size shows a grid.

## Measured (4 cloud CPU cores, repeats differ by about 20 %; GPU time is unknown)
Quality is on one 512x448 crop at 2560x1664. Flicker = mean change of the same surface between frames, in 1/255: fine / boiling; lower is steadier.

| Swiss Alps against 160 samples | SSIM | PSNR | fine contrast | flicker, 6 frames | s per full frame |
|---|---|---|---|---|---|
| 48 samples | 0.989 | 41.7 | 1.00 | 2.75 / 1.34 | about 2,400, extrapolated |
| 48 + steady | 0.980 | 38.7 | 0.85 | 1.62 / 0.94 | |
| `high`, 8 + steady | 0.959 | 35.5 | 0.84 | 1.81 / 1.06 | 403 |
| `standard`, 4 + steady | 0.945 | 33.6 | 0.83 | 2.07 / 1.25 | 205 |
| half size, 12 + steady | 0.903 | 31.3 | 0.62 | 2.22 / 1.33 | not run |

| Tokyo | compared with | SSIM | PSNR | s per full frame | peak |
|---|---|---|---|---|---|
| `high` | 48 samples, new build, frame 8 | 0.924 | 30.9 | 618 | 9.5 GB |
| `standard` | 160 samples, old build, frame 12 | 0.900 | 29.6 | 407 | 9.5 GB |
| `preview` | no picture comparison made | | | 76 | 7.4 GB |

The two Tokyo rows have different references (a merge changed the traffic) and must not be compared with each other. Tokyo flicker over 3 frames: 48 samples 8.02 / 5.57, `high` 5.92 / 4.60.
Speed-up over 48 samples: `standard` about 12x (Swiss Alps) and 7x (Tokyo), `high` about 6x and 4x. **The 15x goal was not reached without visible loss.**

Where time goes (640x416, 8 samples)
- Haze no longer a light source (main, fd6fc7a), Swiss Alps: 43.5 to 25.1 s, 6.15 to 5.01 GB.
- Materials: about 70 % of Swiss tracing, 64 % in Tokyo (all-grey test). Bump and procedural noise are the largest parts found.
- No saving beyond noise: fewer bounces (1-2 % darker), transparency depth, noise octaves, persistent data; light tree off (Swiss, after the haze fix); adaptive sampling at 0.05. No volumes or subdivision in either scene.

## Report
**Works.** Tiers, steadying and self-test; every tier except `best` rendered full frames in both scenes.
**Wrong.** Tokyo peaks at 9.5 GB, over the 9 GB budget; one Tokyo full-size run was killed for memory beside a second scene. Swiss Alps full-size memory was only measured with buffers since removed (9.2 GB).
**Not checked.** `best` as a full frame (only as a crop: 522 s Swiss Alps, 873 s Tokyo) or in motion; more than 160 samples; 16 and 24 samples; Metal; blue noise against the default pattern; texture filtering; simplifying far objects; sky and background caches; the loop seam; other places.
