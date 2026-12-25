#include common
#ifndef P992_CHEAP
#define P992_CHEAP 1
#endif
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley;
void fragment() {
#if P992_LOD >= 3
	ALBEDO = COLOR.rgb; ROUGHNESS = COLOR.a; METALLIC = 0.0;   // a railing at 1.5 km is a few pixels; the noise grain is not one of them
#else
	float n = texture(noise_t, UV * 0.7).g;
	ALBEDO = COLOR.rgb * mix(0.9, 1.03, n);
	ROUGHNESS = COLOR.a + 0.1 * n;
	METALLIC = 0.0;
#endif
}
#if P992_CHEAP == 0
#include bounce
#else
#include cheap
void light() {
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	vec3 d; vec3 s;
	cheap_terms(1.0, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, LIGHT_IS_DIRECTIONAL ? 1.0 : 0.0, up, ROUGHNESS, 0.5, 0.0, vec3(0.04), 0.0, d, s);
	DIFFUSE_LIGHT += d; SPECULAR_LIGHT += s;
}
#endif
