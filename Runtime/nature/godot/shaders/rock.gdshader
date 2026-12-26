shader_type spatial;
render_mode diffuse_burley;
#include "nature.gdshaderinc"
#include "ground.gdshaderinc"
// Loose rocks wear the same scanned rock as the ground they came from; soil and moss creep up from below
uniform int layer = 0; uniform int foot = 2; uniform vec2 lod_range; uniform bool ends = false; uniform float height = 1.; uniform int bake = 0; uniform vec3 tint : source_color = vec3(1.);
varying vec3 v_l; varying vec3 v_n; varying flat vec4 v_i; varying flat float v_fade; varying flat float v_s;
instance uniform float field_q = 0.;
void vertex() { bool gone; v_fade = n_fade(MODEL_MATRIX[3].xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz, lod_range, field_q, vec2(0.), gone); v_s = length(MODEL_MATRIX[1].xyz); v_l = VERTEX * v_s; v_n = NORMAL; v_i = INSTANCE_CUSTOM; if (ends) VERTEX *= n_sink(MODEL_MATRIX[3].xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz, lod_range.y, field_q); if (gone) VERTEX = vec3(0.); }
void fragment() {
	if (n_hidden(v_fade, FRAGCOORD.xy)) discard; vec3 a = pow(abs(normalize(v_n)), vec3(5.)); a /= a.x + a.y + a.z; float dt = n_dither(FRAGCOORD.xy + 5.588238 * float(int(TIME * 60.) % 64)); vec2 uv = dt < a.x ? v_l.zy : dt < a.x + a.y ? v_l.xz : v_l.xy;      // one plane per pixel, mixed by temporal AA
	Lay L = g_layer(layer, uv / 2.4 + v_i.z * 7., 0.); vec3 wn = (INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz; vec3 c = L.c * mix(.82, 1.22, v_i.x) * tint; float low = smoothstep(.22, .0, v_l.y / max(v_s, .3) + (L.h - .5) * .15); c = mix(c, textureLod(ground_a, vec3(uv, float(foot)), 3.).rgb, low * .7);
	float lich = smoothstep(.55, .75, n_noise(uv * 3.1 + v_i.z * 30.) * .6 + n_noise(uv * 11.) * .4) * clamp(wn.y, 0., 1.); c = mix(c, c * vec3(1.05, 1.08, .72), lich * .6); float sn = p992_snow * smoothstep(.25, .6, wn.y + L.h * .2); c = mix(c, vec3(.82, .86, .92), sn);
	ALBEDO = c * mix(1., .6, p992_wetness * (1. - sn)); NORMAL_MAP = vec3(L.n * .5 + .5, 1.); NORMAL_MAP_DEPTH = .0; NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(L.n.x, L.n.y, 0., 0.)).xyz * .55); ROUGHNESS = mix(L.r, .35, p992_wetness * .7); SPECULAR = .3; AO = L.ao * mix(.55, 1., smoothstep(0., .25, v_l.y / max(v_s, .3))) * COLOR.g; AO_LIGHT_AFFECT = .3;
}
