#include common
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley;
void fragment() {
	ALBEDO = COLOR.rgb;
#if P992_LOD < 2
	ALBEDO *= mix(0.9, 1.03, texture(noise_t, UV * 0.7).g);      // from 620 m a rail is thinner than a pixel
#endif
	ROUGHNESS = min(COLOR.a + 0.05, 1.0);                        // no noise here: the pre-pass would have to read it as well
}
#include bounce
