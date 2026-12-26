// Test street only: asphalt east of the kerb (x > -5.65), pink pavement slabs west of it. The city uses Runtime/streets instead.
shader_type spatial;
global uniform float p992_wetness;
uniform sampler2D noise_t : filter_linear_mipmap_anisotropic, repeat_enable;
#include "neon_light.gdshaderinc"
varying vec3 w; varying vec3 wn;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
void fragment() {
	vec3 n = texture(noise_t, w.xz * 0.05).rgb, m = texture(noise_t, w.xz * 0.9).rgb; bool road = w.x > -5.7; vec2 j = abs(fract(w.xz / 1.5) - 0.5) * 1.5;
	vec3 c = road ? vec3(0.085) * (0.6 + 0.8 * m.b) * (0.8 + 0.4 * n.r) : mix(vec3(0.36, 0.17, 0.14), vec3(0.44, 0.25, 0.20), n.g) * (0.85 + 0.3 * m.b) * (1.0 - 0.5 * smoothstep(0.735, 0.745, max(j.x, j.y)));
	if (road && abs(w.x - 0.0) < 0.06 && fract(w.z / 12.0) < 0.3 || road && abs(w.x + 3.6) < 0.06) c = vec3(0.5);
	float wet = p992_wetness * (road ? 1.0 : 0.8); float pud = wet * smoothstep(0.55, 0.7, n.g * 0.7 + n.r * 0.3);
	ALBEDO = c * mix(1.0, 0.45, wet); ROUGHNESS = mix(mix(0.85, 0.32, wet), 0.05, pud); SPECULAR = 0.5;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4((m.r - 0.5) * 0.3, 0.0, (m.g - 0.5) * 0.3, 0.0)).xyz * (1.0 - pud));
#ifdef P992_NEON
	EMISSION = p992_neon_ground(w, normalize(w - CAMERA_POSITION_WORLD), ALBEDO, ROUGHNESS, wet);
#endif
}
