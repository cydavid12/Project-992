# Contact shade

Soft ground shade under cars, posts, benches, people and planters. One quad each (2 triangles, 0 textures, no shadow pass). It is dark at the tyres and under the body, and fades outward. The wide part closes where a real sun or lamp shadow already falls, so it does not draw a second edge. A tight core stays, to fill the gap shadow bias leaves at the feet.

Pictures, 1280x720, each under 1.5 MB: `Handoff/renders/light/contact_before_*.jpg` and `contact_after_*.jpg`. The lamp close-ups are the stripe test. At the engine spot default (bias 0.03, normal 1.0) a 512 px slot bands the van's rear. `shadow_fit` at that slot is bias 0.20, normal 0.71, and the bands are gone. 1024 px (balanced, one slot per quadrant of a 2048 atlas) fits to 0.10 / 1.0. 256 px fits to 0.40 / 0.50. Anchor is an LED at 9.5 m, 72°, blur 1.4, filter quality 2. `light_size` stays 0.

Sun keeps its 0.53° angular size, so the penumbra grows with distance from the caster. `presets.shadows` sets blur 0.42, bias 0.05, normal bias 0.8. The before frame is blur 1, bias 0.04, normal 1.2. On the box scene the two frames differ by at most 10 grey levels, and open ground stays within 4 levels, so the lower blur does not add acne. The sun pictures use the night exposure and 80 lux so the frame is not clipped. Production still uses real lux through the light rig.

Balanced SSAO (already one pass, half resolution, quality low): radius 1.15, intensity 2.1, power 1.5, detail 0.85, horizon 0.05, sharpness 0.98, light affect 0. Screen-space contact stays the app flag (`contact` on from balanced up). It is not turned on from `shadows()`, or battery would get it back. SSIL stays off at balanced.

Lavapipe on this box scene, not a Mac cost: Process SSAO about 12–31 ms, Process SSCS about 120–150 ms in the sun shot. The quad does not add a pass. `VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME` counts vertices: 4282 visible and 8544 in the shadow pass with the shade on (5 quads). Cap 900 street objects, then 1100 with cars.

Off: `shadow_plan.contact = false` hides the quad and the old foot blob returns. `env.ssao_enabled = false` drops SSAO. Sun and moon `shadow_contact_shadows_allow = false` drops screen-space contact (battery already does this).

Not checked: Apple Metal, 30 fps, the real city, flicker while driving. No millisecond here is a device cost.
