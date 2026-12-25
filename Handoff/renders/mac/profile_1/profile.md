# Frame profile

Apple M5 (Apple9), 16384 MB, macOS 27.2.1, Godot 4.8-stable (official), metal. Preset balanced, picture 2940 x 1912, render scale 0.67, upscaler 4. World miami, seed 992. 105.8 s, complete.

GPU ms: the main picture (median). Frame ms: from picture to picture, so it also holds what is computed outside the main picture (sky, sea, mirror, probes). Saved = neighbouring baselines minus the variant; negative = costs more. ± = noise. Triangles and draw calls: what the switch removes per frame, seen by the camera / in the shadow passes. The engine keeps a lamp's shadow picture until something in its reach moves; the walkers count as moving also while they stand still here, so hiding them can save all lamp shadows at once.

## ocean-day
km 0.69, Ocean Drive, x 3125.9 z -422.7, 10:00, clear, sun 30.7 degrees. Car over the drawn road: 0.01 m. Loaded: lamps_lit:1, lamps_with_shadow:0, parked:18, people:207, probes:7, sun_or_moon:true, tiles:76, traffic:63.

**Everything on: GPU 91.15 ms, frame 104.39 ms (9.6 fps), CPU 2.81 ms.** Drift over the spot 0.00 ms. Seen 1.90 M triangles in 1211 draw calls, shadows 1.37 M in 679. Video memory 2656 MB.

| render pass | ms |
|---|---|
| Render Opaque Pass | 28.57 |
| Render Depth Pre-Pass | 13.04 |
| Depth of Field | 9.27 |
| Process Post Transparent Compositor Effects | 9.25 |
| Tonemap | 6.09 |
| Process SSCS | 4.91 |
| Process SSR | 4.05 |
| Render Directional/SpotLight Shadows | 3.47 |
| Render CanvasItems | 2.26 |
| Render Motion Pass | 2.09 |
| Render 3D Transparent Pass | 1.64 |
| Setup Sky | 1.54 |
| Render 3D Cluster Elements | 1.42 |
| Glow | 1.17 |
| Process SSAO | 0.88 |
| Process Post Sky Compositor Effects | 0.78 |
| Post-Process ReflectionProbe, Step 1 | 0.64 |
| Render Sky | 0.37 |
| Post-Process ReflectionProbe, Step 2 | 0.36 |
| Bake 3D Cluster | 0.28 |
| Post-Process ReflectionProbe, Step 3 | 0.18 |
| Copy Final Framebuffer (SSIL/SSR) | 0.17 |
| Prepare Depth for SSAO/SSIL | 0.10 |
| Setup Shadows | 0.06 |


Graphics memory of the parts in MB, counted from their meshes and textures: city 275 (270 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 145 (145 only there), cast 27 (27 only there), parked 17 (2 only there), traffic 27 (12 only there), ocean 91 (91 only there), porsche 73 (73 only there).

## ocean-dusk
km 0.69, Ocean Drive, x 3125.9 z -422.6, 17:50, clear, sun -4.2 degrees. Car over the drawn road: 0.01 m. Loaded: lamps_lit:28, lamps_with_shadow:3, parked:20, people:245, probes:7, sun_or_moon:false, tiles:76, traffic:76.

**Everything on: GPU 81.82 ms, frame 90.92 ms (11.0 fps), CPU 14.62 ms.** Drift over the spot 0.00 ms. Seen 1.98 M triangles in 1284 draw calls, shadows 1.72 M in 657. Video memory 2656 MB.

| render pass | ms |
|---|---|
| Render Opaque Pass | 31.99 |
| Render Depth Pre-Pass | 10.80 |
| Process Post Transparent Compositor Effects | 7.73 |
| Depth of Field | 7.32 |
| Render 3D Transparent Pass | 7.15 |
| Tonemap | 4.34 |
| Render 3D Cluster Elements | 3.53 |
| Process SSR | 3.33 |
| Render Motion Pass | 2.40 |
| Render Directional/SpotLight Shadows | 2.33 |
| Render CanvasItems | 2.11 |
| Setup Sky | 1.43 |
| Glow | 0.94 |
| Process SSAO | 0.81 |
| Process Post Sky Compositor Effects | 0.65 |
| Post-Process ReflectionProbe, Step 1 | 0.47 |
| Render Sky | 0.46 |
| Bake 3D Cluster | 0.30 |
| Copy Final Framebuffer (SSIL/SSR) | 0.27 |
| Post-Process ReflectionProbe, Step 2 | 0.26 |
| Copy Depth Texture | 0.15 |
| Post-Process ReflectionProbe, Step 3 | 0.13 |
| Prepare Depth for SSAO/SSIL | 0.10 |
| Pack 3D Cluster Elements | 0.08 |
| Update GPUParticles | 0.06 |


Graphics memory of the parts in MB, counted from their meshes and textures: city 275 (270 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 146 (146 only there), cast 27 (27 only there), parked 17 (6 only there), traffic 20 (10 only there), ocean 91 (91 only there), porsche 73 (73 only there).

## ocean-night
km 0.69, Ocean Drive, x 3125.9 z -422.6, 21:00, clear, sun -45.3 degrees. Car over the drawn road: 0.01 m. Loaded: lamps_lit:28, lamps_with_shadow:3, parked:19, people:187, probes:7, sun_or_moon:true, tiles:76, traffic:53.

**Everything on: GPU 118.12 ms, frame 127.09 ms (7.9 fps), CPU 12.14 ms.** Drift over the spot 0.00 ms. Seen 1.92 M triangles in 1270 draw calls, shadows 2.80 M in 1232. Video memory 2657 MB.

| render pass | ms |
|---|---|
| Render Opaque Pass | 44.68 |
| Render Depth Pre-Pass | 13.59 |
| Depth of Field | 9.68 |
| Process Post Transparent Compositor Effects | 8.38 |
| Render 3D Transparent Pass | 8.29 |
| Render Directional/SpotLight Shadows | 5.19 |
| Tonemap | 4.97 |
| Process SSCS | 4.84 |
| Render 3D Cluster Elements | 4.47 |
| Process SSR | 4.18 |
| Render CanvasItems | 2.39 |
| Render Motion Pass | 2.05 |
| Setup Sky | 1.48 |
| Glow | 1.17 |
| Process SSAO | 0.91 |
| Process Post Sky Compositor Effects | 0.78 |
| Render Sky | 0.53 |
| Bake 3D Cluster | 0.52 |
| Copy Final Framebuffer (SSIL/SSR) | 0.32 |
| Post-Process ReflectionProbe, Step 3 | 0.19 |
| Prepare Depth for SSAO/SSIL | 0.13 |
| Pack 3D Cluster Elements | 0.09 |
| Setup Shadows | 0.07 |


Graphics memory of the parts in MB, counted from their meshes and textures: city 275 (270 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 146 (146 only there), cast 26 (26 only there), parked 17 (6 only there), traffic 23 (13 only there), ocean 91 (91 only there), porsche 73 (73 only there).

## ocean-rain
km 0.69, Ocean Drive, x 3125.9 z -422.7, 19:30, rain, sun -25.5 degrees. Car over the drawn road: 0.01 m. Loaded: lamps_lit:28, lamps_with_shadow:3, parked:20, people:121, probes:7, sun_or_moon:false, tiles:76, traffic:61.

**Everything on: GPU 83.39 ms, frame 100.81 ms (9.9 fps), CPU 7.88 ms.** Drift over the spot 0.00 ms. Seen 1.87 M triangles in 1269 draw calls, shadows 1.55 M in 637. Video memory 2657 MB.

| render pass | ms |
|---|---|
| Render Opaque Pass | 28.64 |
| Render Depth Pre-Pass | 10.49 |
| Tonemap | 8.73 |
| Depth of Field | 7.59 |
| Render 3D Transparent Pass | 6.06 |
| Process SSR | 3.56 |
| Render 3D Cluster Elements | 3.53 |
| Process Post Transparent Compositor Effects | 2.62 |
| Render CanvasItems | 2.00 |
| Render Directional/SpotLight Shadows | 2.00 |
| Render Motion Pass | 1.65 |
| Setup Sky | 1.23 |
| Glow | 0.94 |
| Process SSAO | 0.70 |
| Process Post Sky Compositor Effects | 0.64 |
| Post-Process ReflectionProbe, Step 1 | 0.59 |
| Render Fog | 0.55 |
| Render Sky | 0.45 |
| Bake 3D Cluster | 0.38 |
| Post-Process ReflectionProbe, Step 2 | 0.29 |
| Copy Final Framebuffer (SSIL/SSR) | 0.25 |
| Filter Fog | 0.18 |
| Post-Process ReflectionProbe, Step 3 | 0.15 |
| Prepare Depth for SSAO/SSIL | 0.11 |
| Pack 3D Cluster Elements | 0.08 |
| Update GPUParticles | 0.07 |


Graphics memory of the parts in MB, counted from their meshes and textures: city 275 (270 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 146 (146 only there), cast 27 (27 only there), parked 17 (2 only there), traffic 28 (13 only there), ocean 91 (91 only there), porsche 73 (73 only there).

## causeway
km 5.51, MacArthur Causeway, x 165.5 z 78.5, 10:00, clear, sun 30.7 degrees. Car over the drawn road: 0.00 m. Loaded: lamps_lit:0, lamps_with_shadow:0, parked:0, people:0, probes:7, sun_or_moon:true, tiles:93, traffic:27.

**Everything on: GPU 67.88 ms, frame 73.08 ms (13.7 fps), CPU 4.76 ms.** Drift over the spot 0.00 ms. Seen 1.27 M triangles in 469 draw calls, shadows 648 k in 250. Video memory 2817 MB.

| render pass | ms |
|---|---|
| Render Opaque Pass | 17.71 |
| Render Depth Pre-Pass | 10.51 |
| Process Post Transparent Compositor Effects | 8.70 |
| Depth of Field | 8.29 |
| Tonemap | 5.04 |
| Process SSCS | 4.41 |
| Process SSR | 3.23 |
| Render CanvasItems | 2.05 |
| Setup Sky | 1.36 |
| Render Directional/SpotLight Shadows | 1.36 |
| Render Motion Pass | 1.33 |
| Render 3D Cluster Elements | 0.98 |
| Glow | 0.94 |
| Process SSAO | 0.73 |
| Render Sky | 0.66 |
| Process Post Sky Compositor Effects | 0.63 |
| Render 3D Transparent Pass | 0.45 |
| Bake 3D Cluster | 0.33 |
| Copy Final Framebuffer (SSIL/SSR) | 0.15 |
| Prepare Depth for SSAO/SSIL | 0.09 |
| Setup Shadows | 0.06 |


Graphics memory of the parts in MB, counted from their meshes and textures: city 248 (246 only there), facade parts 0 (0 only there), street parts 18 (16 only there), plants 174 (174 only there), cast 27 (27 only there), parked 0 (0 only there), traffic 18 (18 only there), ocean 91 (91 only there), porsche 73 (73 only there).

## brickell
km 11.61, Brickell Avenue, x -2939.9 z 1308.3, 10:00, clear, sun 30.7 degrees. Car over the drawn road: 0.04 m. Loaded: lamps_lit:0, lamps_with_shadow:0, parked:1, people:120, probes:7, sun_or_moon:true, tiles:82, traffic:63.

**Everything on: GPU 98.18 ms, frame 101.23 ms (9.9 fps), CPU 7.89 ms.** Drift over the spot 0.00 ms. Seen 2.37 M triangles in 771 draw calls, shadows 1.89 M in 511. Video memory 2977 MB.

| render pass | ms |
|---|---|
| Render Opaque Pass | 32.95 |
| Render Depth Pre-Pass | 19.70 |
| Process Post Transparent Compositor Effects | 7.89 |
| Depth of Field | 7.84 |
| Process SSR | 4.83 |
| Tonemap | 4.77 |
| Process SSCS | 4.75 |
| Render Directional/SpotLight Shadows | 2.84 |
| Render CanvasItems | 2.11 |
| Render Motion Pass | 1.35 |
| Setup Sky | 1.28 |
| Render 3D Cluster Elements | 0.97 |
| Glow | 0.91 |
| Process SSAO | 0.89 |
| Render 3D Transparent Pass | 0.78 |
| Process Post Sky Compositor Effects | 0.72 |
| Bake 3D Cluster | 0.45 |
| Render Sky | 0.23 |
| Copy Final Framebuffer (SSIL/SSR) | 0.17 |
| Prepare Depth for SSAO/SSIL | 0.12 |
| Post-Process ReflectionProbe, Step 7 | 0.06 |
| Setup Shadows | 0.06 |


Graphics memory of the parts in MB, counted from their meshes and textures: city 309 (308 only there), facade parts 0 (0 only there), street parts 19 (18 only there), plants 198 (198 only there), cast 26 (26 only there), parked 5 (0 only there), traffic 28 (23 only there), ocean 91 (91 only there), porsche 73 (73 only there).
