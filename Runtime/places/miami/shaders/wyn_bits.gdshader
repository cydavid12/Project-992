#include common
render_mode diffuse_burley;
// Small metal and wood on the walls of Wynwood: frames, pipes, lamps, copings, bars. COLOR.rgb paint, COLOR.a roughness.
// CUSTOM0: x light at night in cd/m2 (lamps), y metal, z rust. One texture read.
varying vec4 cu;
void vertex() { cu = CUSTOM0; }
void fragment() {
	vec4 n = texture(noise_t, UV * vec2(0.55, 0.31) + cu.z * 0.37);
	float rust = smoothstep(0.93 - 0.35 * cu.z, 1.0, n.a * 0.6 + n.b * 0.4) * cu.z;
	vec3 c = COLOR.rgb * mix(0.84, 1.04, n.r);
	ALBEDO = mix(c, vec3(0.17, 0.075, 0.035) * (0.6 + 0.8 * n.b), rust);
	ROUGHNESS = clamp(mix(COLOR.a + 0.14 * (n.g - 0.5), 0.92, rust) - 0.2 * p992_wetness, 0.05, 1.0);
	METALLIC = cu.y * (1.0 - rust);
	EMISSION = COLOR.rgb * cu.x * smoothstep(0.05, 0.6, p992_night);
}
#include bounce
