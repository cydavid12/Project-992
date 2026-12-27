#include common
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley;
void fragment() {
	float up = dot(NORMAL, VIEW_MATRIX[1].xyz);      // frames, sills, pipes, machines: dust on what faces the sky, shade below
	ALBEDO = COLOR.rgb * (1.0 - 0.30 * smoothstep(-0.2, -0.9, up)) * mix(vec3(1.0), vec3(0.74, 0.71, 0.65), smoothstep(0.4, 0.9, up));
#if P992_LOD < 2
	vec4 n = texture(noise_t, UV * 0.7); ALBEDO *= mix(0.84, 1.08, n.g) * (1.0 - 0.22 * smoothstep(0.55, 0.85, n.r));      // from 620 m a rail is thinner than a pixel
#endif
	ROUGHNESS = min(COLOR.a + 0.05, 1.0);                        // no noise here: the pre-pass would have to read it as well
}
#include bounce
