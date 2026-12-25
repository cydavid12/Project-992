// Trunks, branches, stalks, tree pits
#include "festive.gdshaderinc"
uniform bool wrapped = false;
uniform sampler2D tex_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;       // colour, roughness
uniform sampler2D tex_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 tint : source_color = vec4(1.); uniform bool plain = false; uniform float tile = 1.; uniform float height = 10.; uniform vec2 lod_range = vec2(0.); uniform vec2 lod_least = vec2(0.); uniform bool ends = false; uniform float moss = 0.; uniform int bake = 0; uniform float ring = 0.;
varying flat vec4 v_inst; varying flat float v_fade; varying vec3 v_loc;
void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz; v_inst = INSTANCE_CUSTOM; v_loc = VERTEX; vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
#ifdef N_SOLID
	float f = 1.;
#else
	float f = bake > 0 ? 1. : ends ? n_sink(root, eye, lod_range.y, v_inst.w) : n_fade(root, eye, lod_range, v_inst.w, lod_least);
	if (ends && bake == 0) { VERTEX *= f; f = step(.001, f); }
#endif
	v_fade = f; vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz; float sc = length(MODEL_MATRIX[1].xyz);
	if (bake == 0) { w += n_wind(root, w, VERTEX.y * sc, UV2.x * sc, UV2.y, 0.); VERTEX = (inverse(MODEL_MATRIX) * vec4(w, 1.)).xyz; } if (f == 0.) VERTEX = vec3(0.);
	vec3 u = abs(NORMAL.y) < .99 ? vec3(0., 1., 0.) : vec3(1., 0., 0.); TANGENT = normalize(cross(u, NORMAL)); BINORMAL = cross(NORMAL, TANGENT);
}
void fragment() {
#ifndef N_SOLID
	if (bake == 0 && n_hidden(v_fade, FRAGCOORD.xy)) discard;
#endif
	vec4 a = plain ? vec4(1., 1., 1., .55) : texture(tex_a, UV / tile); vec3 c = a.rgb * tint.rgb; if (plain) c *= .8 + .4 * COLOR.r;
	c *= mix(.85, 1.12, n_noise(v_loc.xz * 3. + v_loc.y * 1.3 + v_inst.z * 40.)); if (ring > 0.) c *= mix(1. - ring, 1., smoothstep(.0, .22, abs(fract(v_loc.y / .13 + .06 * sin(v_loc.y * 5.)) - .5)));
	c = mix(c, c * vec3(.62, .72, .45), moss * smoothstep(1.6, .1, v_loc.y)); c *= mix(.62, 1., smoothstep(-.05, .5, v_loc.y));      // splash dirt at the foot
	if (!plain) NORMAL_MAP = texture(tex_n, UV / tile).rgb; NORMAL_MAP_DEPTH = 1.1; float up = (INV_VIEW_MATRIX * vec4(NORMAL, 0.)).y; float sn = p992_snow * smoothstep(.35, .7, up); c = mix(c, vec3(.82, .86, .92), sn);
	ALBEDO = c * mix(1., .6, p992_wetness); ROUGHNESS = mix(a.a, .35, p992_wetness * .6); SPECULAR = .3; AO = COLOR.g; AO_LIGHT_AFFECT = .35;
	if (wrapped && p992_festive.a > 0. && p992_night > .02 && v_loc.y < WRAP_TOP) EMISSION = festive_lamps(festive_tone(v_inst.z), UV.x, v_loc.y, length(fwidth(v_loc))) * p992_night;
	if (bake > 0) { vec3 o = (inverse(MODEL_MATRIX) * INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz; ALBEDO = vec3(0.); SPECULAR = 0.; AO = 0.; EMISSION = bake == 1 ? c : bake == 2 ? normalize(o) * .5 + .5 : bake == 3 ? vec3(COLOR.g) : bake == 4 ? vec3(.5) : vec3(1.); }
}
