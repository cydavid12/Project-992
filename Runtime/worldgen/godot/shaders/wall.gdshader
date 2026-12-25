#include common
render_mode diffuse_burley;
// Painted plaster or concrete. COLOR.rgb wall colour, COLOR.a age 0..1, UV metres along and up, UV2.x height of the wall top above the pavement
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform float size = 2.4;
uniform float bumpiness = 0.7;
uniform float gloss = 0.0;
varying vec3 w;
#include wallfn
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; CUSTOM0_v = CUSTOM0; }
void fragment() {
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec2 p = UV;
	vec3 c = vec3(0.0); float r = 1.0; 
	wall_colour(p, wn, w, UV2.x, CUSTOM0_v.y, COLOR, c, r);
	float px = max(length(fwidth(p)), 1e-4), top = UV2.x - p.y;
	if (UV2.x > 0.01 && top > 0.0) wall_wear(top, p, COLOR.a, px, c, r);
	ALBEDO = c;
	ROUGHNESS = mix(r, 0.35, p992_wetness * 0.6) - gloss;
	NORMAL = bump(wall_waves(normalize(NORMAL), VERTEX, p, px, COLOR.a), VERTEX, p / size, texture(n_t, p / size).xyz, bumpiness);
}
#include bounce
