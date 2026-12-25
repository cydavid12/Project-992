shader_type spatial;
render_mode diffuse_burley;
// GENERATED from pave.gdshader for rt/worldgen meshes (surface = uniform). Kerbs, pavements, medians, walls of cast concrete. UV = (s, across from the kerb), UV2 = (distance to kerb, seed), COLOR = (surface/255, tint 0..1, paint/255, 0)
// surfaces: 0 kerb, 1 main paving, 2 band beside the kerb, 3 tactile ramp plate, 4 plain concrete, 5 soil or grass bed
#include "surface.gdshaderinc"
uniform sampler2DArray pave_ah : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray pave_nra : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform ivec3 layer = ivec3(0, 0, 0);            // kerb, main, band
uniform vec3 tile = vec3(1.6, 1.6, 1.6);
uniform vec3 kerb_albedo : source_color = vec3(0.66, 0.63, 0.57);
uniform vec3 main_a : source_color = vec3(0.70, 0.36, 0.30);
uniform vec3 main_b : source_color = vec3(0.80, 0.56, 0.48);
uniform vec3 band_a : source_color = vec3(0.82, 0.62, 0.54);
uniform vec3 tactile_albedo : source_color = vec3(0.84, 0.62, 0.12);
uniform vec3 bed_albedo : source_color = vec3(0.24, 0.20, 0.13);
uniform vec2 panel = vec2(1.5, 1.5);             // cast joints along and across, 0 = the scan has its own
uniform float panel_every = 4.0;                 // panels of one tint before it changes
uniform float dirt : hint_range(0, 1) = 0.5;
varying vec3 wpos; varying vec3 wn0; uniform int surface = 1;
void vertex() { wpos = WORLD_POS; wn0 = normalize((MODEL_MATRIX * vec4(NORMAL, 0.)).xyz); }
void fragment() {
	int sf = surface; float s = UV.x, x = UV.y, e = 9.; vec2 p = wpos.xz; float up = wn0.y;
	vec2 q = up > .6 ? p : vec2(s, wpos.y); float slow = vnoise(p * .3), mid = vnoise(p * 1.3 + 9.), pick = vnoise(p * .21);
	int L = sf == 2 ? layer.z : sf == 1 ? layer.y : layer.x; float T = sf == 2 ? tile.z : sf == 1 ? tile.y : tile.x;
	if (sf == 3) { L = 8; T = .6; q = vec2(s, x); } if (sf == 5) { L = 9; T = 1.4; }
	vec2 sx = panel.x > 0. && sf < 3 && sf > 0 ? q : (sf == 1 || sf == 2 ? vec2(s, x) : q);
	Scan S = scan(pave_ah, pave_nra, float(L), sx / T, sf == 3 || (panel.x <= 0. && sf > 0) ? 0. : pick);
	vec3 base = kerb_albedo; vec2 fw = max(fwidth(vec2(s, x)), vec2(.0015)); float joint = 0., id = 0.;
	if (sf == 1 || sf == 2) {
		if (panel.x > 0.) { vec2 pn = sf == 2 ? vec2(panel.x, 50.) : panel; vec2 c = floor(vec2(s, x) / pn), l = abs(fract(vec2(s, x) / pn + .5) - .5) * pn; id = h21(c + float(surface) * 7.);
			vec2 j = (1. - smoothstep(vec2(.004), vec2(.009) + fw, l)) * min(vec2(1.), .02 / fw + .1); joint = max(j.x, j.y);
			base = mix(mix(main_a, main_b, step(.62, h11(floor(c.x / panel_every)))), band_a, step(.72, h11(floor(c.y / 2.) + floor(c.x / 40.) * 3.1))); base *= .84 + .28 * id; }
		else base = sf == 2 ? band_a : main_a;
	} else if (sf == 0) { float l = abs(mod(s + 1.5, 3.05) - 1.525); joint = (1. - smoothstep(.004, .010 + fw.x, l)) * min(1., .02 / fw.x + .1); base *= .92 + .16 * h11(floor((s + 1.5) / 3.05)); }
	else if (sf == 3) base = tactile_albedo; else if (sf == 5) base = bed_albedo;
	vec3 mac = texture(macro_ah, vec3(p / 23., 0.)).rgb / .18; vec4 W = texture(wear_tex, p / 13.);
	vec3 c = base * mix(vec3(1.), S.c, .8) * mix(vec3(1.), mac, .4 + .35 * dirt) * (.88 + .24 * slow);
	c *= 1. - .6 * joint; c *= 1. - W.a * .55 * dirt; c *= 1. - texture(wear_tex, p.yx / 5.3 + .4).a * .45 * dirt;   // gum and drips
 c *= 1. - .55 * W.r * dirt * step(.45, slow); c = mix(c, c * vec3(.66, .62, .55), smoothstep(.5, .85, W.b) * dirt * .55);
	float rough = mix(.82, S.r, .5), ao = mix(1., S.ao, .6) * (1. - .5 * joint); vec2 n = S.n * (sf == 3 ? 1.3 : .8) * (1. - joint); float porous = .85;
	if (sf == 0) { // tyre scuffs on the face, black line at the foot, painted zones
		float hgt = clamp(1. - x / .15, 0., 1.); int pt = COLOR.b < .5 ? 1 : 0;
		if (pt > 0) { vec3 pcx = pt == 1 ? vec3(.80, .52, .06) : pt == 2 ? vec3(.55, .07, .05) : pt == 3 ? vec3(.8) : pt == 5 ? vec3(.022) : vec3(.06, .16, .42); float k = smoothstep(.22, .45, .5 * vnoise(vec2(s, x) * 14.) + .5 * S.h + .12); c = mix(c, pcx * (.8 + .2 * S.c), k * .9); porous = .3; }
		if (up < .8) c *= mix(1., .50 + .3 * vnoise(vec2(s * 1.7, x * 9.)), .8 * dirt) * (.75 + .25 * smoothstep(.0, .05, x)); c *= 1. - .25 * dirt * smoothstep(.55, .8, vnoise(vec2(s * .9, 4.))); }
	if (sf == 1 || sf == 2) c = mix(c, c * .72, smoothstep(.25, 0., e) * dirt);
	float spec = .45, low = clamp(vnoise(p * .5 + 3.) * .7 + .15 * mid, 0., 1.) * step(.9, up);
	weather(c, rough, spec, n, ao, S.h, low, porous, p, p992_time, 0.);
	ALBEDO = c; ROUGHNESS = rough; SPECULAR = spec; AO = ao; AO_LIGHT_AFFECT = .3;
	vec3 t1 = up > .6 ? vec3(1., 0., 0.) : normalize(cross(vec3(0., 1., 0.), wn0)), t2 = up > .6 ? vec3(0., 0., -1.) : vec3(0., -1., 0.);      // on upright faces v grows upwards, and green counts against v
	float along = dot(dFdx(wpos), t1) * dFdx(s) + dot(dFdy(wpos), t1) * dFdy(s); if (up <= .6 && along < 0.) t1 = -t1;      // s runs either way along a wall
	vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz); NORMAL = normalize((VIEW_MATRIX * vec4(normalize(gn * 1.6 + t1 * n.x + t2 * n.y), 0.)).xyz);
}
