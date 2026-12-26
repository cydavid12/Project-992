shader_type spatial;
render_mode diffuse_burley;
// Road surface for rt/worldgen tiles: road coordinates in UV and UV2 (lane_uv.py), the tile's wear map (r tyre paths, g oil line, b distance to the kerb / 1.6 m), paint is separate.
#include "driven.gdshaderinc"
#include "neon_light.gdshaderinc"
uniform sampler2D wear_t : filter_linear_mipmap, repeat_disable, hint_default_black;
varying vec3 wpos; varying vec3 tl;
void vertex() { wpos = WORLD_POS; tl = VERTEX; }
void fragment() {
	Road R = driven(UV, UV2, texture(wear_t, tl.xz / 256.), wpos.xz, length(VERTEX));
	// after the rain the tyres dry their paths first; cracks, joints and hollows stay dark longest
	float w = WET, wet = w <= 0. ? 0. : clamp(w - (1. - w) * (1. - max(rain, p992_rain)) * R.dry * .9 * smoothstep(0., .1, w), 0., 1.);
	weather_at(R.alb, R.rough, R.spec, R.n, R.ao, R.h, R.low, 1., wpos.xz, p992_time, clamp(R.dry * 1.2 + .3 * traffic, 0., 1.), wet, PUD * .52);      // in the heaviest rain about a third stands under water: ruts, hollows, the kerb; the rest is wet stone
	ALBEDO = R.alb; ROUGHNESS = clamp(R.rough, .04, 1.); SPECULAR = R.spec; AO = R.ao; AO_LIGHT_AFFECT = .35;
	EMISSION = p992_neon_ground(wpos, normalize(wpos - p992_origin - CAMERA_POSITION_WORLD), ALBEDO, ROUGHNESS, wet);      // colour of signs and lit fronts
	vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz), t = normalize(vec3(R.n.x, 1.6, -R.n.y)); NORMAL = normalize((VIEW_MATRIX * vec4(normalize(gn + vec3(t.x, 0., t.z)), 0.)).xyz);
}
