# Gold frame recipe (lib/goldframe, 25 December 2026)

Study closed early by the coordinator. **Not delivered:** the 2560x1664 final at high samples, its full-size motion-blur twin, the blind sheet with key (tool written, never run), kerb and verge in 3D. What exists are previews; nothing here is claimed to pass a blind test.

Pictures in `Handoff/renders/gold/`: `best_preview_1600.jpg` (best picture: 1600 px, 48 samples, denoised, 4k panorama), `crop_full_scale_stage5.jpg` (upper left at final pixel scale, 16k panorama), `stages_photo_car_then_3d.jpg` (photograph, car in it, with 3D road, paint, barriers), `road_photo_above_3d_below.jpg`, `blur_test_960.jpg`, `building_test_fails.jpg`.

## Recipe, in order (code in `Benchmarks/gold/`)
1. **Light with one real, unclipped photograph.** Poly Haven `wide_street_01` (CC0, 16k HDR, sun peak 191,000). World = that panorama only, strength 1. No added sun, no sky model.
2. **Measure it** (`measure.py`): lens height 1.72 m (from a parked car against the horizon; rough), road heading, irradiance on level ground E = (8.82, 7.96, 7.30), top-down ground map for kerb lines.
3. **Camera at the photographer's lens position**, 35 mm on 36 mm, pitched at the car 6.2 m ahead. Then the photograph behind and the ground under the car agree exactly.
4. **Photographed road as a material:** project the panorama from the lens point onto a level disc, diffuse albedo = pi x radiance / E. Unshadowed it equals the photograph; the car's shadow and bounce come out in the photograph's own light. Fade to the bare photograph at 30 to 48 m.
5. **View:** AgX, Base Contrast, exposure +1.0. Same finish on everything (`finish.py`: 0.4 to 0.6 px softness, luminance grain).
6. **3D road** (`replace3d.py`): Poly Haven `clean_asphalt` 4k (CC0), two rotated copies swapped by a 7 m noise; `aerial_asphalt_01` (CC0) luminance for +-10 % macro tone. Tint (0.80, 0.75, 0.69), contrast x1.5 about the scan mean, specular 0.35. Then dust drifts, tyre rubber bands, 3 to 8 mm chips, stains, 3.9 m paver joints. Cross-fade into the photograph at edges and 60 to 95 m.
7. **Lane paint:** 0.15 m, ragged edge, worn off the aggregate's high points, albedo 0.24 to 0.44 (not white).
8. **Objects:** Poly Haven `concrete_road_barrier` and `water_manhole_cover` scans (CC0), each copy turned, nudged and toned; steel lamp posts with bevels and dull zinc.
9. **Blur:** car and camera keyframed together, shutter 0.3 of a frame, centred (`--blur`).

## Largest gains, in order
1. Real photographed light and reflections (replaces sky model plus sun lamp). 2. Camera matched to the photograph's lens point and horizon. 3. Road built to measured numbers: the scan alone had the right albedo (0.063 against 0.061) and still looked like a grey sheet; after dirt layers its mean display value matches the photograph within 1 % in three regions. 4. Shared softness and grain.

## What still gives it away
- **The car**, at full size: large flat grey plastic around the plate, no shut lines, lumpy lower bumper, soft tyre detail. It is the weakest part of the frame.
- Barrier copies repeat one stain pattern. 3D posts are cleaner and sharper than photographed ones.
- Near 3D road is grainier than the photographed road at 64 samples (fine detail 5.4 against 1.55); never checked at final samples. Road in shadow is about 15 % too light.
- Lane paint and 3D road end by fading at 95 m.
- With blur, the photographed mid-distance does not get true parallax blur.
- Scale rests on a rough lens-height estimate.

## What must change
- **Car (for rt/vehicle; Vehicle/ untouched, done in `carfix.py`):** remove per-flake normals from the paint (sandpaper sparkle; carry the spread in roughness 0.37); neutral silver, face (0.66, 0.67, 0.68), flop (0.40, 0.41, 0.43); rear side blades hide the rear tyres from the chase camera so the car floats; TrimBlack x0.45 and UnderbodyBlack x0.6 (black plastic is 0.03 to 0.05); close the floor slits that leak sun into the shadow; add dust on the lower body; model shut lines and the rear bumper.
- **Road:** albedo 0.06 to 0.08, rising with distance through specular; never a clean scan alone; layers above; paint worn and grey.
- **Buildings:** library tower among photographed ones failed at once (uniform window grid, flat dark glass, flat podium texture, razor edges, no haze, no occlusion by trees). Keep photographic or scanned backdrops beyond about 100 m until rebuilt.
- **People:** not tested.
- **Light for every place:** a photographed panorama of matching weather as the only light source, measured as in step 2.

Assets: all Poly Haven, CC0, listed with authors and checksums in `Benchmarks/gold/sources.json`; `python3 Benchmarks/gold/fetch.py all` restores them to `cache/gold/`.
