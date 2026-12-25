shader_type spatial;
render_mode blend_premul_alpha, cull_back, depth_draw_never;
// Shop window: clear, the street mirrored in it, stronger at a flat angle.
void fragment() {
	float f = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 5.0); ALBEDO = vec3(0.0); ROUGHNESS = 0.02; SPECULAR = 0.6; METALLIC = 0.0;
	ALPHA = clamp(0.07 + 0.5 * f, 0.0, 1.0); PREMUL_ALPHA_FACTOR = 1.0;
}
