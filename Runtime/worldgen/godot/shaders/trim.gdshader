#include common
render_mode diffuse_burley;
void fragment() {
	float n = texture(noise_t, UV * 0.7).g;
	ALBEDO = COLOR.rgb * mix(0.9, 1.03, n);
	ROUGHNESS = COLOR.a + 0.1 * n;
	METALLIC = 0.0;
}
#include bounce
