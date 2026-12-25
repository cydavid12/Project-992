#include common
render_mode diffuse_burley, blend_mix, depth_draw_never;
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 w;
void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin;
}
void fragment() {
	vec2 uv = UV / 3.0;
	vec4 a = texture(a_t, uv);
	float n = texture(noise_t, w.xz / 2.3).g, b = texture(noise_t, w.xz / 29.0).r, g = texture(noise_t, w.xz / 0.71).b;
	float lum = dot(a.rgb, vec3(0.333)) / 0.4;
	float worn = 1.0 - COLOR.a;
	float keep = smoothstep(0.0, 0.35, n * 0.55 + g * 0.35 + 0.30 * (1.0 - b) + 0.18 * (lum - 1.0) - worn * 0.9 + 0.08);
	ALBEDO = COLOR.rgb * mix(0.74, 1.0, n) * mix(0.8, 1.05, clamp(lum * 0.7, 0.0, 1.0));
	ALPHA = keep * 0.96;
	float r = 0.62, sp = 0.5; vec3 c = ALBEDO; vec2 wt = wet_ground(c, r, sp, p992_wet.z, p992_wet.w, 0.2, clamp(mix(b, n, 0.55) * 1.5 - 0.25, 0.0, 1.0), 0.5, wet_open(w, vec2(0.0)), w.xz); ALBEDO = c; ROUGHNESS = r; SPECULAR = sp;
	NORMAL = bump(normalize(NORMAL), VERTEX, uv, texture(n_t, uv).xyz, 0.5 * (1.0 - 0.5 * wt.x) * (1.0 - 0.9 * wt.y));
}
