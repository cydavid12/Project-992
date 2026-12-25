shader_type spatial;
render_mode diffuse_burley, blend_mix, depth_draw_never;
// Lane paint of the bench: paint_wg.gdshader without its textures
#include "streets/thin.gdshaderinc"
varying float share;
void vertex() { share = 1.; if (PROJECTION_MATRIX[3][3] == 0.) THIN_MARK(vec3(UV.x, 0., -UV.y), vec3(UV2.x, 0., -UV2.y), share)
	vec4 v = MODELVIEW_MATRIX * vec4(VERTEX, 1.); v.xyz *= .9988; POSITION = PROJECTION_MATRIX * v; }
void fragment() { ALBEDO = vec3(.8); ROUGHNESS = .6; ALPHA = .95 * share; }
