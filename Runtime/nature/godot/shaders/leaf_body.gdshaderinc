// Leaf cards (tex_a, tex_n) and solid blades (card = false: colour ramp by tone, midrib, fibres, dry tips).
uniform bool card = true;
uniform sampler2D tex_a : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D tex_n : hint_default_white, filter_linear_mipmap, repeat_disable;
uniform vec3 col_old : source_color = vec3(.42, .40, .20);
uniform vec3 col_mid : source_color = vec3(.30, .38, .18);
uniform vec3 col_new : source_color = vec3(.42, .52, .25);
uniform vec3 col_dry : source_color = vec3(.50, .40, .26);
uniform float dry = .12; uniform float through = .55; uniform float rough = .6; uniform float height = 10.; uniform vec2 lod_range = vec2(0., 0.); uniform vec2 lod_least = vec2(0.); uniform bool ends = false;
instance uniform float shade_far = 0.; instance uniform float field_q = 0.;       // the detail factor of the plant's own field (0: nature_lod)
uniform int bake = 0;                     // for impostors: 1 colour, 2 normal, 3 occlusion, 4 and 5 light through the crown (CUSTOM1)
varying flat vec4 v_inst; varying flat float v_fade; varying vec3 v_soft; varying float v_up; varying vec4 v_open; varying flat vec2 v_mean;
#ifdef N_CORE
// The closed inside of a crown (plants.py core): the same shoots painted on its faces, two layers and darkness behind them. No hole, no discard: the depth pass reads no texture.
uniform float cell_m = .48; varying vec3 v_at; varying vec3 v_side;
vec4 shoot(vec2 q, vec2 gx, vec2 gy, float salt) {
	vec2 i = floor(q), f = fract(q); float r = n_hash(i + salt); if (r > .5) f = vec2(1. - f.x, f.y); if (fract(r * 7.) > .5) f = f.yx; if (fract(r * 13.) > .5) f.y = 1. - f.y; float k = floor(fract(r * 29.) * 3.);
	return textureGrad(tex_a, (vec2(mod(k, 2.), floor(k * .5)) + clamp(f, .01, .99)) * .5, gx * .5, gy * .5);
}
#endif
      // v_mean: thinness and shade of the whole atlas, for leaves beyond p992_plain

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz; v_inst = INSTANCE_CUSTOM; vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
#ifdef N_SOLID
	float f = 1.; if (shade_far > 0.) VERTEX *= 1. - smoothstep(.86, 1., distance(root, eye) / shade_far);          // a shadow grows out of the foot instead of being switched on at the edge of its reach
#else
	float f = bake > 0 ? 1. : ends ? n_sink(root, eye, lod_range.y, field_q) : n_fade(root, eye, lod_range, field_q, lod_least);
	if (ends && bake == 0) { VERTEX *= f; f = step(.001, f); }
#endif
	v_open = vec4(mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX) * CUSTOM1.xyz / length(MODEL_MATRIX[1].xyz), CUSTOM1.w);
	v_fade = f; vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz; float sc = length(MODEL_MATRIX[1].xyz);
	v_up = VERTEX.y / height; v_soft = NORMAL;
#ifdef N_CORE
	v_at = VERTEX / cell_m; v_side = NORMAL;
#endif
	if (bake == 0) { w += n_wind(v_inst.z, w, VERTEX.y * sc, UV2.x * sc, UV2.y, COLOR.b * .2 * sc); VERTEX = n_local(MODEL_MATRIX, w); }
	if (!card && bake == 0 && PROJECTION_MATRIX[3][3] == 0.) { w += n_widen(CUSTOM0, UV.x, w, mat3(MODEL_MATRIX) * NORMAL, MODEL_MATRIX, MAIN_CAM_INV_VIEW_MATRIX[3].xyz, abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y * .5); VERTEX = n_local(MODEL_MATRIX, w); }
	if (f == 0.) VERTEX = vec3(0.);
	if (card) v_mean = textureLod(tex_n, vec2(.5), 20.).ba;
	if (card) { vec3 u = abs(NORMAL.y) < .99 ? vec3(0., 1., 0.) : vec3(1., 0., 0.); TANGENT = normalize(cross(u, NORMAL)); BINORMAL = cross(NORMAL, TANGENT); }
}
void fragment() {
#ifndef N_SOLID
	if (bake == 0 && n_hidden(v_fade, FRAGCOORD.xy)) discard;
#endif
	vec3 c; float thin = 1., ao = COLOR.g; vec3 n = normalize(NORMAL);
#ifdef N_CORE
	vec3 an = abs(v_side); vec2 q = an.y > max(an.x, an.z) * 1.2 ? v_at.xz : an.x > an.z ? v_at.zy : v_at.xy, gx = dFdx(q), gy = dFdy(q); if (max(dot(gx, gx), dot(gy, gy)) > .25) { gx = vec2(.05, 0.); gy = vec2(0., .05); }
	vec4 a = shoot(q, gx, gy, 0.), b = shoot(q * 1.13 + vec2(.5, .43), gx, gy, 17.); float on_a = smoothstep(.35, .6, a.a), on_b = smoothstep(.35, .6, b.a); c = mix(mix(b.rgb * .30, b.rgb * .62, on_b), a.rgb, on_a) * mix(.68, 1.08, COLOR.r); ao *= mix(.55, 1., on_a);
	n = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(v_soft, 0.)).xyz + (vec3(a.g, b.g, a.r) - .3) * .5); thin = on_a * .8;
#else
	if (card) {
		vec4 a = texture(tex_a, UV, -1.); vec2 px = UV * vec2(textureSize(tex_a, 0)); float mip = .5 * log2(max(dot(dFdx(px), dFdx(px)), dot(dFdy(px), dFdy(px))));
		if (bake > 0) { if (a.a < .4) discard; }
#ifdef N_A2C
		else { ALPHA = a.a; ALPHA_SCISSOR_THRESHOLD = .25; ALPHA_ANTIALIASING_EDGE = .25; ALPHA_TEXTURE_COORDINATE = vec2(0.); }      // the engine makes the edge at .25 + .25 one pixel wide and turns it into covered samples
#else
		else if (a.a < .5) discard;          // every mip level keeps the covered share, so a hard edge neither thins nor fattens far crowns
#endif
		vec4 t = bake == 0 && -VERTEX.z > p992_plain ? vec4(.5, .5, v_mean) : texture(tex_n, UV); vec2 b = t.rg * 2. - 1.; thin = t.b; ao *= mix(1., t.a, .75);
		c = a.rgb * mix(.68, 1.08, COLOR.r); n = normalize(TANGENT * b.x * .8 + BINORMAL * b.y * .8 + normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(v_soft, 0.)).xyz));
	} else {
		float t = COLOR.r, r = fract(UV2.y * 37.7 + t * 91.3); c = t < .5 ? mix(col_old, col_mid, t * 2.) : mix(col_mid, col_new, t * 2. - 1.);
		float fib = sin(UV.x * 60. + r * 20.) * .5 + .5; c *= .90 + .14 * fib; c = mix(c, c * 1.25 + .02, smoothstep(.10, .0, abs(UV.x - .5)));
		c = mix(c, col_dry * (.7 + .6 * r), smoothstep(1. - dry * (.4 + 1.6 * r), 1.02, UV.y) * .9); ao *= mix(1., .8, smoothstep(.3, 0., UV.y));
	}
#endif
	float dead = v_inst.y; c = mix(c, vec3(dot(c, vec3(.45, .5, .05))) * vec3(1.35, 1.08, .62), clamp(dead * 1.3 - .3 + (COLOR.r - .5) * .4, 0., .85) * step(.001, dead));
	c *= 1.35;          // the ramps and atlases hold colours as photographs show whole crowns, shade included; a single leaf in the sun reflects more
	c *= mix(vec3(.88, .95, .90), vec3(1.13, 1.05, .98), v_inst.x);
	float sn = p992_snow * smoothstep(.15, .7, (INV_VIEW_MATRIX * vec4(n, 0.)).y + ao * .35) * smoothstep(.25, .7, ao); c = mix(c, vec3(.82, .86, .92), sn);
	ALBEDO = c * mix(1., .72, p992_wetness * .6); NORMAL = n; ROUGHNESS = mix(rough, .22, p992_wetness * .7); SPECULAR = .35; AO = pow(ao, 1.6); AO_LIGHT_AFFECT = 0.;
	BACKLIGHT = vec3(1.0, .98, .62) * through * thin * (1. - sn);
	if (bake > 0) { vec3 o = (inverse(MODEL_MATRIX) * INV_VIEW_MATRIX * vec4(n, 0.)).xyz; ALBEDO = vec3(0.); BACKLIGHT = vec3(0.); SPECULAR = 0.; AO = 0.; ROUGHNESS = 1.; vec3 op = (inverse(MODEL_MATRIX) * INV_VIEW_MATRIX * vec4(v_open.xyz, 0.)).xyz * length(MODEL_MATRIX[1].xyz); EMISSION = bake == 1 ? c : bake == 2 ? normalize(o) * .5 + .5 : bake == 3 ? vec3(ao) : bake == 4 ? op * .5 + .5 : vec3(v_open.w * .5 + .5); }
}
#include "leaf_light.gdshaderinc"
