#include common
render_mode diffuse_burley;
void fragment() {
	float n = texture(noise_t, UV * 0.7).g;
	vec3 c = COLOR.rgb * mix(0.9, 1.03, n); float r = COLOR.a + 0.1 * n, sp = 0.5;
	wet_wall(c, r, sp, (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz, UV.x, 0.1, 9.0, 1.6, 1.0);
	ALBEDO = c; ROUGHNESS = r; SPECULAR = sp;
	METALLIC = 0.0;
}
#include bounce
