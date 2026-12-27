// The road of the city tiles: asphalt and causeway concrete that traffic has worn. Seen from 2 m up what counts is colour and wear between 0.2 and 5 m, so everything that hangs on a lane is drawn
// from road coordinates (Runtime/streets/lane_uv.py) by arithmetic, without a texture: paving strips and their seams, slabs and joints, repairs, sealed cracks, tyre paths, oil, skid marks.
//   UV = (metres along, metres across; lane borders at multiples of LANE)   UV2 = lane direction, length 1 + trust (0 at junctions, driveways and in tiles built before lane_uv.py: only the wear map counts)
// Reads per pixel: wear map 1, scan 2 to 4 (none beyond 80 m), aerial blotches 1, crack mask 1.
#include "surface.gdshaderinc"
#define LANE 3.6
#define SLAB 5.0
global uniform float p992_plain;      // metres beyond which the road does without specks
group_uniforms asphalt;
uniform int layer_a = 8; uniform vec4 layer_size = vec4(3.0, 1.6, 2.4, 2.5);   // scan and metres per tile (x)
uniform vec3 albedo : source_color = vec3(0.48, 0.48, 0.47);
uniform float age : hint_range(0, 1) = 0.5;            // crazing in the tyre paths
uniform float oil_line : hint_range(0, 1.5) = 0.35;    // dark centre of each lane
uniform float polish : hint_range(-1, 1) = 0.25;       // tyre paths: + paler and smoother, - darker and smoother
uniform float streaks : hint_range(0, 1) = 0.0;        // rubber and dust drawn out along the lane
uniform float spots : hint_range(0, 1) = 0.5;
uniform float cracks : hint_range(0, 1) = 0.4;
uniform float tar : hint_range(0, 1) = 0.2;            // share of the cracks that were sealed
uniform float seam : hint_range(0, 1) = 0.5;           // seams between paving strips
uniform float strips : hint_range(0, 1) = 0.5;         // how much the strips and slabs differ in colour
uniform float repairs : hint_range(0, 1) = 0.25;       // share of 16 m of lane with a patch
uniform float skids : hint_range(0, 1) = 0.10;         // share of 55 m of lane with tyre marks
uniform float relief = 1.0;                            // height of the stones
uniform float grain = 1.0;                             // contrast of the stones
uniform float mottle : hint_range(0, 1) = 0.35;        // blotches of the aerial scan
uniform float slab : hint_range(0, 1) = 0.0;           // 1 = concrete in slabs with joints
uniform float deck : hint_range(0, 1) = 0.0;           // 1 = bridge deck: joints every 30 m only
uniform float lane_tone : hint_range(0, 1) = 0.0;      // the whole driven width darker than the parking and the shoulders
uniform float traffic : hint_range(0, 1) = 0.9;
uniform float night_grain = 0.0;                       // under lamps: more contrast and relief of the stones, and night_tint on the colour; chosen beside night photographs
uniform vec3 night_tint = vec3(1.0);
group_uniforms;

float bar(float d, float hw, float w) { return clamp((hw - d) / w + .5, 0., 1.) * min(1., 2. * hw / w); }    // a line 2 hw wide, covering its true share of a wider pixel
struct Road { vec3 alb; float rough, spec, ao, h, low, dry; vec2 n; };
Road driven(vec2 uv, vec2 uv2, vec4 m, vec2 p, float viewd) {
	Road R; R.spec = .5; float k = clamp(length(uv2) - 1., 0., 1.), s = uv.x, u = uv.y, e = m.b > .98 ? 2. : m.b * 1.6;
	bool conc = slab > .5, plate = conc && deck < .5;
	float fu = max(fwidth(u), .002), fs = max(fwidth(s), .002), i = floor(u / LANE), b = floor(u / LANE + .5), xb = u - b * LANE, xl = u - (i + .5) * LANE;
	float slow = vnoise(p * .11), mid = vnoise(p * .55 + 31.), pick = vnoise(p * .23 + 5.);
	// tyre paths and oil: exact lines where the lane is known, the half-metre wear map in junctions; its presence says where cars drive at all
	float on = smoothstep(.04, .16, m.r + m.g), wait = smoothstep(.45, .80, m.g), xw = xl + (vnoise(vec2(s * .025, i * 5.)) - .5) * .40;
	float tr = mix(smoothstep(.03, .40, m.r), exp(-(abs(xw) - .82) * (abs(xw) - .82) / .0961) * on, k) * traffic * (.72 + .4 * slow), oil = mix(smoothstep(.02, .20, m.g), exp(-xw * xw / .2116) * on, k) * traffic;
	float drag = vnoise(vec2(u * 11., s * .16)) * .6 + vnoise(vec2(u * 29. + 7., s * .5)) * .4 - .5; drag = mix(0., drag, k);
	tr = clamp(tr * (1. + streaks * drag * 1.8), 0., 1.3);
	oil *= (.45 + .75 * vnoise(vec2(s * .10, i * 3. + 2.)) + .6 * wait) * (1. + streaks * drag * 1.6) * (.75 + .6 * vnoise(vec2(s * 1.9, u * 5.)));

	Scan S = Scan(vec3(1.), .5, vec2(0.), .85, 1.);
	if (viewd < 80.) S = scan(road_ah, road_nra, float(layer_a), p / layer_size.x, pick);
	S.c = pow(max(S.c, vec3(.01)), vec3(grain * (1. + night_grain * p992_night)));
	float M = dot(texture(macro_ah, vec3(p / 47., 0.)).rgb, vec3(1.85)); vec4 W = texture(wear_tex, uv / 9.);      // 9 m a repeat: at 16 its cracks and spots were as broad as a hand
	R.rough = clamp(mix(.80, S.r, .85) + .22 * (.5 - S.h), .3, 1.); R.n = S.n * mix(1., .35, smoothstep(25., 90., viewd)) * (1. - .35 * min(tr, 1.)); R.ao = mix(1., S.ao, .85); R.h = S.h;
	vec3 stone = mix(vec3(1.), S.c, .85), c = albedo * mix(1., M, mottle) * (1. - .30 * mottle + .60 * mottle * slow) * (.97 + .06 * mid);
	float seal = 0., gap = 0., rise = 0.;     // tar on the surface, open joint or crack, freshness of a repair

	if (conc) {
		// each slab was poured by itself; a few were broken out later and are paler, one in eighty was filled with asphalt
		vec2 id = vec2(i, floor(s / (plate ? SLAB : 30.))) + 17.; float a = h21(id), js = s / (plate ? SLAB : 30.), ds = abs(js - floor(js + .5)) * (plate ? SLAB : 30.);
		c *= mix(1., (1. + (a - .5) * .34) * (a > .955 && plate ? 1.16 : 1.), strips * k); c *= mix(vec3(1.), vec3(1.03, 1., .95), (h21(id + 5.) - .5) * strips * k);
		if (plate && a < .012 * k) { c = mix(vec3(.10), stone * .10, .5); rise = .6; }
		float js_w = plate ? .009 : .034, far_s = min(1., .05 / fs), stain = mix(.35, 1., vnoise(vec2(s * .4, u * 1.3)));
		gap = max(bar(ds, js_w, fs), bar(abs(xb), .006, fu) * (plate ? 1. : .5)) * k * seam;
		c *= 1. - (exp(-ds * ds / (plate ? .035 : .25)) * .22 * mix(.5, 1., far_s) + exp(-xb * xb / .012) * .13) * stain * k * seam;      // dirt and water beside the joints
		oil *= 1. + .5 * exp(-fract(js) * (plate ? 5. : 16.)) * k;                                                                          // a car nods at the joint and drops its oil behind it
		// grooves sawn along the lane, 19 mm apart, against sliding: a texture near the car, gone where a pixel is broader; tyres have worn them shallow
		float cutv = abs(fract(u / .019) - .5) * 2., gr = smoothstep(.55, .95, cutv) * clamp(1.5 - fu / .008, 0., 1.) * k; c *= 1. - .20 * gr * (1. - .45 * tr); R.n.x += .10 * (fract(u / .019) - .5) * clamp(1.5 - fu / .008, 0., 1.) * k;
		R.n.y += (plate ? .16 : .3) * gap;
	} else {
		// strips as wide as the paver, laid in different years; seams beside the lines, open here and sealed there
		vec2 id = vec2(i, floor(s / 96. + h11(i + 40.) * 7.)); float a = h21(id + 3.), sj = abs(fract(s / 96. + h11(i + 40.) * 7.) - .5); sj = (.5 - sj) * 96.;
		c *= mix(1., (1. + (a - .5) * .42) * (a > .88 ? .72 : 1.), strips * k); c *= mix(vec3(1.), vec3(1.05, 1., .93), (h21(id + 9.) - .5) * strips * k); rise = a > .88 ? .5 * strips * k : 0.;
		float w1 = (vnoise(vec2(s * .55, b * 7.)) - .5) * .12 + (vnoise(vec2(s * 3.1, b * 3.)) - .5) * .035, d = abs(xb - .19 + w1), shut = smoothstep(.62 - .5 * tar, .70 - .5 * tar, vnoise(vec2(s * .05, b * 5. + 9.)));
		seal = bar(d, .018 + .022 * vnoise(vec2(s * 2.3, b)), fu) * shut * seam; gap = max(bar(d, .006, fu) * (1. - shut), bar(sj, .006, fs)) * seam;
		c *= 1. - .16 * seam * exp(-d * d / .02) * (.4 + .9 * mid) * k;
		// cracks across, straight up from the old joints below; every lane takes its own part
		float j = floor(s / 7.), q = h21(vec2(j, 71.));
		if (q < cracks * .75 && h21(vec2(i, j) + 21.) > .28) { float w2 = (vnoise(vec2(u * .5, j)) - .5) * 1.1 + (vnoise(vec2(u * 2.7, j + .3)) - .5) * .26; d = abs(s - (j + .3 + .4 * h11(j + 2.)) * 7. + w2);
			if (h21(vec2(j, i * 0. + 5.)) < tar + .15) seal = max(seal, bar(d, .014 + .020 * vnoise(vec2(u * 2.1, j)), fs)); else gap = max(gap, bar(d, .005, fs)); }
		// cut and refilled: a rectangle in one lane, or a trench across the road
		j = floor(s / 16.); vec2 o = h22(vec2(i, j) + 5.), z = h22(vec2(j, i) + 31.); vec2 half_ = vec2(.5 + 3.4 * z.x * z.x, .42 + 1.25 * z.y), mid_ = vec2((j + .5) * 16. + (o.y - .5) * 7., (z.y - .5) * (LANE - 2. * half_.y) * .9);
		vec2 g = half_ - abs(vec2(s, xl) - mid_) + (vnoise(vec2(s, u) * 5.) - .5) * .03; float in_ = o.x < repairs ? clamp(g.x / fs + .5, 0., 1.) * clamp(g.y / fu + .5, 0., 1.) : 0., tone = z.x * .7 + o.y * .3, rim = o.x < repairs ? max(bar(abs(g.x), .016, fs) * step(0., g.y), bar(abs(g.y), .016, fu) * step(0., g.x)) : 0.;
		j = floor(s / 41.); float t0 = h11(j + 90.); if (t0 < repairs * 1.4) { float side = step(.5, fract(t0 * 77.)) * 2. - 1.; d = .30 + .45 * fract(t0 * 31.) - abs(s - (j + .5) * 41. - (fract(t0 * 13.) - .5) * 20.) + (vnoise(vec2(u * 3., j)) - .5) * .05; float hold = step(-LANE * 1.5, side * u);
			float cut = clamp(d / fs + .5, 0., 1.) * hold; if (cut > in_) { in_ = cut; tone = fract(t0 * 53.); } rim = max(rim, bar(abs(d), .016, fs) * hold); }
		in_ *= k; c = mix(c, albedo * mix(.52, 1.12, tone) * (.93 + .14 * mid), in_ * .93); stone = mix(stone, mix(vec3(1.), S.c, .5), in_); rise = max(rise * (1. - in_), in_ * (1. - tone)); seal *= 1. - in_; gap = max(gap * (1. - in_), rim * .6 * k); seal = max(seal, rim * step(.45, fract(tone * 7.)) * .8);
		seal *= k; gap *= k;
	}
	c *= stone;
	// what traffic leaves
	c *= 1. - lane_tone * on * (.65 + .7 * slow); c *= mix(vec3(1.), vec3(1.10, 1.075, 1.03), (1. - on) * .8 * (1. - rise));     // parking and shoulders bleach and gather dust
	c *= 1. + min(tr, 1.2) * polish * (polish > 0. ? .28 : .42) * (1. - .4 * rise); R.rough -= tr * abs(polish) * .20;
	c *= max(.35, 1. - oil * oil_line * .50); R.rough -= oil * oil_line * .12;
	c *= 1. + .10 * k * on * smoothstep(1.15, 1.7, abs(xl)) * (1. - rise);                                                    // between the lanes nobody drives
	float j = floor(s / 55.); vec2 o = h22(vec2(i, j) + 63.); if (viewd < 80. && k > 0. && o.x < skids + .5 * wait) { float l0 = 5. + 13. * o.y, t = (s - (j + .1 + .5 * o.y) * 55.) / l0, side = abs(xl + (o.y - .5) * .5) - .78;
		float a = bar(abs(side), .10, fu) * smoothstep(0., .3, t) * smoothstep(1., .75, t) * (.35 + .65 * vnoise(vec2(u * 46., s * .8))) * k * on; c *= 1. - .50 * a; R.rough -= .12 * a; }
	// dirt along the kerb: dark in the gutter line, pale sand lying on it in drifts
	float grit = smoothstep(.62, .0, e) * (.45 + .55 * mid), drift = smoothstep(1.25, .05, e) * smoothstep(.50, .78, vnoise(p * vec2(1.3, 1.1) + 13.) * .7 + .3 * vnoise(p * 6.)) * (1. - .8 * on);
	c = mix(c, c * vec3(.60, .56, .50), grit * .75); c = mix(c, vec3(.33, .295, .235) * mix(.8, 1.1, S.h), drift * .45); R.rough = mix(R.rough, .95, max(grit * .6, drift));
	// cracks and stains of the masks
	float cr = W.r * smoothstep(.02, .006, max(fu, fs) - .004) * smoothstep(1. - cracks * 1.1, 1.05 - cracks * .7, mix(slow, mid, .4) + age * .35 * tr) * smoothstep(80., 30., viewd) * (1. - rise);
	if (!conc) seal = max(seal, W.g * smoothstep(1. - tar, 1.15 - tar, slow + .12) * (1. - rise));
	gap = max(gap, cr); c *= 1. - .62 * gap * min(1., .5 + .012 / fu); R.ao *= 1. - .6 * gap;
	c = mix(c, vec3(.030) + .02 * S.c * .18, seal * .90); R.rough = mix(R.rough, .46, seal); R.n *= 1. - .75 * seal;
	float sp = W.a * spots; c *= 1. - sp * .55; R.rough -= sp * .1;
	if (viewd < min(45., p992_plain)) { vec2 g = p / .47, id = floor(g), q = h22(id);            // gum and tar, and dry leaves beside the kerb
		if (q.x < spots * .55 * smoothstep(.38, .85, vnoise(p * .45 + 3.) * .7 + .3 * slow) + .55 * smoothstep(.9, .1, e)) { float leaf = step(q.y, smoothstep(1.0, .2, e)), rr = mix(.010 + .050 * q.y * q.y * q.y, .035, leaf); vec2 v = (fract(g) - .2 - .6 * h22(id + 5.)) * .47; float t = q.x * 40.; v = vec2(v.x * cos(t) + v.y * sin(t), (v.y * cos(t) - v.x * sin(t)) * mix(1.1, 2.1, leaf));
			c = mix(c, mix(c * .24, vec3(.16, .095, .040) * (.6 + q.y), leaf), clamp((rr - length(v)) / max(fu, .004) + .5, 0., 1.) * min(1., rr * 1.5 / fu) * (.4 + .5 * h21(id + 9.))); } }
	vec2 t1 = vec2(.80 * p.x - .60 * p.y, .60 * p.x + .80 * p.y), t2 = vec2(.28 * p.x + .96 * p.y, -.96 * p.x + .28 * p.y); t1 += 2.2 * vec2(mid, slow);     // turned and bent, or the puddles stand in rows along the street
	R.low = clamp(.46 * vnoise(t1 * .21 + 77.) + .22 * vnoise(t2 * .62 + 19.) + .08 * vnoise(t1 * 2.3) + tr * .20 + smoothstep(1.4, .1, e) * .42, 0., 1.);
	R.n *= relief * (1. + night_grain * p992_night); R.alb = c * mix(vec3(1.), night_tint, p992_night); R.dry = clamp(tr * .9 - .8 * gap - .5 * (R.low - .4), -1., 1.); return R;
}
