// Light that a lamp or a neon sign throws on the wall, the awning or the pavement: added on top, only at night. UV = -1..1 across the pool,
// UV2.x = strength (1 = about 9 cd/m2 at the middle; night white is near 14), UV2.y = 0 round pool / 1 band that fades along V only.
shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, shadows_disabled, ambient_light_disabled, specular_disabled;
global uniform float p992_night;
void fragment() {
	float r = UV2.y > 0.5 ? abs(UV.y) : length(UV); float f = UV2.y > 0.5 ? max(1.0 - r, 0.0) * (0.55 + 0.45 * sin(UV.x * 23.0) * sin(UV.x * 7.0 + 1.0)) * smoothstep(1.0, 0.8, abs(UV.x)) : pow(max(1.0 - r, 0.0), 2.0);
	ALBEDO = vec3(0.0); ROUGHNESS = 1.0; SPECULAR = 0.0; EMISSION = COLOR.rgb * f * UV2.x * p992_night * 9.0;
}
