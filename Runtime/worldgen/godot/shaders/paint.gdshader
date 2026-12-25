#include common
render_mode diffuse_burley, blend_mix, depth_draw_never;
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 w;
void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin;
}
void fragment() {
	vec2 uv = w.xz / 3.0;
	vec4 a = texture(a_t, uv);
	float n = texture(noise_t, w.xz / 2.3).g, b = texture(noise_t, w.xz / 29.0).r, g = texture(noise_t, w.xz / 0.71).b;
	float lum = dot(a.rgb, vec3(0.333)) / 0.4;
	float worn = 1.0 - COLOR.a;
	float keep = smoothstep(0.0, 0.35, n * 0.55 + g * 0.35 + 0.30 * (1.0 - b) + 0.18 * (lum - 1.0) - worn * 0.9 + 0.08);
	ALBEDO = COLOR.rgb * mix(0.74, 1.0, n) * mix(0.8, 1.05, clamp(lum * 0.7, 0.0, 1.0)) * mix(1.0, 0.6, p992_wetness);
	ALPHA = keep * 0.96;
	ROUGHNESS = mix(0.62, 0.12, p992_wetness);
	NORMAL = bump(normalize(NORMAL), VERTEX, uv, texture(n_t, uv).xyz, 0.5);
}
