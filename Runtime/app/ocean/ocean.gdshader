shader_type spatial;
render_mode cull_disabled;
// Sea surface: geometry from the wave textures, slopes per pixel, roughness from the slopes the pixel cannot show. Opaque on purpose: shallow water shows its
// bed through an analytic model, so the engine's screen-space reflections keep working. Colour model is the same as World/water_ocean_bpy.py.
render_mode specular_schlick_ggx;
uniform sampler2DArray disp : repeat_enable, filter_linear; uniform sampler2DArray slope : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D shore : repeat_disable, filter_linear; uniform sampler2D foam : repeat_disable, filter_linear; uniform sampler2D drift : repeat_disable, filter_linear; uniform sampler2D wake : repeat_disable, filter_linear; uniform sampler2D bed : repeat_disable, filter_linear;
uniform vec4 bed_rect; uniform bool has_shore = false; uniform bool has_exposure = false; uniform vec2 shore_corner; uniform vec2 wake_corner; uniform vec2 eye; uniform vec2 draw_origin; uniform float now; uniform float level; uniform float wind_ms; uniform float sea_depth = 8.0; uniform float shore_depth = 8.0;
uniform vec3 deep_c; uniform vec3 surf_c; uniform vec3 k_c; uniform vec3 bed_c; uniform vec3 sand_c; uniform float silt;
uniform vec3 deep_in; uniform vec3 inlet_in; uniform vec3 surf_in; uniform vec3 k_in; uniform vec2 bay = vec2(1.0); uniform bool shore_on = true;       // sheltered water: its own colour, share of the wave height it has
uniform bool wake_sim = true;            // false: boats keep straight courses, their waves come from ship_waves() everywhere and nothing is computed
uniform int boat_n = 0; uniform vec4 boat_a[8]; uniform vec4 boat_b[8];                                  // x, z, heading x, z; speed, half length, half beam, draught
global uniform float p992_rain;
uniform sampler2D mirror : repeat_disable, filter_linear_mipmap; uniform float mirror_on = 0.0; uniform float mirror_gain = 1.0; uniform mat3 mirror_view;
uniform sampler2D bay_flow : repeat_disable, filter_linear, hint_default_black; uniform vec2 flow_corner = vec2(0.0); uniform float flow_on = 0.0; // 512 m current; 0 skips every extra tap
const float SW = 512.0; const float WW = 256.0; const float FW = 512.0; const vec4 LEN = vec4(1021.0, 167.0, 39.7, 9.13); const vec4 CUT = vec4(80.0, 8.0, 2.0, .3);
varying vec2 rest; varying float cell; varying float crest; varying float vsim;

vec2 suv(vec2 w) { return (w - shore_corner) / SW; }
float in_box(vec2 u, float m) { vec2 e = min(u, 1.0 - u); return has_shore && shore_on ? smoothstep(0.0, m, min(e.x, e.y)) : 0.0; }
float bed_at(vec2 w) { return textureLod(bed, (w - bed_rect.xy) / bed_rect.zw, 0.0).r - level; }
float open_at(vec2 w) { return has_exposure && has_shore ? textureLod(bed, (w - bed_rect.xy) / bed_rect.zw, 0.0).g : 1.0; }
float bed_sim(vec2 w) { return max(bed_at(w), -1.25 * shore_depth); }
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 h22(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p) { float a = 0.0, w = .5; for (int i = 0; i < 4; i++) { a += w * vn(p); p = mat2(vec2(1.6, 1.2), vec2(-1.2, 1.6)) * p; w *= .5; } return a; }
float edges(vec2 p) { vec2 i = floor(p), f = fract(p); float a = 8.0, b = 8.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 g = vec2(float(x), float(y)); vec2 r = g + h22(i + g) - f; float d = dot(r, r); if (d < a) { b = a; a = d; } else if (d < b) b = d; } return sqrt(b) - sqrt(a); }
// threads and islands of foam: 0 on a thread, about 1 in the middle of a hole
float bubbles(vec2 p) { return .5 * vn(p * 2.3) + .3 * vn(p * 6.1 + 4.0) + .2 * vn(p * 15.0 + 8.0); }
float lace(vec2 p) { p += (vec2(fbm(p * .55), fbm(p * .55 + 7.7)) - .47) * 2.2; return .42 * smoothstep(0.0, .55, edges(p * .62)) + .36 * smoothstep(0.0, .5, edges(p * 1.9)) + (fbm(p * .28 + 3.0) - .47) * 1.3; }

void vertex() {
	cell = UV2.x; float n = UV2.y; vec2 idx = UV; vec2 at = floor(eye / (2.0 * cell)) * 2.0 * cell;                       // rings move in whole steps: vertices never slide through the waves
	vec2 a = abs(idx) / n; float mo = smoothstep(.72, .96, max(a.x, a.y)); vec2 even = floor(idx * .5 + .5) * 2.0; vec2 w = at + mix(idx, even, mo) * cell; rest = w; float c = cell * (1.0 + mo);
	vec3 d = vec3(0.0); vec2 u = suv(w); float sim = 0.0, h = 50.0, zb = -50.0, B = 0.0; vec4 s = vec4(0.0);
	if (has_shore) { zb = bed_at(w); s = textureLod(shore, u, 0.0); sim = in_box(u, .06) * (1.0 - smoothstep(.72 * shore_depth, shore_depth, -zb)); h = mix(max(-zb, 0.0), s.x, in_box(u, .06)); B = s.w * sim; }
	float shal = smoothstep(.12, 2.4, h);
	vec3 l = textureLod(disp, vec3(w / LEN.x, 0.0), 0.0).xyz; d += l * (1.0 - smoothstep(20.0, 60.0, c)) * (1.0 - sim) * smoothstep(.0, 3.0, h) * open_at(w); float ex = mix(bay.x, 1.0, open_at(w)), ec = mix(bay.y, 1.0, open_at(w));
	d += textureLod(disp, vec3(w / LEN.y, 1.0), 0.0).xyz * (1.0 - smoothstep(2.0, 6.0, c)) * shal * ex; d += textureLod(disp, vec3(w / LEN.z, 2.0), 0.0).xyz * (1.0 - smoothstep(.5, 1.5, c)) * shal * ec;
	if (sim > 0.0) d.y += (s.x > .004 ? max(s.x, .04 + .02 * c) + max(zb, -1.25 * shore_depth) : zb + .04 + .02 * c) * sim;
	vec2 q = (w - wake_corner) / WW; vec2 e = min(q, 1.0 - q); if (min(e.x, e.y) > 0.0 && c < 3.0) d.y += textureLod(wake, q, 0.0).x;
	if (B > .02 && c < 1.5) { vec4 dr = textureLod(drift, u, 0.0); vec2 p = w - dr.xy; float r = (1.0 - abs(vn(p / 1.5) * 2.0 - 1.0)) * .6 + vn(p / .6) * .4 - .4; d.y += B * min(h, 1.3) * .55 * r; }
	crest = d.y; vsim = sim; vec2 draw = w - draw_origin; VERTEX = vec3(draw.x, 0.0, draw.y) - (MODEL_MATRIX[3].xyz) * vec3(1.0, 0.0, 1.0) + d; NORMAL = vec3(0.0, 1.0, 0.0);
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
// The far scene after dark, looked up by direction (r: world)
vec3 far_scene(vec3 r) {
	vec3 c = mirror_view * r; float z = max(-c.z, .05); vec2 t = vec2(c.x, -c.y * 768.0 / 304.0) / z; return max(textureLod(mirror, clamp(t * .5 + .5, vec2(.002), vec2(.998)), 0.0).rgb, 0.0);
}
// Facets in one pixel. A time-varying cone made night columns grainy, so the taps stay put: one when the pixel is calm, five in a fixed smear when it is not.
vec3 mirrored(vec3 n, vec3 V, float var) {
	vec2 h = normalize(V.xz + 1e-5); vec2 base = -n.xz / max(n.y, .05); float sg = sqrt(var * .5 + 1e-5);
	if (var < .002) { vec3 m = normalize(vec3(-base.x, 1.0, -base.y)); float c = dot(m, V); if (c <= 0.0) return vec3(0.0); vec3 r = reflect(-V, m); r.y = abs(r.y); return far_scene(r) * (.02 + .98 * pow(1.0 - c, 5.0)); }
	vec3 sum = vec3(0.0); float all = 1e-4;
	for (int i = 0; i < 5; i++) {
		float q = (float(i) - 2.0) / 2.0, k = (float(i) - 2.0) * .35; vec2 sl = base - h * q * sg * 1.15 + vec2(-h.y, h.x) * k * sg * .35;
		vec3 m = normalize(vec3(-sl.x, 1.0, -sl.y)); float c = dot(m, V); if (c <= 0.0) continue; vec3 r = reflect(-V, m); r.y = abs(r.y); float f = .02 + .98 * pow(1.0 - c, 5.0), w = c / m.y; sum += far_scene(r) * f * w; all += w;
	}
	return sum / all;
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
	vec2 w = rest; vec2 u = suv(w); float box = in_box(u, .06), zb = -50.0, h = sea_depth, dry = 0.0, edge = 400.0; vec4 s = vec4(0.0); vec2 f = vec2(0.0); float px = max(length(dFdx(w)), length(dFdy(w)));
	if (has_shore) zb = bed_at(w); h = max(-zb, 0.0); if (box > 0.0) { s = texture(shore, u); h = mix(h, s.x + max(-1.25 * shore_depth - zb, 0.0), box); vec3 q = texture(foam, u).xyz; f = q.xy * box; vec2 j = (vec2(vn(w * .9), vn(w * .9 + 9.0)) - .5) * 1.2; vec2 e1 = vec2(1.3, .5) / SW, e2 = vec2(-.5, 1.3) / SW, uj = u + j / SW; dry = q.z; edge = .25 * (texture(foam, uj + e1).z + texture(foam, uj - e1).z + texture(foam, uj + e2).z + texture(foam, uj - e2).z); }
	if (has_shore && zb > 0.0 && (box < .02 || (s.x < .004 && edge > mix(90.0, 210.0, h21(FRAGCOORD.xy + fract(TIME) * 61.0))))) discard;                                       // dry land belongs to the terrain
	float shal = smoothstep(.12, 2.4, h), ex = open_at(w), keep = (1.0 - vsim) * ex, gust = clamp(.45 + 1.1 * fbm(w / 160.0 + now * .004), .4, 1.6);
	vec4 a = slopes(w, 0.0, LEN.x), b = slopes(w, 1.0, LEN.y), c = slopes(w, 2.0, LEN.z), e = slopes(w, 3.0, LEN.w), e2 = slopes(mat2(vec2(.9, .436), vec2(-.436, .9)) * w, 3.0, LEN.w * 1.618);
	vec2 e2r = mat2(vec2(.9, -.436), vec2(.436, .9)) * e2.xy; b *= vec4(vec2(mix(bay.x, 1.0, ex)), mix(bay.x * bay.x, 1.0, ex), ex); c *= vec4(vec2(mix(bay.y, 1.0, ex)), mix(bay.y * bay.y, 1.0, ex), 1.0); vec2 sl = a.xy * keep + b.xy * shal + c.xy * shal * mix(1.0, gust, .4) + (e.xy + e2r) * .72 * gust * max(shal, .25 * smoothstep(.01, .2, h));
	float var = max(a.z - dot(a.xy, a.xy), 0.0) * keep + max(b.z - dot(b.xy, b.xy), 0.0) * shal + max(c.z - dot(c.xy, c.xy), 0.0) * shal + (max(e.z - dot(e.xy, e.xy), 0.0) + max(e2.z - dot(e2.xy, e2.xy), 0.0)) * .52 * gust * gust * shal;
	if (vsim > 0.0) { vec2 t = vec2(1.0 / SW, 0.0); vec4 r = texture(shore, u + t), l = texture(shore, u - t), o = texture(shore, u + t.yx), v = texture(shore, u - t.yx); vec2 g = .5 * vec2(r.x + bed_sim(w + vec2(1, 0)) - l.x - bed_sim(w - vec2(1, 0)), o.x + bed_sim(w + vec2(0, 1)) - v.x - bed_sim(w - vec2(0, 1))); sl += clamp(g, -1.2, 1.2) * vsim; }
	vec2 q = (w - wake_corner) / WW; vec2 qe = min(q, 1.0 - q); float churn = 0.0, far = wake_sim ? smoothstep(.10, .02, min(qe.x, qe.y)) : 1.0;
	if (boat_n > 0 && far > 0.0) { vec4 g = ship_waves(w, px) * far; vec2 gs = g.xy * shal; float gl = length(gs); sl += gs * min(1.0, .32 / max(gl, 1e-4)); var += g.w + max(gl - .32, 0.0); churn = g.z; } // a steep wake slope was kicking the bed ray and the reflections onto the sand
	if (wake_sim && min(qe.x, qe.y) > .004) { vec2 t = vec2(1.0 / WW, 0.0); vec4 k = texture(wake, q); vec2 gs = .5 * vec2(texture(wake, q + t).x - texture(wake, q - t).x, texture(wake, q + t.yx).x - texture(wake, q - t.yx).x); float gl = length(gs); sl += gs * min(1.0, .40 / max(gl, 1e-4)); var += max(gl - .40, 0.0) * .5; churn = max(churn, k.z); }
	if (p992_rain > .01) { float near = smoothstep(.14, .02, px), mid = smoothstep(1.15, .06, px), skin = smoothstep(.35, 1.6, px); sl += (rain_rings(w, now) * near + rain_broad(w, now) * mid) * .45; sl *= mix(1.0, .72, p992_rain * skin); var += p992_rain * (.004 + .055 * skin); } // far water stays a rough skin; the swell is not flattened
	float flow_foam = 0.0;
	if (flow_on > .5) { vec2 fu = (w - flow_corner) / FW; vec2 fe = min(fu, 1.0 - fu); if (min(fe.x, fe.y) > .002) { vec4 fl = texture(bay_flow, fu); flow_foam = fl.z * mix(1.0, .62, smoothstep(.2, .8, p992_rain)); if (fl.w > .05) { vec2 e = vec2(1.0 / 256.0, 0.0); vec2 g = vec2(fl.w - texture(bay_flow, fu + e).w, fl.w - texture(bay_flow, fu + e.yx).w); vec2 dir = fl.xy / max(length(fl.xy), .05); float amp = smoothstep(1.1, .15, px) * fl.w; sl += (dir * .06 * sin(dot(w, dir) * 1.7 - now * 1.6) + g * .2 * sin(dot(w, vec2(-g.y, g.x)) * 2.4 - now * 2.1)) * amp; } } } // one tap in open water; two more only on the wall line, where ripples run along it
	// foam: whitecaps offshore, solver foam near the shore, churned water behind boats, the line along a wall
	float caps = max(max(a.w * keep, b.w), c.w * .7) * shal; float dens = max(max(max(f.x * 1.12, f.y * .74), max(caps * .75, churn * .8)), flow_foam); float cov = 0.0, fh = .5; vec2 fg = vec2(0.0);
	if (dens > .01) { vec4 dr = box > 0.0 ? texture(drift, u) : vec4(0.0); float ph = fract(now / 8.0), w1 = 1.0 - abs(2.0 * ph - 1.0); vec2 o1 = vec2(13.7, 7.3) * mod(floor(now / 8.0), 9.0), o2 = vec2(9.1, 17.3) * mod(floor(now / 8.0 + .5), 9.0) + 31.0; float blur = .17 + clamp(px * .35, 0.0, .8);
		cov = smoothstep(-.02 - blur * .3, blur, dens * 1.18 - lace(w - dr.xy + o1) - .16) * w1 + smoothstep(-.02 - blur * .3, blur, dens * 1.18 - lace(w - dr.zw + o2) - .16) * (1.0 - w1); cov = mix(cov, dens * dens * 1.1, smoothstep(.3, 1.8, px)) * smoothstep(.01, .1, dens); cov = clamp(cov, 0.0, 1.0);
		if (box > 0.0) { vec2 t = vec2(1.5 / SW, 0.0); vec4 gx = texture(drift, u + t) - texture(drift, u - t), gy = texture(drift, u + t.yx) - texture(drift, u - t.yx); vec2 g = max(abs(gx.xz) + abs(gx.yw), abs(gy.xz) + abs(gy.yw)) / 3.0; float torn = smoothstep(.7, 2.0, mix(g.y, g.x, w1));      // wound up in an eddy: a fresh pattern instead of hair
			if (torn > 0.0) { cov = mix(cov, smoothstep(-.02 - blur * .3, blur, dens * 1.18 - lace(w + 51.0) - .16), torn); dr *= 1.0 - torn; } }
		vec2 bp = w - (w1 > .5 ? dr.xy - o1 : dr.zw - o2); float near = smoothstep(1.2, .1, px); fh = mix(.5, bubbles(bp), near); fg = vec2(bubbles(bp + vec2(.12, 0.0)), bubbles(bp + vec2(0.0, .12))) - bubbles(bp); fg *= near * 1.6; float thin = 1.0 - smoothstep(.45, 1.05, dens); cov *= mix(1.0, smoothstep(.22, .62, fh + .12), .75 * thin * near) * mix(1.0, .82, thin); if (flow_foam > .32) cov = max(cov, smoothstep(.32, .6, flow_foam) * .5); } // the lace test hides a thin wall line; keep that line at half cover
	sl = sl * (1.0 - .7 * cov) + fg * cov; vec3 n = normalize(vec3(-sl.x, 1.0, -sl.y)); vec3 V = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz); float nv = dot(n, V); if (nv < .02) n = normalize(n + V * (.02 - nv));       // facets turned away are hidden behind their neighbours
	// light sent back by the water: absorption and scattering down to the bed and up again
	// the bed ray uses the slope the pixel can show, not the wake's spare slope, or the sand flashes through as brown dashes
	vec2 slb = clamp(sl, vec2(-.5), vec2(.5)); vec2 wb = w - .18 * h * slb; float patch = fbm(wb / 34.0) * .7 + fbm(wb / 7.0 + 3.0) * .3; vec3 bc = bed_c * mix(vec3(.16, .22, .17), vec3(1.0), mix(smoothstep(.46, .72, patch) * .75, 1.0, ex)) * mix(.55, 1.25, smoothstep(.3, .62, patch)) * mix(.55, 1.0, ex);/* seagrass on the floor of a sheltered bay */ float caus = 1.0;
	if (h > .02 && h < 9.0 && px < 1.2) { float st = .16; vec2 qx = vec2(st, 0.0); float div = 0.0; div += (slopes(wb + qx, 2.0, LEN.z).x - slopes(wb - qx, 2.0, LEN.z).x + slopes(wb + qx.yx, 2.0, LEN.z).y - slopes(wb - qx.yx, 2.0, LEN.z).y) * .7; div += slopes(wb + qx, 3.0, LEN.w).x - slopes(wb - qx, 3.0, LEN.w).x + slopes(wb + qx.yx, 3.0, LEN.w).y - slopes(wb - qx.yx, 3.0, LEN.w).y;
		float foc = 1.0 + .25 * min(h, 2.5) * div / (2.0 * st) * shal; caus = mix(clamp(.92 / max(abs(foc), .3), .55, 2.6), 1.0, smoothstep(.25, 1.2, px)); }
	bc = .54 * bc / (1.0 - .48 * bc) * caus; vec3 kc = mix(k_in, k_c, ex), dc = mix(mix(deep_in, inlet_in, smoothstep(4.0, 9.0, h)), deep_c, ex), su = mix(surf_in, surf_c, ex), T = exp(-2.1 * kc * h); float air = clamp(f.y * .45 + f.x * .5 + churn * .4, 0.0, 1.0) * .8; vec3 body = mix(dc, su, max(smoothstep(3.4, .8, h) * silt, air)); body = mix(body, su * 1.9, .45 * smoothstep(.6, 2.4, crest) * shal); float murk = smoothstep(.22, .75, churn); T *= 1.0 - murk; body = mix(body, vec3(.048, .058, .054), murk * .65); vec3 col = body * (1.0 - T) + bc * T; // churned water hides the sand and reads green-grey
	float isle = smoothstep(.012, .003, h) * step(.001, box), film = smoothstep(16.0, 1.0, max(dry, edge * .3 - 6.0)), damp = smoothstep(150.0, 20.0, max(dry, edge)); vec3 sand = mix(sand_c, sand_c * .42, damp); col = mix(col, sand, isle);
	if (p992_rain > .05) col = mix(col, col * vec3(1.15, 1.28, 1.32) + vec3(.055, .072, .070), smoothstep(.05, .6, p992_rain)); // the body stays readable in rain; the sky reflection is what goes dark
	float fres = (.02 + .98 * pow(1.0 - clamp(dot(n, V), .05, 1.0), 5.0)) * mix(1.0, .78, smoothstep(.05, .6, p992_rain)); col *= 1.0 - (1.0 - isle) * fres; ALBEDO = mix(col, mix(vec3(.40, .47, .49), vec3(.78, .80, .81), smoothstep(.2, .9, cov)) * mix(.62, 1.08, smoothstep(.2, .7, fh)), cov);
	float mss = .0008 + .00012 * wind_ms + var; float r = clamp(sqrt(sqrt(2.0 * mss)), .05, .6); ROUGHNESS = mix(mix(r, mix(mix(.85, .42, damp), .05, film), isle), .95, cov);
	float calm = (1.0 - smoothstep(.0015, .012, var)) * (1.0 - step(.02, p992_rain)); ROUGHNESS = mix(ROUGHNESS, min(ROUGHNESS, .033), calm * (1.0 - isle) * (1.0 - cov)); // calm day: the bridge on screen stays sharp
	ROUGHNESS = max(ROUGHNESS, smoothstep(.15, .7, churn) * .28); if (p992_rain > .01) ROUGHNESS = clamp(ROUGHNESS + smoothstep(.25, 1.4, px) * p992_rain * .48, 0.0, .86);
	float rain_dim = mix(1.0, .68, smoothstep(.04, .55, p992_rain)); SPECULAR = mix(.355, .25, cov) * mix(1.0, mix(.35, 1.0, film), isle) * rain_dim; METALLIC = 0.0;
	if (mirror_on > 0.0) { SPECULAR *= 1.0 - mirror_on; EMISSION = mirrored(n, V, var) * mirror_gain * mirror_on * (1.0 - cov) * (1.0 - isle) * mix(1.0, .52, p992_rain); }
	NORMAL = normalize((VIEW_MATRIX * vec4(mix(n, vec3(0.0, 1.0, 0.0), isle * .9), 0.0)).xyz); BACKLIGHT = body * 1.5 * smoothstep(.4, 2.0, crest) * (1.0 - cov);
}
