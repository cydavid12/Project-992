shader_type spatial;
render_mode diffuse_burley;
// Road surface for rt/worldgen tiles: lanes come from the tile's wear map (r wheel paths, g oil line, b distance to the kerb / 1.6 m, a repairs), paint is separate.
#define WEAR_MAP
#include "road.gdshaderinc"
#include "neon_light.gdshaderinc"
uniform sampler2D wear_t : filter_linear_mipmap, repeat_disable, hint_default_black;
uniform float lane_tone : hint_range(0, 1) = 0.0;   // the whole driven width darker than the parking and the shoulders
uniform float traffic : hint_range(0, 1) = 0.9;
varying vec3 tl;
void vertex() { wpos = WORLD_POS; tl = VERTEX; }
// Smooth (B-spline) reading of the repairs: their half-metre pixels would show as waves along every cut.
float cut(vec2 uv) { vec2 z = vec2(textureSize(wear_t, 0)), q = uv * z - .5, i = floor(q), f = q - i, g = 1. - f, a = g * g * g / 6., b = (4. - 3. * f * f * (2. - f)) / 6., d = f * f * f / 6., c = 1. - a - b - d, u = a + b, v = c + d;
	vec4 k = vec4(i - .5 + b / u, i + 1.5 + d / v) / z.xyxy; return mix(mix(textureLod(wear_t, k.zw, 0.).a, textureLod(wear_t, k.xw, 0.).a, u.x), mix(textureLod(wear_t, k.zy, 0.).a, textureLod(wear_t, k.xy, 0.).a, u.x), u.y); }
void fragment() {
	vec4 m = texture(wear_t, tl.xz / 256.); if (m.a > .004 && length(VERTEX) < min(60., p992_plain)) m.a = cut(tl.xz / 256.); float e = m.b * 1.6; if (m.b > .98) e = 2.;
	Road R = road_surface(UV, vec2(2., e), traffic, 0., vec3(1.), 1., length(VERTEX), m);
	if (lane_tone > 0.) { vec4 w = textureLod(wear_t, tl.xz / 256., 2.); R.alb *= 1. - lane_tone * smoothstep(.03, .15, w.r + w.g) * (.65 + .7 * vnoise(wpos.xz * .05 + 9.)); }
	weather(R.alb, R.rough, R.spec, R.n, R.ao, R.h, R.low, R.porous, wpos.xz, p992_time, R.cleared);
	ALBEDO = R.alb; ROUGHNESS = clamp(R.rough, .04, 1.); SPECULAR = R.spec; AO = R.ao; AO_LIGHT_AFFECT = .35;
	EMISSION = p992_neon_ground(wpos, normalize(wpos - p992_origin - CAMERA_POSITION_WORLD), ALBEDO, ROUGHNESS, p992_wetness);      // colour of signs and lit fronts
	vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz); vec3 t = normalize(vec3(R.n.x, 1.6, -R.n.y)); NORMAL = normalize((VIEW_MATRIX * vec4(normalize(gn + vec3(t.x, 0., t.z)), 0.)).xyz);
}
