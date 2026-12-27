// Body shared by pave.gdshader (rt/streets meshes, surface per corner) and pave_wg.gdshader (city tiles, surface per material). They define SURF, KERB_DIST, PAINT, SEED, KIND and HOLE.
// surfaces: 0 kerb, 1 main paving, 2 band beside the kerb, 3 tactile ramp plate, 4 plain concrete, 5 soil or grass bed, 6 gutter pan
// Texture reads per pixel, dry: cast slabs, kerb, gutter 4 (3 beyond 25 m). It was 5 to 7: a slab now brings its own offset into the scan, so two blended copies are not needed there.
#ifndef FINE
#define FINE 0.
#endif
#include "surface.gdshaderinc"
#include "neon_light.gdshaderinc"
uniform sampler2DArray pave_ah : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray pave_nra : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform ivec3 layer = ivec3(0, 0, 0);            // kerb, main, band
uniform vec3 tile = vec3(1.6, 1.6, 1.6);
uniform vec3 kerb_albedo : source_color = vec3(0.66, 0.63, 0.57);
uniform vec3 main_a : source_color = vec3(0.70, 0.36, 0.30);
uniform vec3 main_b : source_color = vec3(0.80, 0.56, 0.48);
uniform vec3 band_a : source_color = vec3(0.82, 0.62, 0.54);
uniform vec3 plain_a : source_color = vec3(0.60, 0.585, 0.55);        // uncoloured concrete: repaired slabs, and every slab further than tint_reach from the coloured street
uniform vec4 tint_line = vec4(0.0);              // the coloured street as a line, world x, z to x, z (Miami: Ocean Drive from 5th to 15th Street); all other pavements are plain grey
uniform float tint_reach = 1000000.0;            // metres to either side of it; the default colours every pavement of a place
uniform vec3 tactile_albedo : source_color = vec3(0.84, 0.62, 0.12);
uniform vec3 bed_albedo : source_color = vec3(0.24, 0.20, 0.13);
uniform vec2 panel = vec2(1.5, 1.5);             // cast joints along and across, 0 = the scan has its own
uniform float panel_every = 4.0;                 // panels of one tint before it changes
uniform float dirt : hint_range(0, 1) = 0.5;
uniform float detail : hint_range(0, 1) = 1.0;   // 0: no lids, cracks, chips and tilted slabs (the old look, cheapest)
varying vec3 wpos; varying vec3 wn0;

// 1 inside |d| < w, soft over one pixel; a line thinner than a pixel keeps its true share of it instead of flickering
float slot(float d, float w, float fw) { return (1. - smoothstep(w - .5 * fw, w + .5 * fw + .001, d)) * min(1., 2. * w / fw); }

void fragment() {
	int sf = SURF; float s = UV.x, x = UV.y, e = KERB_DIST; vec2 p = wpos.xz; float up = wn0.y, view = length(VERTEX); bool flat_ = up > .6, cast_ = (sf == 1 || sf == 2) && panel.x > 0., near = view < 25.;
	float slow = vnoise(p * .3), mid = vnoise(p * 1.3 + 9.);
	vec2 px = dFdx(UV), py = dFdy(UV), fw = max(abs(px) + abs(py), vec2(.0008)); mat3 iv = mat3(INV_VIEW_MATRIX); vec3 wx = iv * dFdx(VERTEX), wy = iv * dFdy(VERTEX);
	// which way s and x run in the world: paving follows the kerb, so it is not the same everywhere
	vec3 ts, tx;
	if (flat_) { float det = wx.x * wy.z - wx.z * wy.x; vec2 a = vec2(wy.z, -wy.x) / (abs(det) < 1e-12 ? 1e-12 : det), b = vec2(-wx.z, wx.x) / (abs(det) < 1e-12 ? 1e-12 : det); vec2 gs = a * px.x + b * py.x, gx = a * px.y + b * py.y; ts = vec3(gs.x, 0., gs.y); tx = vec3(gx.x, 0., gx.y); ts /= max(length(ts), 1e-5); tx /= max(length(tx), 1e-5); }
	else { ts = normalize(cross(vec3(0., 1., 0.), wn0)); ts *= dot(wx, ts) * px.x + dot(wy, ts) * py.x < 0. ? -1. : 1.; tx = vec3(0., 1., 0.); }

	int L = sf == 2 ? layer.z : sf == 1 ? layer.y : layer.x; float T = sf == 2 ? tile.z : sf == 1 ? tile.y : tile.x;
	vec2 q = flat_ ? p : vec2(s, wpos.y), pn = sf == 2 ? vec2(panel.x, 50.) : panel, id = vec2(0.), l = vec2(9.), r1 = vec2(.5), r2 = vec2(.5); float h = .5;
	if (cast_) { vec2 g = vec2(s, x) / pn; id = floor(g); l = (fract(g) - .5) * pn; vec2 k = id + float(sf) * 7. + KIND * 31.; r1 = h22(k); r2 = h22(k + 57.); h = h21(k + 11.); q += r1 * 7.; }
	if (sf == 3) { L = 8; T = .6; q = vec2(s, x); } if (sf == 5) { L = 9; T = 1.4; }
	bool own = panel.x <= 0. && (sf == 1 || sf == 2); if (own) q = vec2(s, x);
	Scan S;
	if (cast_ || sf == 3 || own) { vec3 u = vec3(q / T, float(L)); vec4 a = texture(pave_ah, u), n = texture(pave_nra, u); S = Scan(a.rgb / .18, a.a, n.rg * 2. - 1., n.b, n.a); }
	else S = scan(pave_ah, pave_nra, float(L), q / T, vnoise(p * .21));
	vec4 W = texture(wear_tex, p / 13.); float gum = W.a; if (near) gum = max(gum, .8 * texture(wear_tex, p.yx / 5.3 + .4).a);
	vec3 mac = texture(macro_ah, vec3(p / 23., 0.)).rgb / .18; mac = mix(vec3(dot(mac, vec3(.333))), mac, .25);      // the blotches of the aerial scan, not its brown

	vec3 base = kerb_albedo, m = vec3(0.); float joint = 0., clean = 1., moss = 0., rough = clamp(mix(.82, S.r, .85) + .18 * (.5 - S.h), .3, 1.), ao = mix(1., S.ao, .85), spec = .45, porous = .85, keepn = 1.; vec2 tilt = vec2(0.);
	if (cast_) {
		vec2 o_ = p - ts.xz * l.x - tx.xz * l.y - tint_line.xy, ab = tint_line.zw - tint_line.xy; float off = length(o_ - ab * clamp(dot(o_, ab) / max(dot(ab, ab), 1.), 0., 1.));      // from the middle of the slab: the colour changes at a joint
		float again = step(h, .07) * detail, plain = max(step(tint_reach, off), again), pour = h11(floor(id.x / panel_every) + SEED * 13. + floor(id.y / 3.) * 3.1 + KIND * 5.);           // one slab in fourteen was cast again: paler, cleaner
		clean = 1. - .55 * again;
		float fine = FINE; clean *= 1. - .82 * fine;
		base = sf == 2 ? band_a : mix(main_a, main_b, step(.62, pour)); base = mix(base, plain_a * (.86 + .26 * pour), plain);      // what was poured on one day has one grey
		base = mix(base, vec3(.45, .422, .375), fine);
		base *= .83 + .27 * r1.x + .14 * again; base *= mix(vec3(1.), vec3(1.035, 1., .94), r2.y - .5);
		// the trowelled frame of a slab, its rounded edge and the groove itself; every fourth joint is a wide one with felt or weeds in it
		vec2 b = pn * .5 - abs(l); vec2 sg = sign(l); float wide = step(mod(id.x + (l.x > 0. ? 1. : 0.), 4.), .5), rag = near ? .0035 * vnoise(vec2(s + x, s - x) * 24.) : .0017;
		vec2 w = vec2(.004 + .005 * wide, .0035) + rag; vec2 j = vec2(slot(b.x, w.x, fw.x), slot(b.y, w.y, fw.y)); joint = max(j.x, j.y);
		vec2 round_ = smoothstep(w + .013, w, b) * smoothstep(.03, .006, fw); tilt = sg * round_ * .85;
		tilt += (r2 - .5) * .035 * detail;                                            // no slab lies quite level: low sun shows it
		float tool = (1. - smoothstep(.05, .062, min(b.x, b.y))) * smoothstep(.05, .012, max(fw.x, fw.y)); keepn = 1. - .75 * tool; base *= 1. + .055 * tool; rough -= .05 * tool;
		float edge = min(b.x, b.y); base *= 1. - dirt * (.20 * smoothstep(.16, 0., edge) * (.5 + mid)) * clean; base *= 1. - .30 * dirt * (slot(b.x, .020, fw.x) * (.4 + r1.y) + slot(b.y, .016, fw.y) * (.4 + r2.x)) * clean;      // the dirt that the joint gathers is what shows it from afar
		float spill = vnoise(p * .83 + vec2(p.y, -p.x) * .55 + 31.) * .72 + .28 * mid; base *= 1. - dirt * clean * (.22 * smoothstep(.62, .74, spill) + .06 * smoothstep(.47, .53, spill));      // spilt and trodden in: dark in the middle, a faint rim where it dried
		if (near) { vec2 k = smoothstep(vec2(.024, .080), vec2(.005, .016), fw.xx) * (1. - tool), b2 = vec2(vnoise(vec2(s * 88. + r1.y * 9., x * 2.6 + id.x * 3.)), vnoise(vec2(s * 21. + r1.x * 9., x * 1.1 + id.x * 3.))) - .5; base *= 1. + .20 * b2.x * k.x + .13 * b2.y * k.y; tilt.x += b2.x * .24 * k.x; }      // drawn with a broom across the walk
		moss = wide * j.x * step(.45, vnoise(vec2(x * 3., id.x * 5.)));
		if (detail > 0. && near) {
			if (r2.x > .88) {                                                         // cracked right through
				float a = r1.y * 3.14, cs = cos(a), sn = sin(a), c = l.x * cs + l.y * sn + (r1.x - .5) * .5 + (vnoise(l * 5. + id) - .5) * .22 + (vnoise(l * 31.) - .5) * .02, f = max(fw.x, fw.y);
				float k = slot(abs(c), .0022, f); joint = max(joint, k * .9); tilt -= vec2(cs, sn) * sign(c) * smoothstep(.012, .002, abs(c)) * .5 * smoothstep(.02, .005, f); base *= mix(1., .90 + .1 * r1.x, step(0., c)); }
			else if (r2.x < .035) {                                                   // lid of a water meter or a valve
				bool ring = r1.x > .6; vec2 o = l - (r1 - .5) * .5, z = ring ? vec2(.11) : vec2(.15, .23); float d = ring ? length(o) - z.x : max(abs(o.x) - z.x, abs(o.y) - z.y), f = max(fw.x, fw.y), in_ = smoothstep(.5 * f, -.5 * f, d);
				vec2 g = abs(fract(o * 28.) - .5); float stud = smoothstep(.40, .28, max(g.x, g.y)) * smoothstep(.02, .008, f);
				base = mix(base, r1.y > .55 ? vec3(.055, .053, .050) : vec3(.27, .265, .25), in_); porous = mix(porous, .2, in_); rough = mix(rough, .55, in_); clean = mix(clean, .6, in_); keepn *= 1. - in_; tilt *= 1. - in_; base *= 1. - in_ * .35 * (1. - stud);
				joint = max(joint, slot(abs(d), .005, f)); }
		}
		// row beside the kerb: joint behind the kerb stone, sand and wet dirt in the first hand's breadth
		if (e < 3.) { joint = max(joint, slot(abs(e - .155), .005, fw.y)); base = mix(base, base * vec3(.62, .57, .49), dirt * .75 * smoothstep(.42, .15, e) * smoothstep(.25, .75, mid + .3 * slow)); }
	} else if (own) base = sf == 2 ? band_a : main_a;
	else if (sf == 0 || sf == 6) {                                                    // joints every ten feet, in line with those of the pavement
		float k = s / 3.048, c = floor(k + .5), o = (k - c) * 3.048; joint = slot(abs(o), .0045, fw.x); tilt.x = -sign(o) * smoothstep(.016, .004, abs(o)) * .7 * smoothstep(.03, .006, fw.x); base *= .90 + .18 * h11(floor(k) + .5);
		base = mix(base, plain_a, .5 * step(h11(floor(k) + 41.), .12)); }
	else if (sf == 3) { base = tactile_albedo; float b = min(min(x, .61 - x), min(abs(s), abs(1.5 - s))); joint = .6 * slot(b, .006, fw.y); }
	else if (sf == 5) base = bed_albedo;

	vec3 c = base * mix(vec3(1.), S.c, .8 * keepn + .1) * mix(vec3(1.), mac, (.4 + .35 * dirt) * clean) * (.88 + .24 * slow);
	c = mix(c, c * vec3(.60, .54, .46), smoothstep(.5, .85, W.b) * dirt * .6 * clean);                      // leaf and drink stains
	c *= 1. - .55 * W.r * dirt * step(.45, slow); c *= 1. - gum * (sf == 0 ? .35 : .62) * dirt * clean;        // hairlines, trodden chewing gum
	vec2 n = S.n * (sf == 3 ? 1.3 : .8 * keepn) * (1. - joint);
	c *= mix(1., .30, joint); c = mix(c, vec3(.05, .075, .022), moss * dirt); ao *= 1. - .6 * joint;

	if (sf == 4 && !flat_ && wpos.y < 1.3) {                                          // a sea wall: weed and wet concrete as far as tide and slap reach, a crust of oysters at the water, salt above
		float y = wpos.y + .22 * (mid - .5) + .10 * (vnoise(vec2(s * 3.1, 2.)) - .5), wetline = smoothstep(.52, .30, y), weed = smoothstep(.30, .02, y), crust = smoothstep(.45, .7, vnoise(vec2(s, wpos.y) * 17.)) * smoothstep(-.35, -.1, y) * smoothstep(.22, .05, y);
		c *= 1. + .22 * smoothstep(.95, .60, y) * (1. - wetline); c = mix(c, c * vec3(.40, .40, .36), wetline); c = mix(c, vec3(.030, .036, .018) * (.6 + .8 * S.h), weed * .8); c = mix(c, vec3(.24, .23, .20) * (.5 + .9 * S.h), crust * .6); rough = mix(rough, .34, wetline * (1. - crust)); }
	if (sf == 0) {
		float face = clamp(1. - x / .13, 0., 1.), hk = HOLE.y > 0. ? HOLE.y : 1.; int pt = PAINT; bool drain = HOLE.y > 0. && abs(HOLE.x) < 1.;
		float a = vnoise(vec2(s * 1.7, x * 9.)), b = vnoise(vec2(s * 11., x * 26.)), chip = 0.;
		if (detail > 0. && near) {                                                    // the nose is knocked off here and there: broken stone, pale or rusty
			float nose = 1. - smoothstep(.02, .055, abs(x - .155)); chip = smoothstep(.60, .66, nose * (.42 * vnoise(vec2(s * 2.3, 3.)) + .30 * b + .26 * vnoise(vec2(s * 37., x * 40.)))); n = mix(n, (S.n + vec2(b - .5, a - .5)) * 1.6, chip); }
		if (pt > 0) { vec3 pcx = pt == 1 ? vec3(.62, .39, .045) : pt == 2 ? vec3(.44, .055, .04) : pt == 3 ? vec3(.68) : pt == 5 ? vec3(.022) : vec3(.05, .13, .35);
			// old paint: gone where tyres rub and shoes step, flaking along the nose, chalky on top
			float hold = .62 - .30 * smoothstep(.55, .9, vnoise(vec2(s * .37, 8.))) - .22 * smoothstep(.06, 0., abs(x - .155)) - .12 * smoothstep(.17, .25, x), k = smoothstep(.0, .10, hold - .5 * vnoise(vec2(s * 5.3, x * 21.)) - .28 * vnoise(vec2(s * 41., x * 45.)) - .10 * S.h) * (1. - chip) * (1. - joint);
			c = mix(c, pcx * (.78 + .22 * S.c) * (.80 + .30 * a), k); porous = mix(porous, .3, k); rough = mix(rough, .62, k); }
		c = mix(c, kerb_albedo * vec3(.92, .82, .68) * (.55 + .8 * b), chip);
		if (!flat_ || x < .16) {                                                       // splashed dark from below, rubber drawn along by tyres
			c *= mix(1., .42 + .36 * a, dirt * (.35 + .65 * face)); c *= .62 + .38 * smoothstep(.0, .035, x);
			float rub = smoothstep(.62, .80, vnoise(vec2(s * .55, x * 55.))) * smoothstep(.45, .7, vnoise(vec2(s * .21, 5.))) * smoothstep(.02, .05, x); c = mix(c, vec3(.035), rub * .6 * dirt); }
		else c *= 1. - .30 * dirt * smoothstep(.215, .262, x);                         // dirt in the joint to the pavement or the lawn
		c *= 1. - .3 * dirt * smoothstep(.55, .8, vnoise(vec2(s * .9, 4.)));
		if (HOLE.y > 0. && HOLE.x > 15.) { c *= .10; ao = 0.; spec = .1; }                // inside a drain
		else if (drain) c = mix(c, c * vec3(.62, .50, .40), .7 * smoothstep(.10, .05, x) + .25 * a);
	}
	if (sf == 6) {
		float a = vnoise(vec2(s * .8, x * 6.)), b = vnoise(vec2(s * 9., x * 15.)), f = max(fw.x, fw.y); c *= .84;
		c *= 1. - .38 * dirt * smoothstep(.26, .05, abs(x - .13) + .10 * a);              // where the water runs
		float silt = smoothstep(.0, .10, .115 * (.25 + 1.2 * vnoise(vec2(s * .33, 2.))) + .05 * b - x) * dirt; c = mix(c, vec3(.215, .175, .125) * (.55 + .8 * b), silt * .85); rough = mix(rough, .95, silt); n *= 1. - .6 * silt;     // sand and crumbled leaves swept against the kerb
		c *= mix(1., .45, smoothstep(.018 + f, 0., x));
		if (near) { vec2 g = vec2(s, x + .02) / .085, id2 = floor(g), z = h22(id2 + 3.); if (z.x < .05 + .55 * silt + .30 * smoothstep(.55, .85, vnoise(vec2(s * .21, 6.))) * step(id2.y, 1.5)) {      // dry leaves lie where the water left them
			float t = z.y * 40.; vec2 v = (fract(g) - .3 - .4 * h22(id2 + 9.)) * .085; v = vec2(v.x * cos(t) + v.y * sin(t), (v.y * cos(t) - v.x * sin(t)) * 2.3); float in_ = clamp((.034 - length(v)) / max(f, .003) + .5, 0., 1.) * min(1., .05 / f);
			c = mix(c, mix(vec3(.16, .095, .040), vec3(.23, .17, .07), z.x * 3.) * (.5 + .8 * fract(z.y * 17.)), in_ * .85); rough = mix(rough, .8, in_); } }
		float brk = x - (.424 + .030 * vnoise(vec2(s * 2.1, 1.)) - .018 * b); c = mix(c, vec3(.095, .092, .088) * mix(vec3(1.), S.c, .8), smoothstep(-.5 * f, .5 * f + .002, brk)); c *= 1. - .7 * slot(abs(brk + .004), .004, f);        // ragged edge of the asphalt and the crack before it
		if (HOLE.y > .5 && abs(HOLE.x) < 1.) { vec2 g = vec2(HOLE.x, x - .215); vec2 z = vec2(.44, .185) - abs(g); float in_ = smoothstep(-.5 * f, .5 * f, min(z.x, z.y));
			float bar = min(slot(abs(fract(g.x / .055) - .5) * .055, .0125, fw.x), smoothstep(-.5 * f, .5 * f, min(z.x - .03, z.y - .03))) * (1. - slot(abs(g.y), .012, fw.y));
			c = mix(c, mix(vec3(.13, .105, .085) * (.6 + .7 * b), vec3(.004), bar), in_); rough = mix(rough, .6, in_); ao = mix(ao, 1. - .9 * bar, in_); joint = max(joint * (1. - in_), slot(abs(min(z.x, z.y)), .005, f)); c *= 1. - .6 * joint; n *= 1. - in_; porous = mix(porous, .2, in_); }
	}
	float low = flat_ ? clamp(vnoise(p * .5 + 3.) * .7 + .15 * mid + .5 * joint + (sf == 6 ? .35 * smoothstep(.40, .05, x) : 0.), 0., 1.) : 0.;       // water stands in joints and gutters first
	if (max(max(WET, PUD), max(SNOW, sand)) > 0.) weather_at(c, rough, spec, n, ao, S.h, low, porous, p, p992_time, 0., WET, PUD * (sf == 6 ? .80 : .42));          // dry weather: ten noise lookups less. As on the road, but a pavement falls towards its gutter: fewer puddles, and the gutter runs
	ALBEDO = c; ROUGHNESS = rough; SPECULAR = spec; AO = ao; AO_LIGHT_AFFECT = .3;
	EMISSION = p992_neon_ground(wpos, normalize(wpos - p992_origin - CAMERA_POSITION_WORLD), ALBEDO, ROUGHNESS, WET);      // colour of signs and lit fronts
	vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz);
	tilt *= smoothstep(.05, .2, rough);      // a puddle lies level
	 vec3 t1 = flat_ ? vec3(1., 0., 0.) : ts, t2 = flat_ ? vec3(0., 0., -1.) : vec3(0., 1., 0.);
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(gn * 1.6 + t1 * n.x + t2 * n.y + (ts * tilt.x + tx * tilt.y) * 1.6), 0.)).xyz);
}
