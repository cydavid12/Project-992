// Contact shade: the dark that gathers under umbrellas, planters, tables and awnings where they meet the ground. Multiplies what lies below.
// UV = -1..1 across the patch, UV2.x = depth of the shade (0..1), UV2.y = 0 round / 1 band fading along V.
shader_type spatial;
render_mode blend_mul, unshaded, depth_draw_never, cull_disabled, shadows_disabled;
void fragment() {
	float r = UV2.y > 0.5 ? max(abs(UV.y), pow(abs(UV.x), 6.0)) : length(UV); float f = smoothstep(1.0, 0.25, r);
	ALBEDO = vec3(1.0 - UV2.x * f);
}
