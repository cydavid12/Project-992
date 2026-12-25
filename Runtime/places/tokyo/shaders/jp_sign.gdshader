#include common
render_mode diffuse_burley;
// Acrylic light box. UV atlas, CUSTOM0 = (seed 0..1, gain). By day the face is lit from outside and faintly from within; after dusk the tubes make it the light of the street. Emission in nits.
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic;
varying flat vec2 cu;
void vertex() { cu = CUSTOM0.xy; }
void fragment() {
	vec3 c = texture(a_t, UV).rgb;
	float on = step(0.05, cu.x);                                   // a few boxes are dark
	float even = smoothstep(0.02, 0.45, p992_night);
	float dying = cu.x > 0.985 ? step(0.25, hash(vec2(floor(p992_time * 9.0), cu.x))) : 1.0;
	ALBEDO = c * 0.72;
	ROUGHNESS = 0.32; SPECULAR = 0.45;
	EMISSION = c * on * dying * cu.y * even * mix(250.0, 700.0, fract(cu.x * 7.3));
}
#include bounce
