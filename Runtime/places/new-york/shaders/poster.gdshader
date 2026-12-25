#include common
render_mode diffuse_burley;
// Pasted bills. UV 0..1 (v down), UV2 size in metres, CUSTOM0 (picture number, seed, age)
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
varying flat vec4 cu;
void vertex() { cu = CUSTOM0; }
void fragment() {
	vec2 cell = vec2(mod(cu.x, 8.0), floor(cu.x / 8.0)); vec2 p = clamp((UV - 0.5) * vec2(0.72, 1.0) + 0.5, 0.006, 0.994);
	vec3 c = texture(a_t, (cell + p) / vec2(8.0, 4.0)).rgb;
	vec2 m = UV * UV2 + cu.y; float a = texture(noise_t, m * 0.9).r, b = texture(noise_t, m * 3.1).g;
	c = mix(c, vec3(dot(c, vec3(0.3, 0.6, 0.1))) * vec3(1.0, 0.97, 0.88), 0.25 + 0.4 * cu.z) * mix(0.55, 0.85, a);
	float edge = min(min(UV.x, 1.0 - UV.x) * UV2.x, min(UV.y, 1.0 - UV.y) * UV2.y);
	float torn = smoothstep(0.02, 0.0, edge - 0.16 * smoothstep(0.62, 0.95, b * 0.5 + a * 0.5) * (0.4 + cu.z));
	ALBEDO = mix(c * 0.7, vec3(0.46, 0.44, 0.40) * (0.6 + 0.5 * b), torn); ROUGHNESS = mix(0.8, 0.35, p992_wetness * 0.6);
}
