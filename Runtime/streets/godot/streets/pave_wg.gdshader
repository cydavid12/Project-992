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
// Slab grain from the scan; the joint and the kerb groove are cut in, about 6 mm, so the ray and the dark line agree.
float pave_h(vec2 p, float s, float x, int sf, float pick, int L, float T) {
	vec2 q = p; if (sf == 3) q = vec2(s, x);
	vec2 sx = panel.x > 0. && sf < 3 && sf > 0 ? q : (sf == 1 || sf == 2 ? vec2(s, x) : q);
	float h = scan_h(pave_ah, float(L), sx / T, sf == 3 || (panel.x <= 0. && sf > 0) ? 0. : pick);
	if ((sf == 1 || sf == 2) && panel.x > 0.) { vec2 pn = sf == 2 ? vec2(panel.x, 50.) : panel, l = abs(fract(vec2(s, x) / pn + .5) - .5) * pn;
		h = min(h, mix(1., .18, max(1. - smoothstep(.002, .016, l.x), 1. - smoothstep(.002, .016, l.y)))); // a wider lip, so the cut does not stair along the joint
		h = min(h, mix(1., .32, 1. - smoothstep(.004, .018, x))); } // the groove where the slab meets the kerb
	else if (sf == 0) { float l = abs(mod(s + 1.5, 3.05) - 1.525); h = min(h, mix(1., .22, 1. - smoothstep(.003, .011, l))); }
	return clamp(h, 0., 1.);
}
void vertex() { wpos = WORLD_POS; wn0 = normalize((MODEL_MATRIX * vec4(NORMAL, 0.)).xyz); }
void fragment() {
	int sf = surface; float s0 = UV.x, x0 = UV.y, e = 9.; vec2 p0 = wpos.xz; float up = wn0.y;
	float slow = vnoise(p0 * .3), mid = vnoise(p0 * 1.3 + 9.), pick = vnoise(p0 * .21);
	int L = sf == 2 ? layer.z : sf == 1 ? layer.y : layer.x; float T = sf == 2 ? tile.z : sf == 1 ? tile.y : tile.x;
	if (sf == 3) { L = 8; T = .6; } if (sf == 5) { L = 9; T = 1.4; }
	vec2 px = dFdx(p0), py = dFdy(p0), su = dFdx(vec2(s0, x0)), sv = dFdy(vec2(s0, x0)); float det = px.x * py.y - px.y * py.x;
	float df = depth_fade(length(VERTEX), p0), fade = up > .6 ? df : 0.; // the kerb face is real geometry; the march is the slab top and the kerb crown
	vec2 p = p0; float s = s0, x = x0, deep = 0.;
	if (fade > .03) {
		vec2 dir = depth_dir(normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.)).xyz)); float amp = .0075 * fade;
		if (dot(dir, dir) > 1e-8) {
			float h0 = pave_h(p0, s0, x0, sf, pick, L, T), t = 0., pt = 0., ph = h0;
			if (h0 < .985) {
				for (int i = 1; i <= 4; i++) {
					float ti = float(i) * .25; vec2 dp = dir * (amp * ti), u = depth_uv(dp, px, py, su, sv, det, vec2(s0, x0)); float hs = pave_h(p0 + dp, u.x, u.y, sf, pick, L, T);
					if (ti >= 1. - hs) { t = depth_sec(pt, ph, ti, hs); break; }
					pt = ti; ph = hs; t = ti;
				}
				deep = max(0., t - (1. - h0));
			}
			vec2 dp = dir * (amp * t), u = depth_uv(dp, px, py, su, sv, det, vec2(s0, x0)); p = p0 + dp; s = u.x; x = u.y;
		}
	}
	vec2 q = up > .6 ? p : vec2(s, wpos.y); if (sf == 3) q = vec2(s, x);
	vec2 sx = panel.x > 0. && sf < 3 && sf > 0 ? q : (sf == 1 || sf == 2 ? vec2(s, x) : q);
	Scan S = scan(pave_ah, pave_nra, float(L), sx / T, sf == 3 || (panel.x <= 0. && sf > 0) ? 0. : pick);
	vec3 base = kerb_albedo; vec2 fw = max(vec2(abs(su.x) + abs(sv.x), abs(su.y) + abs(sv.y)), vec2(.0015)); float joint = 0., id = 0., edge = 0.;
	if (sf == 1 || sf == 2) {
		if (panel.x > 0.) { vec2 pn = sf == 2 ? vec2(panel.x, 50.) : panel; vec2 c = floor(vec2(s, x) / pn), l = abs(fract(vec2(s, x) / pn + .5) - .5) * pn; id = h21(c + float(surface) * 7.);
			vec2 j = (1. - smoothstep(vec2(.004), vec2(.009) + fw, l)) * min(vec2(1.), .02 / fw + .1); joint = max(j.x, j.y); float ln = min(l.x, l.y);
			edge = smoothstep(.004, .014, ln) * (1. - smoothstep(.014, .035, ln)); // worn arris, just off the cut
			base = mix(mix(main_a, main_b, step(.62, h11(floor(c.x / panel_every)))), band_a, step(.72, h11(floor(c.y / 2.) + floor(c.x / 40.) * 3.1))); base *= .84 + .28 * id; }
		else base = sf == 2 ? band_a : main_a;
	} else if (sf == 0) { float l = abs(mod(s + 1.5, 3.05) - 1.525); joint = (1. - smoothstep(.004, .010 + fw.x, l)) * min(1., .02 / fw.x + .1); base *= .92 + .16 * h11(floor((s + 1.5) / 3.05)); }
	else if (sf == 3) base = tactile_albedo; else if (sf == 5) base = bed_albedo;
	vec3 mac = texture(macro_ah, vec3(p / 23., 0.)).rgb / .18; vec4 W = texture(wear_tex, p / 13.);
	vec3 c = base * mix(vec3(1.), S.c, .8) * mix(vec3(1.), mac, .4 + .35 * dirt) * (.88 + .24 * slow);
	c *= 1. - .6 * joint; c = mix(c, c * vec3(.48, .44, .38), smoothstep(.45, 1., joint) * dirt * .75); c *= 1. + .07 * edge; // fines and damp in the cut; the arris is pale
	c *= 1. - W.a * .55 * dirt; c *= 1. - texture(wear_tex, p.yx / 5.3 + .4).a * .45 * dirt;   // gum and drips
	c *= 1. - .55 * W.r * dirt * step(.45, slow); c = mix(c, c * vec3(.66, .62, .55), smoothstep(.5, .85, W.b) * dirt * .55);
	float rough = mix(.82, S.r, .5), ao = mix(1., S.ao, .6) * (1. - .5 * joint); vec2 n = S.n * (sf == 3 ? 1.3 : .8) * (1. - joint); float porous = .85;
	vec2 gw = depth_grad(vec2(dFdx(joint), dFdy(joint)), px, py, det); n += vec2(gw.x, -gw.y) * .006 * df; ao *= mix(1., .74, clamp(deep, 0., 1.));
	if (sf == 0) { // tyre scuffs on the face, black line at the foot, painted zones
		float hgt = clamp(1. - x / .15, 0., 1.); int pt = COLOR.b < .5 ? 1 : 0;
		if (pt > 0) { vec3 pcx = pt == 1 ? vec3(.80, .52, .06) : pt == 2 ? vec3(.55, .07, .05) : pt == 3 ? vec3(.8) : pt == 5 ? vec3(.022) : vec3(.06, .16, .42); float k = smoothstep(.22, .45, .5 * vnoise(vec2(s, x) * 14.) + .5 * S.h + .12); c = mix(c, pcx * (.8 + .2 * S.c), k * .9); porous = .3; }
		if (up < .8) c *= mix(1., .50 + .3 * vnoise(vec2(s * 1.7, x * 9.)), .8 * dirt) * (.75 + .25 * smoothstep(.0, .05, x)); c *= 1. - .25 * dirt * smoothstep(.55, .8, vnoise(vec2(s * .9, 4.))); }
	if (sf == 1 || sf == 2) c = mix(c, c * .72, smoothstep(.25, 0., e) * dirt);
	float spec = .45, low = clamp(vnoise(p * .5 + 3.) * .7 + .15 * mid, 0., 1.) * step(.9, up);
	weather(c, rough, spec, n, ao, min(S.h, mix(1., .22, joint)), low, porous, p, p992_time, 0.); // the joint holds water before the slab
	ALBEDO = c; ROUGHNESS = rough; SPECULAR = spec; AO = ao; AO_LIGHT_AFFECT = .3;
	vec3 t1 = up > .6 ? vec3(1., 0., 0.) : normalize(cross(vec3(0., 1., 0.), wn0)), t2 = up > .6 ? vec3(0., 0., -1.) : vec3(0., 1., 0.);
	vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz); NORMAL = normalize((VIEW_MATRIX * vec4(normalize(gn * 1.6 + t1 * n.x + t2 * n.y), 0.)).xyz);
}
