// Neon tubes and lit letters from the sign sheet (red = glass tube, green = halo). COLOR = gas colour, alpha 0 = painted letters (no light).
shader_type spatial;
render_mode cull_back, depth_draw_never;      // never seen from behind, where the letters would read mirrored
global uniform float p992_night; global uniform float p992_time;
uniform sampler2D sign_t : filter_linear_mipmap_anisotropic, repeat_disable;
uniform float v_scale = 4.0;      // the sheet grows downwards: V is stored against 8192 rows (fx/street.py Signs.VH), pack.gd sets 8192 / height
void fragment() {
	vec2 t = texture(sign_t, UV * vec2(1.0, v_scale)).rg; float core = smoothstep(0.35, 0.6, t.r); float neon = step(0.5, COLOR.a);
	float flick = 0.93 + 0.07 * sin(p992_time * 50.0 + UV2.x * 7.0) * step(0.9, fract(UV2.x * 3.7));
	float on = mix(0.05, 1.0, p992_night) * flick * neon;
	vec3 tube = mix(COLOR.rgb * 0.75 + 0.12, mix(COLOR.rgb, vec3(1.0), 0.45), on);
	ALBEDO = mix(COLOR.rgb, tube, neon); ROUGHNESS = 0.25;
	EMISSION = (COLOR.rgb * 1.2 + 0.5) * core * on * 70.0 + COLOR.rgb * t.g * on * 8.0;
	ALPHA = clamp(core + t.g * on * 0.9, 0.0, 1.0);
}
