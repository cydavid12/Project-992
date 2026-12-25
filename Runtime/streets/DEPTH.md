# Depth

Parallax from the scan height, inside about 15 m, and only while one pixel covers less than a few centimetres. Four steps, stop on the hit, then a secant. The shift scales with that fade, so the end of the effect does not pop. The march reads textureLod with the same two-copy blend as scan(). The colour sample stays texture().

Asphalt amplitude is 8 mm times relief (about 11 mm in Miami). Cracks, gutter joints and concrete joints are in the height the ray tests, so paint, cracks and stones share one point. Pavement joints and the groove against the kerb are about 6 mm, with dirt and damp in the cut and a pale worn arris. The kerb face is real geometry and is not marched.

The slope of a crack or a joint is added to the normal, so the existing lighting shades it toward the sun and toward the lamps. Contact darkening applies where the ray travelled further than a flat patch. Set the material uniform depth_on to 0 on road, marks, pave and paint. The march returns before any extra sample.

The paint keep formula is unchanged, including .35*(1 − height). It is evaluated at the displaced point, and the existing crack term still drops paint in the cuts. Weather receives a lower height in those cuts, so water reaches them first. Dry colour does not read height. The region colour values were left as calibrated.

Texture samples, Miami, counted in the source, not on the GPU. Road with no parallax, nearer than 80 m: 8 texture() calls (scan 4, macro 2, wear 2). Past 80 m: 4. With the march: up to 16 textureLod (five height reads × 3, plus one broad wear), and fewer when the ray hits early. Pave nearer than the fade: 7 texture(), plus up to 10 textureLod on a slab top. depth_on 0, or past the fade: those extras are not taken. In these frames the road past the fade matches the before pictures (mean absolute difference under 0.01 of 255).

What still looks wrong, and what was not checked. Close joint edges still stair a little. The kerb face has no parallax. Patch rims and iron covers are in the shader; these cameras did not land on one. Wet weather, camera motion, the whole city, and a frame time on the M5 were not run. The pictures are lavapipe. gdr lives in this folder; the host cannot install it on the system PATH. shot.sh puts the folder on PATH itself.

Shader test, after the last edit: road, marks, pave, furniture, road_wg, paint_wg, pave_wg each printed ok.
