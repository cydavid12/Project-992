shader_type spatial;
render_mode diffuse_burley;
// Road surface for rt/worldgen tiles: lanes come from the tile's wear map (r wheel paths, g oil line, b distance to the kerb / 1.6 m, a repairs), paint is separate.
#define WEAR_MAP
#include "road.gdshaderinc"
uniform sampler2D wear_t : filter_linear_mipmap, repeat_disable, hint_default_black;
uniform float traffic : hint_range(0, 1) = 0.9;
varying vec3 tl;
void vertex() { wpos = WORLD_POS; tl = VERTEX; }
void fragment() {
	vec4 m = texture(wear_t, tl.xz / 256.); float e = m.b * 1.6; if (m.b > .98) e = 2.;
	Road R = road_surface(wpos.xz, vec2(2., e), traffic, 0., vec3(1.), 1., length(VERTEX), m);
	weather(R.alb, R.rough, R.spec, R.n, R.ao, R.h, R.low, R.porous, wpos.xz, p992_time, R.cleared);
	ALBEDO = R.alb; ROUGHNESS = clamp(R.rough, .04, 1.); SPECULAR = R.spec; AO = R.ao; AO_LIGHT_AFFECT = .35;
	vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz); vec3 t = normalize(vec3(R.n.x, 1.6, -R.n.y)); NORMAL = normalize((VIEW_MATRIX * vec4(normalize(gn + vec3(t.x, 0., t.z)), 0.)).xyz);
}
