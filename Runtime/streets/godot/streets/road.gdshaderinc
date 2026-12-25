// Road surface. Mesh channels (see API.md):
//   UV = (s along, x from the left border of the lane strip)  UV2 = (strip width, distance to kerb or road edge)
//   COLOR = (left line style / 255, right line style / 255, traffic use 0..1, surface code / 255)
#include "surface.gdshaderinc"
group_uniforms asphalt;
uniform int layer_a = 2;  uniform int layer_b = 4;  uniform int layer_old = 6;
uniform vec4 layer_size = vec4(4.0, 1.6, 2.4, 2.5);  // metres per tile of a, b, old, concrete
uniform vec3 albedo : source_color = vec3(0.52, 0.51, 0.48);
uniform float age : hint_range(0, 1) = 0.5;          // cracks, crazing, polish
uniform float oil_line : hint_range(0, 1) = 0.35;    // dark centre of each lane
uniform float polish : hint_range(-1, 1) = 0.25;     // wheel tracks: + paler and smoother, - darker
uniform float spots : hint_range(0, 1) = 0.5;
uniform float cracks : hint_range(0, 1) = 0.4;
uniform float tar : hint_range(0, 1) = 0.2;
uniform float stud_scars : hint_range(0, 1) = 0.0;   // black glue rounds beside lines (Florida)
uniform float relief = 1.0;                            // height of the stones
uniform float streaks : hint_range(0, 1) = 0.0;        // rubber and dust drawn out along the lane
uniform float grain = 1.0;                             // contrast of the stone grain
uniform float night_grain = 0.0;                       // under lamps: more contrast and relief of the stones, and night_tint on the colour; chosen beside night photographs
uniform vec3 night_tint = vec3(1.0);
uniform float mottle : hint_range(0, 1) = 0.35;         // large blotches from the 30 m aerial scan
uniform float seam : hint_range(0, 1) = 0.5;
uniform vec3 concrete : source_color = vec3(0.60, 0.58, 0.53);
uniform float slab = 0.0;                            // concrete carriageway: joint spacing in metres, 0 = asphalt
group_uniforms paint;
uniform vec3 paint_white : source_color = vec3(0.86, 0.86, 0.83);
uniform vec3 paint_yellow : source_color = vec3(0.86, 0.60, 0.10);
uniform vec3 paint_green : source_color = vec3(0.30, 0.66, 0.36);
uniform float paint_wear : hint_range(0, 1) = 0.35;
uniform vec4 dash_a = vec4(3.0, 12.2, 1.8, 3.6);     // lane dash on, period; short dash on, period
uniform float line_w = 0.15;
uniform float double_gap = 0.15;
group_uniforms;

varying vec3 wpos;
#ifdef WEAR_MAP
const vec4 code = vec4(0.);
#else
varying flat vec4 code;
#endif

float aabar(float d, float hw, float w) { return clamp((hw - d) / w + .5, 0., 1.) * min(1., 2. * hw / w); }
// Styles: 0 none, 1 solid, 2 lane dash, 3 short dash, 4 double solid (each side draws one), 5 solid wide, 6 dash + solid of the pair, 7 parking T
// + 16 yellow. The line sits on the border: each strip draws its own half, d = distance into the strip.
float line_mask(int st, float d, float s, float fw, float fs, float side) {
	st = st & 15; if (st == 0) return 0.;
	float hw = line_w * (st == 5 ? 1. : .5), m;
	if (st == 4 || st == 6) m = aabar(abs(d - double_gap * .5 - line_w * .5), line_w * .5, fw); else m = aabar(d, hw, fw);
	bool dash = st == 2 || st == 3 || (st == 6 && side > 0.);
	if (dash) { vec2 q = st == 3 ? dash_a.zw : dash_a.xy; float r = abs(mod(s, q.y) - q.x * .5); r = min(r, q.y - r);
		m *= mix(clamp((q.x * .5 - r) / fs + .5, 0., 1.), q.x / q.y, smoothstep(.35, 1., fs / q.y)); }
	if (st == 7) { float r = abs(mod(s, 6.7) - 3.35); m *= clamp((.3 - r) / fs + .5, 0., 1.); }
	return m;
}
#define ROAD_VERTEX wpos = WORLD_POS; code = floor(COLOR * 255. + .5);

struct Road { vec3 alb; float rough, spec, ao, h, low, porous, cleared; vec2 n; };
// Height the ray tests. Same blend as the colour scan, then the crack and joint grooves (heal fills the scan, so the cut lives in wear_tex).
float road_h(vec2 p, float s, float x, float w, float pick, float slow, float mid, int sc, float w2) {
	float h; bool conc = sc == 1 || sc == 3;
	if (conc) h = scan_h(road_ah, 7., (sc == 1 ? vec2(s, x) : p.yx) / layer_size.w, pick);
	else {
		h = scan_h(road_ah, float(layer_a), p / layer_size.x, pick);
		if (layer_b != layer_a) { float hb = scan_h(road_ah, float(layer_b), p / layer_size.y, 1. - pick), bt = .5 + (mid - .5) * mottle;
			bt = clamp((bt - .5) * 2.2 + .5 + (hb - h) * .8 * (1. - abs(2. * bt - 1.)), 0., 1.); h = mix(h, hb, bt); }
		if (age > .3 && layer_old != layer_a) { float ow = smoothstep(.55, .95, slow * .7 + age * .5) * .8;
			if (ow > .02) { float ho = scan_h(road_ah, float(layer_old), p / layer_size.z, pick); ow = clamp((ow - .5) * 2.2 + .5 + (ho - h) * .8 * (1. - abs(2. * ow - 1.)), 0., 1.); h = mix(h, ho, ow); } }
	}
	float wr = textureLod(wear_tex, vec2(s + h21(vec2(floor(w * 7.), 1.)) * 9., x + floor(code.x) * 3.1) / 16., 0.).r;
	h = min(h, mix(1., .12, max(wr, w2 * .8) * smoothstep(1. - cracks * 1.1, 1.05 - cracks * .7, mix(slow, mid, .4))));
	if (slab > 0. && sc == 3) { float js = abs(mod(s + slab * .5, slab) - slab * .5), ed = min(x, w - x), jj = max(1. - smoothstep(.005, .012, js), 1. - smoothstep(.005, .012, ed)); h = min(h, mix(1., .22, jj)); }
	if (sc == 1) { float js = abs(mod(s + 1.5, 3.05) - 1.525); h = min(h, mix(1., .25, 1. - smoothstep(.004, .01, js))); }
	return clamp(h, 0., 1.);
}
// pm: extra paint mask from an overlay, pc: its colour, bare: overlay suppresses the longitudinal lines
Road road_surface(vec2 uv, vec2 uv2, float use, float pm, vec3 pc, float bare, float viewd, vec4 wear_px, vec3 eye) {
	vec2 p0 = wpos.xz; float s0 = uv.x, x0 = uv.y, w = uv2.x, e = uv2.y; int sc = int(code.w);
	// Jacobian of the mesh, before the ray offset. fwidth of a shifted uv follows the stones and the paint edges swim.
	vec2 px = dFdx(p0), py = dFdy(p0), su = dFdx(vec2(s0, x0)), sv = dFdy(vec2(s0, x0)); float det = px.x * py.y - px.y * py.x;
	float fx = max(abs(su.y) + abs(sv.y), .002), fs = max(abs(su.x) + abs(sv.x), .002);
	float slow = vnoise(p0 * .11), mid = vnoise(p0 * .55 + 31.), pick = vnoise(p0 * .23 + 5.); // blend pick stays on the unshifted point
	float fade = depth_fade(viewd, p0); vec2 p = p0; float s = s0, x = x0, deep = 0.;
	if (fade > .03) { // four steps, stop at the hit. The count does not change with distance; amp carries the fade, so nothing pops.
		vec2 dir = depth_dir(eye); float amp = .008 * relief * fade; // eye is fragment-to-camera in world; INV_VIEW_MATRIX is not visible inside a function
		if (dot(dir, dir) > 1e-8) {
			float w2 = textureLod(wear_tex, p0.yx / 21.7 + .31, 0.).r, h0 = road_h(p0, s0, x0, w, pick, slow, mid, sc, w2), t = 0., pt = 0., ph = h0;
			if (h0 < .985) {
				for (int i = 1; i <= 4; i++) {
					float ti = float(i) * .25; vec2 dp = dir * (amp * ti), u = depth_uv(dp, px, py, su, sv, det, vec2(s0, x0)); float hs = road_h(p0 + dp, u.x, u.y, w, pick, slow, mid, sc, w2);
					if (ti >= 1. - hs) { t = depth_sec(pt, ph, ti, hs); break; }
					pt = ti; ph = hs; t = ti;
				}
				deep = max(0., t - (1. - h0)); // how much further than a flat patch: contact dark, not a tint of the whole road
			}
			vec2 dp = dir * (amp * t), u = depth_uv(dp, px, py, su, sv, det, vec2(s0, x0)); p = p0 + dp; s = u.x; x = u.y;
		}
	}
	float far = smoothstep(25., 90., viewd);
	Scan S; Road R; R.porous = 1.; R.spec = .5; R.cleared = 0.;
	if (viewd > 80.) { S = Scan(vec3(1.), .5, vec2(0.), .85, 1.); } else {
	Scan A = scan(road_ah, road_nra, float(layer_a), p / layer_size.x, pick);
	S = A; if (layer_b != layer_a) {
	Scan B = scan(road_ah, road_nra, float(layer_b), p / layer_size.y, 1. - pick);
	S = blend(A, B, .5 + (mid - .5) * mottle); } }
	bool conc = sc == 1 || sc == 3;
	vec3 base = albedo;
	if (conc) { S = scan(road_ah, road_nra, 7., (sc == 1 ? vec2(s, x) : p.yx) / layer_size.w, pick); base = concrete; R.porous = .7; }
	else if (age > .3 && viewd < 80. && layer_old != layer_a) { float ow = smoothstep(.55, .95, slow * .7 + age * .5) * .8; if (ow > .02) { Scan O = scan(road_ah, road_nra, float(layer_old), p / layer_size.z, pick); S = blend(S, O, ow); } }
	vec3 mac = texture(macro_ah, vec3(p / 30., 0.)).rgb / .18, mac2 = texture(macro_ah, vec3(p.yx / 83. + .37, 0.)).rgb / .18;
	float M = dot(mac * mac2, vec3(.333));
	S.c = pow(max(S.c, vec3(.01)), vec3(grain * (1. + night_grain * p992_night)));
	vec3 c = base * mix(vec3(1.), S.c, .85) * mix(1., M, .6 * mottle) * (1. - .22 * mottle + .44 * mottle * slow);
	vec4 W = texture(wear_tex, vec2(s + h21(vec2(floor(w * 7.), 1.)) * 9., x + floor(code.x) * 3.1) / 16.);
	vec4 W2 = texture(wear_tex, p.yx / 21.7 + .31);
	R.rough = mix(.80, S.r, .6); R.n = S.n * mix(1., .35, far); R.ao = mix(1., S.ao, .6); R.h = S.h;
	bool drive = sc == 0 || sc == 2 || sc == 3;
	float tr = 0., xc = x - w * .5 + (vnoise(vec2(s * .02, w)) - .5) * .35;
	float oil = 0.;
#ifdef WEAR_MAP
	tr = smoothstep(.03, .40, wear_px.r) * use; oil = smoothstep(.02, .20, wear_px.g) * use * 1.15 * (.35 + .75 * vnoise(p * .09) + .35 * (vnoise(p * vec2(9., 11.)) - .5));
#else
	if (drive && w > 2.2) { tr = exp(-pow((abs(xc) - .82) / .30, 2.)) * use; oil = exp(-pow(xc / .42, 2.)) * use * (.35 + .75 * vnoise(vec2(s * .09, 3. + w * 9.)) + .35 * (vnoise(vec2(s * .9, x * 14.)) - .5)); }
#endif
#ifdef WEAR_MAP
	if (streaks > 0. && tr + oil > 0.) {   // lines of equal wear run along the lane, so noise over the wear value gives streaks along it, whatever way the street turns
		float q = wear_px.r * 34. + wear_px.g * 23., z = vnoise(vec2(q, slow * 9.)) * .6 + vnoise(vec2(q * 2.7 + 7., slow * 17.)) * .4;
		tr = clamp(tr * (1. + streaks * (z - .5) * 2.6), 0., 1.6); oil *= 1. + streaks * (z - .5) * 1.2; }
#endif
	c *= 1. + tr * polish * (polish > 0. ? .28 : .36); R.rough -= tr * abs(polish) * .13; R.n *= 1. - .35 * tr;
	c *= max(.35, 1. - oil * oil_line * .55); R.rough -= oil * oil_line * .12;
#ifdef WEAR_MAP
	if (wear_px.a > .05) {   // repairs: fresh ones are dark and close-grained, old ones have bleached; a thin tar seal along the cut
		vec2 ga = depth_grad(vec2(dFdx(wear_px.a), dFdy(wear_px.a)), px, py, det); // mesh jacobian, not the ray-shifted p
		float d = (wear_px.a - .12) / max(length(ga), .06) + (vnoise(p * 14.) - .5) * .02, fd = max(length(px), length(py)) * .5 + .004, k = smoothstep(-fd, fd, d), rim = (1. - smoothstep(.022, .022 + fd * 1.5, abs(d))) * min(1., .03 / fd) * smoothstep(.2, .45, vnoise(p * .7 + 60.));
		c = mix(c, albedo * mix(.42, .80, wear_px.a) * mix(vec3(1.), S.c, .85) * (.9 + .2 * mid), k * .92); R.rough = mix(R.rough, .8, k); c = mix(c, vec3(.03), .8 * rim); R.rough = mix(R.rough, .55, rim); }
#endif
	// joints of the paver and settled gutter dirt
	float ed = min(x, w - x);
#ifndef WEAR_MAP
	if (drive && !conc) { float wob = (vnoise(vec2(s * .7, w)) - .5) * .05; float j = 1. - smoothstep(.006, .02 + fx, abs(x - .02 + wob)); c *= 1. - .5 * j * seam * smoothstep(.35, .65, vnoise(vec2(s * .13, 8.))); }
#endif
	if (slab > 0. && sc == 3) { float js = abs(mod(s + slab * .5, slab) - slab * .5), jj = max(1. - smoothstep(.005, .012 + fs, js), 1. - smoothstep(.005, .012 + fx, ed)); c *= 1. - .6 * jj * min(1., .02 / fs + .3); R.n *= 1. - jj; }
	if (sc == 1) { float js = abs(mod(s + 1.5, 3.05) - 1.525); c *= 1. - .55 * (1. - smoothstep(.004, .01 + fs, js)) * min(1., .03 / fs); }
	float grit = smoothstep(.55, .0, e) * (.45 + .55 * mid) * step(0., e);
	c = mix(c, c * vec3(.58, .54, .48), grit * .75); R.rough = mix(R.rough, .95, grit * .6);
	// cracks, sealed cracks, stains, spots
	float cr = max(W.r, W2.r * .8) * smoothstep(1. - cracks * 1.1, 1.05 - cracks * .7, mix(slow, mid, .4)) * (1. - far * .6);
	c *= 1. - .60 * cr * min(1., .5 + .012 / fx); R.ao *= 1. - .6 * cr;
	vec2 gw = depth_grad(vec2(dFdx(cr), dFdy(cr)), px, py, det); // outside the fade test: derivatives in a per-pixel branch are junk
	if (fade > .03) { R.n += vec2(gw.x, -gw.y) * .018 * fade; R.ao *= mix(1., .78, clamp(deep, 0., 1.)); } // lip faces the sun and the lamps through the existing BRDF
	R.h = min(R.h, mix(1., .12, cr)); // the cut is the low part, so the film and the puddles reach it first. Dry albedo does not read h.
	float ts = W.g * smoothstep(1. - tar, 1.15 - tar, slow + .12) * (conc ? 0. : 1.);
	c = mix(c, vec3(.028) + .02 * S.c * .18, ts * .93); R.rough = mix(R.rough, .5, ts); R.n *= 1. - .75 * ts;
	c *= 1. - smoothstep(.55, .95, W2.b) * .15 * spots;
	float sp = max(W.a, W2.a * .8) * spots; c *= 1. - sp * .62; R.rough -= sp * .1;
	for (int k = 0; k < 2; k++) { float cs = k == 0 ? .31 : .83; vec2 g = p / cs + float(k) * 13.7, i = floor(g), o = h22(i); // tar specks, gum, filled cores
		if (o.x < spots * (k == 0 ? .60 : .45) * smoothstep(.38, .85, vnoise(p * .45 + 3.) * .6 + .25 * vnoise(p * 1.9 + 8.) + .25 * slow) && viewd < 60.) { float rr = (k == 0 ? .008 + .026 * o.y * o.y * o.y : .016 + .060 * o.y * o.y * o.y * o.y), d = length((fract(g) - .2 - .6 * h22(i + 5.)) * cs * vec2(1., .8 + .4 * o.y)) + (vnoise(p * 60.) - .5) * .012;
			c = mix(c, c * .22, (1. - smoothstep(rr - .006 - fx, rr + .004 + fx, d)) * min(1., rr * 1.5 / fx) * (.45 + .5 * h21(i + 9.))); } }
	if (stud_scars > 0. && drive) for (int k = 0; k < 2; k++) {
		int st = int(k == 0 ? code.x : code.y) & 15; if (st == 0) continue; float dx = k == 0 ? x : w - x, per = dash_a.y;
		float cell = floor(s / per + .5), sl = s - cell * per; 
		for (int q = 0; q < 3; q++) { vec2 o = h22(vec2(cell, float(q) + code.x * 3. + float(k) * 0.)); if (o.x > .35 + .65 * stud_scars) continue;
			float r = .055 + .035 * o.y, d = length(vec2(sl + (o.x - .4) * 1.1, dx * (k == 0 ? 1. : -1.) + (o.y - .5) * .34)) + (vnoise(vec2(s, x) * 45.) - .5) * .03;
			c = mix(c, vec3(.03), (1. - smoothstep(r, r + .012 + fx, d)) * .86); } }
	// paint
	vec3 lc = paint_white; float lm = 0.;
	if (bare < .5) {
		float a = line_mask(int(code.x), x, s, fx, fs, 1.), b = line_mask(int(code.y), w - x, s, fx, fs, -1.); lm = max(a, b);
		if ((int(a > b ? code.x : code.y) & 16) != 0) lc = paint_yellow;
		if (sc == 2) { float g = smoothstep(line_w * .5, line_w * .5 + fx, ed) * (1. - lm); lc = mix(lc, paint_green, g); lm = max(lm, g * .93); }
	}
	lc = mix(lc, pc, step(lm, pm)); lm = max(lm, pm);
	if (lm > 0.) {
		float wr = paint_wear * (.6 + .7 * slow + .5 * tr), keep = smoothstep(wr * 1.15 - .22, wr * 1.15 + .12, .35 * (1. - S.h) + .5 * vnoise(p * 7.) + .4 * vnoise(p * 31.) + .2);
		keep = mix(keep, 1. - wr * .45, smoothstep(12., 45., viewd)) * (1. - .8 * cr) * (1. - .75 * ts);
		vec3 dirt = mix(vec3(1.), mix(vec3(1.), S.c, .35) * mix(1., M, .3), .9) * (1. - .28 * tr - .25 * grit - .4 * sp) * (.86 + .14 * mid);
		float k = lm * keep; c = mix(c, lc * dirt, k); R.rough = mix(R.rough, .62, k); R.n *= 1. - .55 * k; R.porous *= 1. - .8 * k;
	}
	R.low = clamp(.50 * vnoise(p * .28 + 77.) + .25 * mid + tr * .22 + smoothstep(1.4, .1, e) * .42 * step(0., e), 0., 1.);
	R.n *= relief * (1. + night_grain * p992_night); c *= mix(vec3(1.), night_tint, p992_night);
	R.cleared = clamp(tr * 1.1 + .35 * use, 0., 1.); R.alb = c; return R;
}
