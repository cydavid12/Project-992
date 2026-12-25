// Drinking glasses near the road: a clear shell, bright at its rim. Blended, only within 15 m (the big goblets 24 m); no texture.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, shadows_disabled;
global uniform float p992_night;
varying flat float lit;
void vertex() { lit = max(INSTANCE_CUSTOM.z, 0.0); }
void fragment() {
	float f = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.5); ALBEDO = vec3(0.8, 0.85, 0.86); METALLIC = 0.0; ROUGHNESS = 0.04; SPECULAR = 0.6; ALPHA = 0.06 + 0.5 * f;
	EMISSION = vec3(1.0, 0.72, 0.45) * lit * p992_night * (0.4 + 4.0 * f);
}
