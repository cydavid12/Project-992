// Sea surface: geometry from the wave textures, slopes per pixel, roughness from the slopes the pixel cannot show. Opaque on purpose: shallow water shows its
// bed through an analytic model, so the engine's screen-space reflections keep working. Colour model is the same as World/water_ocean_bpy.py.
// Two shaders are made of this text. ocean.gdshader (SOLVER) has the computed surf, the wet sand and the wake window and must throw pixels away on dry sand. ocean_bay.gdshader has none
// of that: no discard, so the chip can drop hidden water early, and up to 11 fewer texture reads. Both know the open sea and the bay.
uniform sampler2DArray disp : repeat_enable, filter_linear; uniform sampler2DArray slope : repeat_enable, filter_linear_mipmap_anisotropic;
#ifdef SOLVER
uniform sampler2D shore : repeat_disable, filter_linear; uniform sampler2D foam : repeat_disable, filter_linear; uniform sampler2D drift : repeat_disable, filter_linear; uniform sampler2D wake : repeat_disable, filter_linear;
#endif
uniform sampler2D bed : repeat_disable, filter_linear; uniform sampler2D open_map : repeat_disable, filter_linear;      // height; green of the second, a quarter of the size: share of the ocean swell
uniform vec4 bed_rect; uniform bool has_shore = false; uniform bool has_exposure = false; uniform vec2 shore_corner; uniform vec2 wake_corner; uniform vec2 eye; uniform vec2 draw_origin; uniform float now; uniform float level; uniform float wind_ms; uniform float sea_depth = 8.0; uniform float shore_depth = 8.0;
uniform vec3 deep_c; uniform vec3 surf_c; uniform vec3 k_c; uniform vec3 bed_c; uniform vec3 sand_c; uniform float silt;
uniform vec3 deep_in; uniform vec3 inlet_in; uniform vec3 surf_in; uniform vec3 k_in; uniform vec2 bay = vec2(1.0); uniform bool shore_on = true;       // sheltered water: its own colour, share of the wave height it has
uniform bool wake_sim = true;            // false: boats keep straight courses, their waves come from ship_waves() everywhere and nothing is computed
uniform int boat_n = 0; uniform vec4 boat_a[8]; uniform vec4 boat_b[8];                                  // x, z, heading x, z; speed, half length, half beam, draught
global uniform float p992_rain; uniform float sea_lift = 1.0; uniform vec3 sun_to = vec3(0.0, -1.0, 0.0);                 // towards the sun; below the horizon: no glitter
uniform vec2 wind_to = vec2(1.0, 0.0); uniform sampler2DArray mirror : repeat_disable, filter_linear; uniform vec2 mirror_at = vec2(0.0); uniform float mirror_on = 0.0; uniform float mirror_gain = 1.0; uniform mat3 mirror_view;
uniform sampler2D walls : repeat_disable, filter_linear, hint_default_black; uniform vec2 flow_corner = vec2(0.0); uniform float flow_on = 0.0; // flow.glsl, 512 m round the eye: direction to the nearest wall times how much it throws back, distance, torn water behind piers; 0 skips it
const float SW = 512.0; const float WW = 256.0; const float FW = 512.0; const vec4 LEN = vec4(1021.0, 167.0, 39.7, 9.13); const vec4 CUT = vec4(80.0, 8.0, 2.0, .3);
varying vec2 rest; varying float cell; varying float crest; varying float vsim; varying float open_v;

#ifdef SOLVER
vec2 suv(vec2 w) { return (w - shore_corner) / SW; }
float in_box(vec2 u, float m) { vec2 e = min(u, 1.0 - u); return has_shore && shore_on ? smoothstep(0.0, m, min(e.x, e.y)) : 0.0; }
#endif
float bed_at(vec2 w) { return textureLod(bed, (w - bed_rect.xy) / bed_rect.zw, 0.0).r - level; }
float open_at(vec2 w) { return has_exposure && has_shore ? textureLod(open_map, (w - bed_rect.xy) / bed_rect.zw, 0.0).g : 1.0; }
float bed_sim(vec2 w) { return max(bed_at(w), -1.25 * shore_depth); }
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 h22(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p) { float a = 0.0, w = .5; for (int i = 0; i < 4; i++) { a += w * vn(p); p = mat2(vec2(1.6, 1.2), vec2(-1.2, 1.6)) * p; w *= .5; } return a; }
float edges(vec2 p) { vec2 i = floor(p), f = fract(p); float a = 8.0, b = 8.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 g = vec2(float(x), float(y)); vec2 r = g + h22(i + g) - f; float d = dot(r, r); if (d < a) { b = a; a = d; } else if (d < b) b = d; } return sqrt(b) - sqrt(a); }
// threads and islands of foam: 0 on a thread, about 1 in the middle of a hole
float bubbles(vec2 p) { return .5 * vn(p * 2.3) + .3 * vn(p * 6.1 + 4.0) + .2 * vn(p * 15.0 + 8.0); }
float lace(vec2 p) { p += (vec2(fbm(p * .55), fbm(p * .55 + 7.7)) - .47) * 2.2; return .42 * smoothstep(0.0, .55, edges(p * .62)) + .36 * smoothstep(0.0, .5, edges(p * 1.9)) + (fbm(p * .28 + 3.0) - .47) * 1.3; }

// The clock starts again after 1152 s (ocean.gd, LOOP). Whatever drifts with it goes round a circle or in whole numbers, so nothing jumps then.
vec2 ring(float r) { return r * vec2(cos(now * .00545415), sin(now * .00545415)); }
void vertex() {
	cell = UV2.x; float n = UV2.y; vec2 idx = UV; vec2 at = floor(eye / (2.0 * cell)) * 2.0 * cell;                       // rings move in whole steps: vertices never slide through the waves
	vec2 a = abs(idx) / n; float mo = smoothstep(.72, .96, max(a.x, a.y)); vec2 even = floor(idx * .5 + .5) * 2.0; vec2 w = at + mix(idx, even, mo) * cell; rest = w; float c = cell * (1.0 + mo);
	vec3 d = vec3(0.0); float zb = has_shore ? bed_at(w) : -50.0, op = open_at(w), sim = 0.0, h = max(-zb, 0.0);
#ifdef SOLVER
	vec2 u = suv(w); float B = 0.0; vec4 s = vec4(0.0);
	if (has_shore) { s = textureLod(shore, u, 0.0); sim = in_box(u, .06) * (1.0 - smoothstep(.72 * shore_depth, shore_depth, -zb)); h = mix(h, s.x, in_box(u, .06)); B = s.w * sim; }
#endif
	float shal = smoothstep(.12, 2.4, h);
	if (c < 60.0) d += textureLod(disp, vec3(w / LEN.x, 0.0), 0.0).xyz * (1.0 - smoothstep(20.0, 60.0, c)) * (1.0 - sim) * smoothstep(.0, 3.0, h) * op;
	if (c < 6.0) d += textureLod(disp, vec3(w / LEN.y, 1.0), 0.0).xyz * (1.0 - smoothstep(2.0, 6.0, c)) * shal * mix(bay.x, 1.0, op);
	if (c < 1.5) d += textureLod(disp, vec3(w / LEN.z, 2.0), 0.0).xyz * (1.0 - smoothstep(.5, 1.5, c)) * shal * mix(bay.y, 1.0, op);
#ifdef SOLVER
	if (sim > 0.0) d.y += (s.x > .004 ? max(s.x, .04 + .02 * c) + max(zb, -1.25 * shore_depth) : zb + .04 + .02 * c) * sim;
	vec2 q = (w - wake_corner) / WW; vec2 e = min(q, 1.0 - q); if (min(e.x, e.y) > 0.0 && c < 3.0) d.y += textureLod(wake, q, 0.0).x;
	if (B > .02 && c < 1.5) { vec4 dr = textureLod(drift, u, 0.0); vec2 p = w - dr.xy; float r = (1.0 - abs(vn(p / 1.5) * 2.0 - 1.0)) * .6 + vn(p / .6) * .4 - .4; d.y += B * min(h, 1.3) * .55 * r; }
#else
	// Under dry land the sheet goes down out of the way (road ramps and cellars may lie below the sea). Only where every neighbour is land too, so no edge of the sea moves.
	if (zb > .3 && min(min(bed_at(w + vec2(c, 0.0) * 1.5), bed_at(w - vec2(c, 0.0) * 1.5)), min(bed_at(w + vec2(0.0, c) * 1.5), bed_at(w - vec2(0.0, c) * 1.5))) > .3) d.y -= 30.0;
#endif
	crest = max(d.y, -3.0); open_v = op; vsim = sim; vec2 draw = w - draw_origin; VERTEX = vec3(draw.x, 0.0, draw.y) - (MODEL_MATRIX[3].xyz) * vec3(1.0, 0.0, 1.0) + d; NORMAL = vec3(0.0, 1.0, 0.0);
}

// Boats beyond the computed window: Kelvin's ship waves by stationary phase. Behind a boat of speed U the angle to its track is y / x = t / (1 + 2 t^2), with the two
// roots t of the diverging and the transverse system; wave number g / U^2 (1 + t^2). Returns slope x, z, churned water, slope variance too fine for the pixel.
vec4 ship_waves(vec2 w, float px) {
	vec4 o = vec4(0.0);
	for (int i = 0; i < boat_n; i++) {
		vec4 A = boat_a[i], B = boat_b[i]; vec2 d = w - A.xy, side = vec2(-A.w, A.z); float x = B.y - dot(d, A.zw), y = dot(d, side), U = B.x; if (U < 1.0 || x <= .5 || x > 900.0 || abs(y) > .36 * x + B.z) continue;
		float run = smoothstep(1.0, 6.0, U), wide = B.z * (.9 + .02 * x); o.z = max(o.z, run * smoothstep(wide * 1.15, wide * .55, abs(y)) * exp(-x / (U * 11.0)) * smoothstep(B.y, 2.0 * B.y, x));
		float q = clamp(abs(y) / x, 1e-3, .3535), root = sqrt(max(1.0 - 8.0 * q * q, 0.0)), k0 = 9.81 / (U * U), size = .38 * B.w * min(U / 5.0, 1.8) * sqrt(2.0 * B.y / (x + 2.0 * B.y)) * exp(-x / 420.0) * smoothstep(.36, .33, abs(y) / x), slow = clamp(1.6 - U / sqrt(19.62 * B.y), .12, 1.0);
		o.z = max(o.z, .62 * run * exp(-x / (5.0 * B.y)) * smoothstep(.5 + .05 * x, 0.0, abs(abs(y) - B.z * .8 - .20 * x)));                 // bow wave breaking along the first metres of the V
		for (int m = 0; m < 2; m++) {
			float t = (1.0 + (m == 0 ? root : -root)) / (4.0 * q), c = sqrt(1.0 + t * t), k = k0 * c * c, a = size * (m == 0 ? 1.0 : slow) * exp(-k * k * .055), seen = smoothstep(2.0, 5.0, 6.2832 / (k * px)), st = min(a * k, .3);
			o.xy += seen * st * cos(k0 * c * (x - abs(y) * t)) * (-A.zw - side * sign(y) * t) / c; o.w += (1.0 - seen) * .5 * st * st;
		}
	}
	return o;
}
// The far scene by direction, smeared by the waves' own spread (blur.glsl made the four strengths). The picture was taken from mirror_at, not from this water: the ray is followed 900 m,
// about the middle of what stands round the bay. a: how much of the ray the picture knows; the rest stays the engine's sky.
vec4 mirrored(vec3 n, vec3 V, float var, vec2 w) {
	vec3 r = reflect(-V, n); r.y = max(abs(r.y), .004); r = normalize(r); vec3 p = r * 900.0; p.xz += clamp(w - mirror_at, vec2(-600.0), vec2(600.0)); vec3 c = mirror_view * p; if (c.z > -1.0) return vec4(0.0);
	vec2 t = vec2(c.x, -c.y * 768.0 / 304.0) / -c.z; float a = smoothstep(1.0, .9, abs(t.x)) * smoothstep(-1.0, -.9, t.y); if (a <= 0.0) return vec4(0.0);
	vec2 q = clamp(t * .5 + .5, vec2(.002), vec2(.998)); float deg = 57.3 * 1.4 * sqrt(var), l = deg < 1.2 ? deg / 1.2 : min(1.0 + log(deg / 1.2) / 1.0986, 3.0), i = floor(l);
	vec3 m = textureLod(mirror, vec3(q, i), 0.0).rgb; if (l > i) m = mix(m, textureLod(mirror, vec3(q, i + 1.0), 0.0).rgb, l - i); return vec4(m, a);
}
float sea_fresnel(float nv, float sv) { return .02 + .98 * pow(1.0 - nv, 5.0 * exp(-2.69 * sv)) / (1.0 + 22.7 * sv * sqrt(sv)); }      // sv: standard deviation of the slopes the pixel cannot show
// Glitter: a share q of the slopes too fine for the pixel is taken out of the roughness and given back as one tilted facet per cell, which turns about twice a second. On average the light is
// the same; seen, it is sparks instead of a dull glow. Only round the sun's mirror image, and only as far as a pixel still holds few facets. The engine lights it, so shade and clouds count.
vec2 facet(vec2 w, float s) {
	vec2 i = floor(w / s); float beat = now * 2.5 + h21(i) * 9.0, k = floor(beat), f = smoothstep(.15, .85, fract(beat)); vec2 a = h22(i + 7.3 * mod(k, 97.0)), b = h22(i + 7.3 * mod(k + 1.0, 97.0));
	return mix(sqrt(-2.0 * log(max(a.x, 1e-4))) * vec2(cos(TAU * a.y), sin(TAU * a.y)), sqrt(-2.0 * log(max(b.x, 1e-4))) * vec2(cos(TAU * b.y), sin(TAU * b.y)), f);
}
// Rings of rain drops: one drop per cell and beat, slope of a short travelling ring. These are a few centimetres wide, so only the near water shows them.
vec2 rain_rings(vec2 w, float t) {
	vec2 o = vec2(0.0);
	for (int l = 0; l < 3; l++) { vec2 p = w * (2.6 + 1.7 * float(l)) + float(l) * 17.3, i = floor(p); float beat = t * 1.7 + h21(i + float(l) * 5.0) * 7.0, age = fract(beat); vec2 c = (h22(i + floor(beat) * 3.7) * .5 + .25), d = p - i - c; float r = length(d), at = age * .30; o += d / max(r, .01) * sin((r - at) * 55.0) * smoothstep(.07, .0, abs(r - at)) * (1.0 - age) * step(h21(i + floor(beat) * 1.3), p992_rain * 1.1); }
	return o;
}
// The same drops seen from a bridge: rings about 1.6 m across and 22 cm thick. Farther than that the water is only a dull skin.
vec2 rain_broad(vec2 w, float t) {
	vec2 o = vec2(0.0);
	for (int l = 0; l < 2; l++) { vec2 p = w * .72 + float(l) * 9.0, i = floor(p); float beat = t * .55 + h21(i + float(l) * 3.1) * 6.0, age = fract(beat); vec2 c = h22(i + floor(beat) * 2.3) * .6 + .2, d = p - i - c; float r = length(d), at = age * 1.15; o += d / max(r, .02) * sin((r - at) * 28.0) * smoothstep(.16, .0, abs(r - at)) * (1.0 - age) * step(h21(i + floor(beat)), p992_rain); }
	return o;
}
vec4 slopes(vec2 w, float i, float len) { return texture(slope, vec3(w / len, i)); }
void fragment() {
	vec2 w = rest; float zb = has_shore ? bed_at(w) : -50.0, h = max(-zb, 0.0), ex = open_v, dry = 0.0, edge = 400.0, sim = 0.0, p1 = length(dFdx(w)), p2 = length(dFdy(w)), px = max(p1, p2); vec2 f = vec2(0.0);
#ifdef SOLVER
	vec2 u = suv(w); float box = in_box(u, .06); vec4 s = vec4(0.0); sim = vsim;
	if (box > 0.0) { s = texture(shore, u); h = mix(h, s.x + max(-1.25 * shore_depth - zb, 0.0), box); vec3 q = texture(foam, u).xyz; f = q.xy * box; vec2 j = (vec2(vn(w * .9), vn(w * .9 + 9.0)) - .5) * 1.2; vec2 e1 = vec2(1.3, .5) / SW, e2 = vec2(-.5, 1.3) / SW, uj = u + j / SW; dry = q.z; edge = .25 * (texture(foam, uj + e1).z + texture(foam, uj - e1).z + texture(foam, uj + e2).z + texture(foam, uj - e2).z); }
	if (has_shore && zb > 0.0 && (box < .02 || (s.x < .004 && edge > mix(90.0, 210.0, h21(FRAGCOORD.xy + fract(TIME) * 61.0))))) discard;                                       // dry land belongs to the terrain
#endif
	float shal = smoothstep(.12, 2.4, h), keep = (1.0 - sim) * ex, bx = mix(bay.x, 1.0, ex), by = mix(bay.y, 1.0, ex), gust = clamp(.45 + 1.1 * (.62 * vn(w / 160.0 + ring(1.037)) + .33 * vn(w / 74.0 - ring(1.556))), .4, 1.6);
	vec4 a = vec4(0.0), b = slopes(w, 1.0, LEN.y), c = slopes(w, 2.0, LEN.z), e = slopes(w, 3.0, LEN.w), e2 = e;
	if (keep > .004) a = slopes(w, 0.0, LEN.x);                                 // no ocean swell in a sheltered bay: not read there
	if (px < 3.0) e2 = slopes(mat2(vec2(.9, .436), vec2(-.436, .9)) * w, 3.0, LEN.w * 1.618);              // beyond, both reads give the same mean of the whole patch
	b *= vec4(bx, bx, bx * bx, bx); c *= vec4(by, by, by * by, by); float fine = gust * max(shal, .25 * smoothstep(.01, .2, h));
	vec2 sl = a.xy * keep + b.xy * shal + c.xy * shal * mix(1.0, gust, .4) + (e.xy + mat2(vec2(.9, -.436), vec2(.436, .9)) * e2.xy) * .72 * fine;
	float var = max(a.z - dot(a.xy, a.xy), 0.0) * keep + max(b.z - dot(b.xy, b.xy), 0.0) * shal + max(c.z - dot(c.xy, c.xy), 0.0) * shal + (max(e.z - dot(e.xy, e.xy), 0.0) + max(e2.z - dot(e2.xy, e2.xy), 0.0)) * .52 * gust * gust * shal;
	// Walls throw the waves back: the thrown-back sea is the same sea seen in a mirror standing on the wall, so it is read there and its slope turned round. Two reads, only within 24 m of a wall.
	float slap = 0.0, torn_w = 0.0;
	if (flow_on > .5) { vec2 fu = (w - flow_corner) / FW, fe = min(fu, 1.0 - fu); if (min(fe.x, fe.y) > .004) { vec4 wl = texture(walls, fu); float d = wl.z, much = length(wl.xy); torn_w = wl.w;
		if (d < 24.0 && much > .02) { vec2 n = wl.xy / much; float off = max(d - 1.0, 0.0), back = much * smoothstep(24.0, 2.0, d) * smoothstep(.0, .5, h); vec2 m = w + 2.0 * off * n; vec4 r = slopes(m, 2.0, LEN.z) * vec4(by, by, by * by, by), t = slopes(m, 3.0, LEN.w); vec2 g = r.xy + t.xy * .72 * gust; sl += (g - 2.0 * dot(g, n) * n) * back; var += (max(r.z - dot(r.xy, r.xy), 0.0) + max(t.z - dot(t.xy, t.xy), 0.0) * .5) * back * back;
			float to = dot(wind_to, n) * .5 + .5, blow = smoothstep(3.0, 15.0, wind_ms) * mix(.25, 1.0, to), wide = .5 + 2.6 * blow, beat = vn(vec2(dot(w, vec2(-n.y, n.x)) * .22, off * .3) + ring(60.0)) * .7 + vn(w * .8 + ring(36.0)) * .5; slap = smoothstep(wide, 0.0, off) * (.20 + 1.05 * blow) * smoothstep(.25, .85, beat + .35 * blow) * max(much, .5); } } }
	float churn = 0.0, away = 1.0;
#ifdef SOLVER
	if (sim > 0.0) { vec2 t = vec2(1.0 / SW, 0.0); vec4 r = texture(shore, u + t), l = texture(shore, u - t), o = texture(shore, u + t.yx), v = texture(shore, u - t.yx); vec2 g = .5 * vec2(r.x + bed_sim(w + vec2(1, 0)) - l.x - bed_sim(w - vec2(1, 0)), o.x + bed_sim(w + vec2(0, 1)) - v.x - bed_sim(w - vec2(0, 1))); sl += clamp(g, -1.2, 1.2) * sim; }
	vec2 q = (w - wake_corner) / WW; vec2 qe = min(q, 1.0 - q); if (wake_sim) away = smoothstep(.10, .02, min(qe.x, qe.y));
	if (wake_sim && min(qe.x, qe.y) > .004) { vec2 t = vec2(1.0 / WW, 0.0); vec4 k = texture(wake, q); vec2 gs = .5 * vec2(texture(wake, q + t).x - texture(wake, q - t).x, texture(wake, q + t.yx).x - texture(wake, q - t.yx).x); float gl = length(gs); sl += gs * min(1.0, .40 / max(gl, 1e-4)); var += max(gl - .40, 0.0) * .5; churn = k.z; }
#endif
	if (boat_n > 0 && away > 0.0) { vec4 g = ship_waves(w, px) * away; vec2 gs = g.xy * shal; float gl = length(gs); sl += gs * min(1.0, .32 / max(gl, 1e-4)); var += g.w + max(gl - .32, 0.0) * .3; churn = max(churn, g.z); }
	if (p992_rain > .01) { float near = smoothstep(.14, .02, px), mid = smoothstep(.6, .06, px); if (mid > 0.0) sl += rain_broad(w, now) * mid * .25; if (near > 0.0) sl += rain_rings(w, now) * near * .45; var += p992_rain * mix(.004, .016, smoothstep(.1, 1.0, px)); }        // rings where a pixel can show them, a matt skin beyond
	// foam: whitecaps, computed surf or its far stand-in, churned water behind boats, slap at walls, streaks in a gale
	float gale = smoothstep(11.0, 20.0, wind_ms), caps = max(max(a.w * keep, b.w), c.w * .8) * shal, dens = max(max(max(f.x * 1.12, f.y * .74), max(caps * .75, churn * .8)), max(slap, torn_w));
	if (gale > 0.0) { vec2 g = vec2(dot(w, wind_to), dot(w, vec2(-wind_to.y, wind_to.x))); dens = max(dens, gale * shal * .52 * smoothstep(.50, .85, vn(vec2(g.x * .035, g.y * .42) + ring(9.0)) * .65 + vn(vec2(g.x * .12, g.y * 1.1) + 7.0) * .35)); }
#ifndef SOLVER
	if (ex > .05 && h < 2.4) { float ph = fract(now / 8.0 + sqrt(h) * 2.1 + vn(w / 45.0) * 1.4), front = exp(-ph * 4.5) * smoothstep(0.0, .04, ph); dens = max(dens, ex * max(front * smoothstep(2.2, 1.1, h) * mix(.6, 1.1, vn(w / 17.0)), .55 * smoothstep(.45, .0, h))); }      // lines of breakers that come in, for beaches far enough away
#endif
	float cov = 0.0, fh = .5; vec2 fg = vec2(0.0);
	if (dens > .03) { vec4 dr = vec4(wind_to * now * .05, wind_to * now * .05); float ph = fract(now / 8.0), w1 = 1.0 - abs(2.0 * ph - 1.0); vec2 o1 = vec2(13.7, 7.3) * mod(floor(now / 8.0), 9.0), o2 = vec2(9.1, 17.3) * mod(floor(now / 8.0 + .5), 9.0) + 31.0; float blur = .17 + clamp(px * .35, 0.0, .8);
#ifdef SOLVER
		if (box > 0.0) dr = texture(drift, u);
#endif
		if (px < 1.8) { cov = smoothstep(-.02 - blur * .3, blur, dens * 1.18 - lace(w - dr.xy + o1) - .16) * w1; if (w1 < .98) cov += smoothstep(-.02 - blur * .3, blur, dens * 1.18 - lace(w - dr.zw + o2) - .16) * (1.0 - w1); } cov = mix(cov, dens * dens * 1.1, smoothstep(.3, 1.8, px)) * smoothstep(.03, .12, dens); cov = clamp(cov, 0.0, 1.0);
#ifdef SOLVER
		if (box > 0.0) { vec2 t = vec2(1.5 / SW, 0.0); vec4 gx = texture(drift, u + t) - texture(drift, u - t), gy = texture(drift, u + t.yx) - texture(drift, u - t.yx); vec2 g = max(abs(gx.xz) + abs(gx.yw), abs(gy.xz) + abs(gy.yw)) / 3.0; float torn = smoothstep(.7, 2.0, mix(g.y, g.x, w1));      // wound up in an eddy: a fresh pattern instead of hair
			if (torn > 0.0) { cov = mix(cov, smoothstep(-.02 - blur * .3, blur, dens * 1.18 - lace(w + 51.0) - .16), torn); dr *= 1.0 - torn; } }
#endif
		float near = smoothstep(1.2, .1, px), thin = 1.0 - smoothstep(.45, 1.05, dens); if (near > 0.0) { vec2 bp = w - (w1 > .5 ? dr.xy - o1 : dr.zw - o2); fh = mix(.5, bubbles(bp), near); fg = (vec2(bubbles(bp + vec2(.12, 0.0)), bubbles(bp + vec2(0.0, .12))) - bubbles(bp)) * near * 1.6; } cov *= mix(1.0, smoothstep(.22, .62, fh + .12), .75 * thin * near) * mix(1.0, .82, thin); }
	sl = sl * (1.0 - .7 * cov) + fg * cov; vec3 n = normalize(vec3(-sl.x, 1.0, -sl.y)); vec3 V = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz); float nv = dot(n, V); if (nv < .02) n = normalize(n + V * (.02 - nv));       // facets turned away are hidden behind their neighbours
	// light sent back by the water: absorption and scattering down to the bed and up again. The bed ray bends with the calm part of the slope only, or sand flashes through wakes as brown dashes
	vec3 kc = mix(k_in, k_c, ex) * (1.0 + gale * 1.5), dc = mix(mix(deep_in, inlet_in, smoothstep(4.0, 9.0, h)), deep_c, ex), su = mix(surf_in, surf_c, ex); if (p992_rain > .01) { float g = .6 * p992_rain; dc = mix(dc, vec3(.92, 1.05, 1.0) * dot(dc, vec3(.33)), g); su = mix(su, vec3(.95, 1.03, 1.0) * dot(su, vec3(.33)), g); }      // drops stir air and silt in: grey-green
	vec3 T = exp(-2.1 * kc * h) * (1.0 - smoothstep(.22, .75, churn)), bc = bed_c;
	if (max(T.g, T.b) > .02) { vec2 wb = w - .18 * h * clamp(sl, vec2(-.5), vec2(.5)); float patch = .5; if (px < 20.0) patch = mix(fbm(wb / 34.0) * .7 + fbm(wb / 7.0 + 3.0) * .3, .5, smoothstep(5.0, 20.0, px)); float caus = 1.0; bc = bed_c * mix(vec3(.16, .22, .17), vec3(1.0), mix(smoothstep(.46, .72, patch) * .75, 1.0, ex)) * mix(.55, 1.25, smoothstep(.3, .62, patch)) * mix(.8, 1.0, ex);        // seagrass on the floor of a sheltered bay
		if (h > .02 && h < 5.0 && px < .5) { float st = .16; vec2 qx = vec2(st, 0.0); float div = (slopes(wb + qx, 2.0, LEN.z).x - slopes(wb - qx, 2.0, LEN.z).x + slopes(wb + qx.yx, 2.0, LEN.z).y - slopes(wb - qx.yx, 2.0, LEN.z).y) * .7 * by + slopes(wb + qx, 3.0, LEN.w).x - slopes(wb - qx, 3.0, LEN.w).x + slopes(wb + qx.yx, 3.0, LEN.w).y - slopes(wb - qx.yx, 3.0, LEN.w).y;
			float foc = 1.0 + .25 * min(h, 2.5) * div / (2.0 * st) * shal; caus = mix(clamp(.92 / max(abs(foc), .3), .55, 2.6), 1.0, smoothstep(.12, .5, px)); }
		bc = .54 * bc / (1.0 - .48 * bc) * caus; }
	float air = clamp(f.y * .45 + f.x * .5 + churn * .4, 0.0, 1.0) * .8; vec3 body = mix(dc, su, max(smoothstep(3.4, .8, h) * silt, max(air, gale * .55))); body = mix(body, su * 1.9, .45 * smoothstep(.6, 2.4, crest) * shal); vec3 col = body * (1.0 - T) + bc * T;
	float isle = 0.0, film = 1.0, damp = 0.0;
#ifdef SOLVER
	isle = smoothstep(.012, .003, h) * step(.001, box); film = smoothstep(16.0, 1.0, max(dry, edge * .3 - 6.0)); damp = smoothstep(150.0, 20.0, max(dry, edge)); col = mix(col, mix(sand_c, sand_c * .42, damp), isle);
#endif
	float mss = mix(.0001, .0008 + .00012 * wind_ms, smoothstep(.01, .12, px)) + var, r = clamp(sqrt(sqrt(2.0 * mss)), .05, .6);                // close by, every ripple is drawn and the skin between them is a clear mirror
	// Mean Fresnel share of a rough sea (Bruneton, Neyret, Holzschuch 2010). Far away the eye sees mostly the facets that lean towards it: more of the water's own colour gets out than from a flat sheet.
	float sv = sqrt(mss * .5), nd = clamp(dot(n, V), .01, 1.0), fres = sea_fresnel(nd, sv); col *= 1.0 - (1.0 - isle) * fres; ALBEDO = mix(col, mix(vec3(.40, .47, .49), vec3(.78, .80, .81), smoothstep(.2, .9, cov)) * mix(.62, 1.08, smoothstep(.2, .7, fh)), cov);
	float spark = 0.0; vec3 ns = n; if (sun_to.y > .02 && px < 14.0) { vec3 hv = normalize(V + sun_to); vec2 ds = -hv.xz / max(hv.y, .05) - sl; spark = .88 * exp(-dot(ds, ds) / (5.0 * mss)) * smoothstep(14.0, 4.0, px) * (1.0 - cov);
		if (spark > .02) { vec2 fc = facet(w, exp2(ceil(log2(max(min(p1, p2), .06))))); vec2 s2 = sl + fc * sqrt(mss * .5 * spark); ns = normalize(vec3(-s2.x, 1.0, -s2.y)); r = clamp(sqrt(sqrt(2.0 * mss * (1.0 - spark))), .05, .6); } }
	ROUGHNESS = mix(mix(max(r, smoothstep(.15, .7, churn) * .28), mix(mix(.85, .42, damp), .05, film), isle), .95, cov); SPECULAR = mix(.355, .25, cov) * mix(1.0, mix(.35, 1.0, film), isle); METALLIC = 0.0;
	if (mirror_on > 0.0) { vec2 hv = normalize(V.xz + 1e-5); vec3 nm = normalize(n + vec3(hv.x, 0.0, hv.y) * sv * .8 * exp(-max(dot(n, V), 0.0) / sv));        // seen flat, the facets turned to the eye count most
		vec4 m = mirrored(nm, V, mss, w);
		// The engine weighs a reflection with the table for rough plaster and metal, which gives a far sea only 40 to 50 % of what the same formula as above says: that was the dark blue sheet.
		// The ratio of the two, fitted (within 10 % for roughness .3 to .55; Runtime/ocean/FLOW.md), goes into the light that is mirrored.
		float lift = (1.0 + (3.6 * r - 1.9 * r * r) * exp(-.35 * nd / (r * r))) * (spark > .02 ? fres / sea_fresnel(nd, .5 * r * r) : 1.0); lift = mix(1.0, lift, sea_lift); RADIANCE = vec4(m.rgb * mirror_gain * lift, m.a * mirror_on * (1.0 - cov) * (1.0 - isle)); }
	NORMAL = normalize((VIEW_MATRIX * vec4(mix(ns, vec3(0.0, 1.0, 0.0), isle * .9), 0.0)).xyz); BACKLIGHT = body * 1.5 * smoothstep(.4, 2.0, crest) * (1.0 - cov);
}
