#include common
render_mode diffuse_burley;
// Parking decks: one quad for all storeys of a wall. The storey behind it is worked out along the view ray: floor, ribbed ceiling, columns, two rows of cars, lamps, daylight from the far side.
// UV metres along the wall, metres above the lowest deck floor. UV2 wall length, storey height. COLOR concrete or screen, a = age.
// CUSTOM0: seed 0..999, kind, sill above the floor, bay width. Kinds: 0 solid rail, 1 steel cables, 2 upright fins, 3 perforated sheet, 4 breeze blocks, 5 louvres, 7 the way in, 8 lit face (COLOR is what shines, sill = nits by day / 100, bay = nits by night / 100).
varying vec3 geo_n;
varying flat vec4 cu;
varying vec3 hit;        // the point the ray ends at: along, above the floor, inwards
varying vec3 hit_n;      // its normal in the same axes
varying vec2 part;       // x: share of the light that belongs to the screen or the concrete in front, y: how much of the sun the screen lets in
varying vec3 bare;       // colour of that point in full light, times its share of the pixel
void vertex() { geo_n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); cu = CUSTOM0; }
const float ZL = 9.0;    // lamps hang over the lane between the two rows
const float ZB = 18.0;   // far side
// Way to go sideways from m (metres from the middle of a pier) until the side of the next one, r = half its width
float side_way(float m, float dir, float bay, float r) { float a = m * dir; return a < -r ? -r - a : bay - r - a; }
float band(float x, float w, float a) { return 1.0 - smoothstep(w - a, w + a, abs(x)); }
// Convex body: planes given as normal and distance. Narrows [t0, t1]; n is the plane the ray comes in through.
void cut(vec3 o, vec3 d, vec3 m, float h, inout float t0, inout float t1, inout vec3 n) {
	float a = dot(m, d), b = h - dot(m, o);
	if (abs(a) < 1e-5) { if (b < 0.0) t1 = -1.0; return; }
	float t = b / a;
	if (a < 0.0) { if (t > t0) { t0 = t; n = m; } } else t1 = min(t1, t);
}
// A parked car in its own box: x across, z from the end that points out of the house. Returns the distance or -1.
float car(vec3 o, vec3 d, float s, float tmax, out vec3 n, out vec3 c) {
	n = vec3(0.0, 0.0, -1.0); c = vec3(0.0);
	float tall = s < 0.42 ? 1.0 : 0.0, van = step(0.94, s), len = 4.45 + 0.4 * tall, belt = 0.86 + 0.16 * tall, roof = 1.42 + 0.30 * tall + 0.25 * van, r = fract(s * 37.7);
	bool nose = fract(s * 91.3) < 0.24;                     // most drive in forwards: the tail looks out
	float t0 = 0.0, t1 = tmax; vec3 m = n;
	cut(o, d, vec3(0.995, 0.10, 0.0), 0.95, t0, t1, m); cut(o, d, vec3(-0.995, 0.10, 0.0), 0.95, t0, t1, m);
	cut(o, d, vec3(0.0, 0.10, -0.995), 0.06, t0, t1, m); cut(o, d, vec3(0.0, 0.1, 0.995), len, t0, t1, m);
	cut(o, d, vec3(0.0, -1.0, 0.0), -0.24, t0, t1, m); cut(o, d, vec3(0.0, 0.985, nose ? -0.17 : -0.06), belt * 0.985 - (nose ? 0.10 : 0.02), t0, t1, m);
	cut(o, d, vec3(0.83, 0.0, -0.557), 0.66, t0, t1, m); cut(o, d, vec3(-0.83, 0.0, -0.557), 0.66, t0, t1, m);
	float a = t0 < t1 ? t0 : 1e6; vec3 na = m;
	float zf = nose ? 1.25 : mix(0.75, 0.18, max(tall, van)), rake = nose ? 0.80 : mix(0.62, 0.24, max(tall, van));
	t0 = 0.0; t1 = tmax; m = vec3(0.0, 0.0, -1.0);
	cut(o, d, vec3(0.95, 0.31, 0.0), 1.10 + 0.05 * tall, t0, t1, m); cut(o, d, vec3(-0.95, 0.31, 0.0), 1.10 + 0.05 * tall, t0, t1, m);
	vec3 w = normalize(vec3(0.0, rake, -1.0)); cut(o, d, w, dot(w, vec3(0.0, belt, zf)), t0, t1, m);
	cut(o, d, normalize(vec3(0.0, 0.8, 1.0)), (belt * 0.8 + len - 0.7) / 1.281, t0, t1, m);
	cut(o, d, vec3(0.0, 1.0, 0.0), roof, t0, t1, m); cut(o, d, vec3(0.0, -1.0, 0.0), -belt + 0.05, t0, t1, m);
	float b = t0 < t1 ? t0 : 1e6;
	float t = min(a, b); if (t > 1e5) return -1.0;
	vec3 h = o + d * t;
	vec3 paint = r < 0.27 ? vec3(0.62) : r < 0.46 ? vec3(0.018) : r < 0.62 ? vec3(0.33, 0.34, 0.35) : r < 0.78 ? vec3(0.11, 0.115, 0.12) : r < 0.86 ? vec3(0.26, 0.018, 0.016) : r < 0.94 ? vec3(0.020, 0.05, 0.14) : vec3(0.22, 0.19, 0.14);
	if (b < a) {                                            // cabin: glass between thin pillars, painted roof
		n = m; float edge = 0.80 + 0.05 * tall - (h.y - belt) * 0.33, pillar = step(edge - 0.10, abs(h.x)) + step(roof - 0.09, h.y) + step(h.y, belt + 0.03);
		c = m.y > 0.9 || pillar > 0.5 ? paint : vec3(0.022, 0.027, 0.030);
	} else {
		n = na; c = paint;
		if (h.z < 0.75) {
			float ax = abs(h.x);
			if (h.y < 0.40) c = mix(paint, vec3(0.03), 0.8);
			if (ax < 0.27 && h.y > (nose ? 0.36 : 0.55) && h.y < (nose ? 0.48 : 0.68)) c = vec3(0.55, 0.56, 0.54);
			if (ax > 0.50 && h.y > belt - 0.29 && h.y < belt - 0.09) c = nose ? vec3(0.42, 0.44, 0.45) : vec3(0.24, 0.010, 0.012);
			if (nose && ax < 0.44 && h.y > belt - 0.30 && h.y < belt - 0.14) c = vec3(0.02);
		}
	}
	return t;
}
// Where the ray meets the side of a fin or a blade: x in fin spacings, s spacings crossed over the depth, k thickness. xy: front edge, side; z how deep
vec3 fins(float x, float s, float k, float a) {
	float f = fract(x), g = s > 0.0 ? 1.0 - f : f - k, e = clamp(abs(s), 0.0, 40.0);
	float front = 1.0 - smoothstep(k - a, k + a, f) * (1.0 - smoothstep(1.0 - a, 1.0, f) * 0.5), side = smoothstep(-a, a, e - g);
	float far = smoothstep(0.25, 0.7, a);
	return vec3(mix(front, k, far), mix(side, clamp(e, 0.0, 1.0), far), mix(clamp(g / max(e, 1e-3), 0.0, 1.0), 0.5, far));
}
float block(vec2 q, float s, float a) {      // breeze block, 1 = open. Four hollow patterns, one per house
	vec2 f = abs(fract(q) - 0.5); float d;
	if (s < 0.3) d = max(abs(length(f) - 0.36), 0.0) - 0.050;
	else if (s < 0.55) d = min(abs(f.x + f.y - 0.44) * 0.707, max(f.x, f.y) < 0.12 ? 0.0 : 1.0) - 0.05;
	else if (s < 0.8) d = min(f.x, f.y) - 0.045;
	else d = abs(max(f.x, f.y) - 0.27) - 0.045;
	d = min(d, 0.5 - max(f.x, f.y) - 0.055);
	return smoothstep(-a * 0.7, a * 0.7, d);
}
void fragment() {
	vec3 n = geo_n, v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz), T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, max(-dot(v, n), 0.045));
	float ppm = max(length(fwidth(UV)), 1e-4), seed = floor(cu.x + 0.5), night = smoothstep(0.05, 0.6, p992_night);
	int kind = int(cu.y + 0.5);
	hit = vec3(0.0); hit_n = vec3(0.0, 0.0, -1.0); part = vec2(1.0, 0.0); bare = vec3(0.0);
	SPECULAR = 0.2; ROUGHNESS = 0.8; METALLIC = 0.0; EMISSION = vec3(0.0);
	if (kind == 8) { ALBEDO = COLOR.rgb * 0.6; EMISSION = COLOR.rgb * 100.0 * mix(cu.z, cu.w, night); }
	else {
	float L = UV2.x, fh = UV2.y, sill = cu.z, bay = max(cu.w, 1.0), H = fh - 0.32, head = fh - 0.72;
	bool way = kind == 7, screen = kind >= 2 && kind <= 5;
	float s1 = hash(vec2(seed, 3.0)), s2 = hash(vec2(seed, 7.0)), s3 = hash(vec2(seed, 11.0));
	vec3 paint = COLOR.rgb, grey = screen ? vec3(0.36, 0.35, 0.33) : COLOR.rgb;
	// ---- the screen in front
	float cover = 0.0, open_ = 1.0; vec3 fc = paint, fn = n; vec2 p = UV;
	if (kind == 2) {
		float sp = 0.30 + 0.14 * s1; vec3 q = fins(UV.x / sp, d.x / d.z * 0.24 / sp, 0.055 / sp, clamp(ppm / sp, 0.004, 1.0));
		float id = floor(UV.x / sp + (d.x > 0.0 ? 1.0 : 0.0) * (1.0 - q.x)), group = floor(UV.x / 4.8);
		if (s3 > 0.6) fc = mix(paint, vec3(0.20, 0.19, 0.18), step(0.62, hash(vec2(id, seed))) * (1.0 - smoothstep(0.3, 0.9, ppm / sp)));
		else fc *= 0.94 + 0.10 * hash(vec2(group, seed));
		cover = max(q.x, q.y); fc *= mix(1.0, mix(0.86, 0.34, q.z), 1.0 - q.x); fn = normalize(mix(n * 0.35 - T * sign(d.x), n, q.x)); open_ = 0.42;
	} else if (kind == 5) {
		float sp = 0.26; vec3 q = fins(UV.y / sp, (d.y / d.z + 0.55) * 0.14 / sp, 0.05, clamp(ppm / sp, 0.004, 1.0));
		cover = max(q.x, q.y); fc *= mix(1.0, mix(0.80, 0.36, q.z), 1.0 - q.x); fn = normalize(n + vec3(0.0, 0.35, 0.0)); open_ = 0.25;
		float post = band(mod(UV.x + 1.2, 2.4) - 1.2, 0.03, ppm); cover = max(cover, post);
	} else if (kind == 3) {
		vec2 g = UV / 0.115; float a = clamp(ppm / 0.115, 0.004, 1.0); vec2 id = floor(g);
		float wave = 0.5 + 0.5 * sin(UV.x * (0.22 + 0.25 * s1) + 2.2 * sin(UV.y * 0.31 + seed) + 1.4 * sin(UV.x * 0.09)), r = mix(0.20, 0.44, wave);
		float hole = mix(1.0 - smoothstep(r - a * 0.7, r + a * 0.7, length(fract(g + vec2(0.5 * mod(id.y, 2.0), 0.0)) - 0.5)), 3.1416 * r * r, smoothstep(0.35, 0.9, a));
		vec2 sheet = vec2(1.45, fh * 0.5), e = (0.5 - abs(fract(UV / sheet) - 0.5)) * sheet; float joint = 1.0 - smoothstep(0.006, 0.006 + ppm, min(e.x, e.y));
		hole *= smoothstep(0.03, 0.05 + ppm, min(e.x, e.y)); fc *= 0.90 + 0.12 * hash(floor(UV / sheet) + seed); fc *= 1.0 - 0.6 * joint * min(1.0, 0.012 / ppm);
		cover = 1.0 - hole; open_ = 0.30; fn = normalize(n + T * (hash(floor(UV / sheet) + 3.0) - 0.5) * 0.035);
	} else if (kind == 4) {
		float a = clamp(ppm / 0.40, 0.003, 1.0), lost = smoothstep(0.35, 0.9, a); vec2 q = UV / 0.40, back = q + d.xy / d.z * 0.16 / 0.40;
		float o0 = block(q, s1, a), o1 = block(back, s1, a), side = o0 * (1.0 - o1);
		cover = mix(1.0 - o0 * o1, 0.72, lost); fc *= mix(1.0, 0.46, side * (1.0 - lost)); open_ = 0.22;
		vec2 b = fract(q); fc *= 1.0 - 0.25 * (1.0 - smoothstep(0.0, 0.03 + a, min(min(b.x, 1.0 - b.x), min(b.y, 1.0 - b.y)))) * (1.0 - lost);
	}
	if (screen) p = UV + d.xy / d.z * 0.40;
	// ---- slab, rail and piers
	float fl = floor(p.y / fh), y = p.y - fl * fh, px = mod(p.x + bay * 0.5, bay) - bay * 0.5, wet = texture(noise_t, vec2(p.x / 6.0, p.y / 19.0) + seed * 0.13).a, spot = texture(noise_t, p / 3.7 + seed * 0.29).g;
	float solid = way ? 0.0 : max(max(1.0 - smoothstep(sill - ppm, sill + ppm, y), smoothstep(head - ppm, head + ppm, y)), band(px, 0.28, ppm));
	vec3 k = grey * mix(0.90, 1.04, spot) * mix(vec3(1.0), vec3(0.60, 0.575, 0.53), clamp(COLOR.a * smoothstep(0.5, 0.95, wet) * (0.35 + 0.65 * smoothstep(sill - 1.0, sill, y)), 0.0, 0.85));
	k *= 1.0 - 0.30 * smoothstep(0.03, 0.0, abs(y - head - 0.02)) * (1.0 - smoothstep(0.03, 0.1, ppm));
	if (screen) k *= 0.42;
	if (kind == 1 && y > sill && y < 1.12) {
		float w = abs(fract((y - sill) / 0.115) - 0.5) * 0.115 - 0.0525, line = clamp(0.009 / max(ppm, 0.004), 0.0, 1.0) * smoothstep(ppm + 0.002, 0.0, abs(w));
		line = mix(line, 0.08, smoothstep(0.05, 0.12, ppm)); float post = band(mod(px + bay, bay / 3.0) - bay / 6.0, 0.025, ppm) * min(1.0, 0.05 / ppm);
		float w2 = max(line, post) * (1.0 - solid); k = mix(k, vec3(0.42, 0.43, 0.43), w2 / max(w2 + solid, 1e-3)); solid = max(solid, w2);
	}
	// ---- the storey behind it
	vec3 c = vec3(0.02), hn = vec3(0.0, 0.0, -1.0), h = vec3(p.x, y, 0.0), shine = vec3(0.0); float sky = 0.0;
	if ((1.0 - cover) * (1.0 - solid) > 0.004) {
		vec3 o = vec3(p.x, clamp(y, 0.0, H), 0.0);
		float level = seed + fl * 17.0, D = way ? 26.0 : ZB, through = step(0.35, s2);
		float ty = (d.y > 0.0 ? H - o.y : -o.y) / (abs(d.y) > 1e-4 ? d.y : 1e-4), tz = D / d.z, tx = (d.x > 0.0 ? L - o.x : -o.x) / (abs(d.x) > 1e-4 ? d.x : 1e-4);
		float t = min(min(ty, tz), tx); h = o + d * t;
		vec3 raw = vec3(0.40, 0.39, 0.365); float dirt = texture(noise_t, h.xz / 7.3 + seed * 0.17).g;
		vec2 fwh = vec2(ppm) * (1.0 + h.z * 0.06);
		if (t >= ty - 1e-4) {
			if (d.y > 0.0) {                                   // double-T slabs: ribs run away from the front, one beam over the lane edge
				float rib = band(mod(h.x, 1.45) - 0.72, 0.09, fwh.x + 0.02), beam = band(h.z - 5.7, 0.22, 0.05) + band(h.z - 12.4, 0.22, 0.05);
				c = raw * 1.12 * (1.0 - 0.38 * rib) * (1.0 - 0.45 * clamp(beam, 0.0, 1.0)); hn = vec3(0.0, -1.0, 0.0);
				vec2 q = vec2(mod(h.x, 5.2) - 2.6, h.z - ZL); float lamp = band(q.x, 0.62, 0.03) * band(q.y, 0.09, 0.03) * step(0.10, hash(vec2(floor(h.x / 5.2), level)));
				shine += vec3(lamp * 900.0);
			} else {
				hn = vec3(0.0, 1.0, 0.0); float row = h.z < 5.6 ? 1.0 : h.z > 12.4 ? 1.0 : 0.0;
				c = raw * mix(0.62, 0.92, dirt) * mix(0.78, 1.0, row); float bx = mod(h.x + 1.3, 2.6) - 1.3;
				if (!way) c = mix(c, vec3(0.66), 0.75 * row * band(bx, 0.05, fwh.x * 2.0 + 0.004) * step(0.35, h.z));
				c *= 1.0 - 0.45 * row * band(mod(h.x, 2.6) - 1.3, 0.35, 0.25) * band(mod(h.z, 12.0) - 3.2, 1.4, 1.0) * dirt;
				if (way) { float ar = band(mod(h.x, L) - L * 0.25, max(0.07, 0.55 * clamp((h.z - 5.4) / 0.9, 0.0, 1.0) * step(h.z, 6.3)), 0.02) * step(3.0, h.z) * step(h.z, 6.3); c = mix(c * 0.8, vec3(0.66), ar * 0.8); c = mix(c, vec3(0.55, 0.36, 0.03), band(h.x - L * 0.5, 0.06, 0.02) * step(1.0, h.z)); }
			}
		} else {                                              // far side or end of the storey: a rail, and daylight above it
			bool end = t >= tx - 1e-4; float wx = end ? h.z : h.x; hn = end ? vec3(-sign(d.x), 0.0, 0.0) : vec3(0.0, 0.0, -1.0);
			c = raw * mix(0.75, 1.0, dirt);
			if (!way && through > 0.5 && !end && h.y > 1.05 && h.y < H - 0.35 && abs(mod(wx + 3.0, 6.0) - 3.0) > 0.3) sky = 1.0;
			if (way) c = mix(vec3(0.60, 0.59, 0.56) * mix(0.8, 1.0, dirt), vec3(0.50, 0.33, 0.03), step(h.y, 1.0) * step(0.5, fract((h.z + h.y) * 0.8)) * float(end));
		}
		// front edge of slab and piers, 30 cm thick
		vec3 e = o + d * (0.30 / d.z);
		if (!way) {
			float gap = side_way(px, d.x > 0.0 ? 1.0 : -1.0, bay, 0.28) / max(abs(d.x), 1e-4);
			if (e.y < sill && o.y >= sill) { t = (sill - o.y) / d.y; h = o + d * t; c = grey * 0.95; hn = vec3(0.0, 1.0, 0.0); sky = 0.0; shine = vec3(0.0); }
			else if (gap < 0.30 / d.z && gap < t) { t = max(gap, 0.0); h = o + d * t; c = grey * 0.9; hn = vec3(-sign(d.x), 0.0, 0.0); sky = 0.0; shine = vec3(0.0); }
			else if (e.y > head && o.y <= head && e.y < H) { t = (head - o.y) / d.y; h = o + d * t; c = grey * 0.8; hn = vec3(0.0, -1.0, 0.0); sky = 0.0; shine = vec3(0.0); }
		}
		if (t > 0.301 / d.z) {
			for (int i = 0; i < 2; i++) {                      // columns beside the lane
				float zc = i == 0 ? 5.7 : 12.4, tc = (zc - 0.28) / d.z; if (tc >= t) break;
				float x0 = o.x + d.x * tc, m0 = mod(x0 + bay * 0.5, bay) - bay * 0.5, go = side_way(m0, d.x > 0.0 ? 1.0 : -1.0, bay, 0.28) / max(abs(d.x), 1e-4);
				if (abs(m0) < 0.28) { t = tc; hn = vec3(0.0, 0.0, -1.0); }
				else if (go < 0.56 / d.z && tc + go < t) { t = tc + go; hn = vec3(-sign(d.x), 0.0, 0.0); }
				else continue;
				h = o + d * t; c = mix(raw * 1.05, vec3(0.52, 0.35, 0.03), step(h.y, 0.9) * step(0.5, s3)); sky = 0.0; shine = vec3(0.0);
			}
			if (ppm < 0.22) for (int r = way ? 1 : 0; r < 2; r++) {   // two rows of cars; the ray crosses at most three bays of each
				float z0 = r == 0 ? 0.62 : 13.0, ta = max(z0 / d.z, 0.0), tb = min(t, (z0 + 5.0) / d.z); if (ta >= tb) continue;
				float st = d.x >= 0.0 ? 1.0 : -1.0, cell = floor((o.x + d.x * ta) / 2.6), last = floor((o.x + d.x * tb) / 2.6);
				for (int i = 0; i < 3; i++) {
					float s = hash(vec2(cell + float(r) * 71.0, level));
					if (s > 0.24 && (cell + 0.5) * 2.6 > 1.2 && (cell + 0.5) * 2.6 < L - 1.2) {
						vec3 cn; vec3 cc; float q = fract(s * 13.1), tt = car(vec3(o.x + d.x * ta - (cell + 0.5) * 2.6 - (q - 0.5) * 0.3, o.y + d.y * ta, o.z + d.z * ta - z0 - q * 0.35), d, q, tb - ta, cn, cc);
						if (tt >= 0.0 && ta + tt < t) { t = ta + tt; h = o + d * t; c = cc; hn = cn; sky = 0.0; shine = vec3(0.0); break; }
					}
					if (cell == last) break;
					cell += st;
				}
			}
		}
		// daylight that gets this deep, and the light of the lamps
		float near = 1.0 / (1.0 + h.z * h.z * 0.085), rear = through * 0.45 / (1.0 + (D - h.z) * (D - h.z) * 0.085);
		float up = hn.y > 0.5 ? 0.85 : hn.y < -0.5 ? 0.62 : hn.z < -0.5 ? 1.0 : 0.6;
		float foot = hn.y > 0.5 && h.z < 5.6 && !way ? 0.55 : 1.0;    // the floor between parked cars is dark
		vec3 q = vec3((mod(h.x, 5.2) - 2.6) * 0.75, H - h.y, h.z - ZL); float lit = (0.35 + 0.65 * abs(dot(normalize(q * vec3(-1.0, 1.0, -1.0)), hn))) * 9.0 / (2.6 + dot(q, q) * 0.55) + 0.16;
		vec3 lamp = s1 < 0.62 ? vec3(0.95, 1.0, 0.96) : s1 < 0.85 ? vec3(1.0, 0.80, 0.55) : vec3(0.86, 1.0, 0.78);
		c *= foot; bare = c;
		EMISSION = (c * lit * 24.0 * (1.0 - sky) + shine) * lamp * mix(0.6, 1.0, night);
		c = mix(c * (near * 0.70 * up + rear + 0.045), vec3(0.80, 0.86, 0.90) * (1.0 - night * 0.6), sky);
	}
	// ---- together
	float a = cover + (1.0 - cover) * solid, inner = 1.0 - a;
	vec3 fr = fc * cover + k * (1.0 - cover) * solid;
	ALBEDO = fr + c * inner; EMISSION *= inner;
	part = vec2(dot(fr, vec3(0.333)) / max(dot(ALBEDO, vec3(0.333)), 1e-4), screen ? open_ : 1.0);
	bare *= inner; hit = h; hit_n = hn * (1.0 - sky);
	ROUGHNESS = kind == 2 || kind == 3 || kind == 5 ? 0.42 : 0.82; SPECULAR = 0.35 * a;
	NORMAL = normalize((VIEW_MATRIX * vec4(mix(n, fn, cover), 0.0)).xyz);
	}
	EMISSION = any(isnan(EMISSION)) ? vec3(0.0) : clamp(EMISSION, vec3(0.0), vec3(1500.0));
}
// The sun reaches as far in as the opening lets it: the ray from the point inside back to the sun has to leave between rail and slab and beside the piers.
void light() {
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, bd, bs; float sun = LIGHT_IS_DIRECTIONAL ? 1.0 : 0.0;
	street_terms(part.x, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, sun, up, ROUGHNESS, 0.5, bd, bs);
	if (part.x < 0.995) {
		vec3 W = normalize((INV_VIEW_MATRIX * vec4(LIGHT, 0.0)).xyz), T = normalize(cross(vec3(0.0, 1.0, 0.0), geo_n)), S = vec3(dot(W, T), W.y, -dot(W, geo_n));
		float in_ = 0.25 * (1.0 - sun);
		if (sun > 0.5 && S.z < -0.02) {
			float t = hit.z / -S.z, w = 0.03 + 0.012 * t, head = UV2.y - 0.72; vec2 g = hit.xy + S.xy * t;
			float bay = max(cu.w, 1.0), sill = cu.y > 6.5 ? 0.0 : cu.z;
			in_ = smoothstep(sill - w, sill + w, g.y + step(hit.z, 0.01)) * (1.0 - smoothstep(head - w, head + w, g.y));
			if (cu.y < 6.5) in_ *= smoothstep(0.28 - w, 0.28 + w, abs(mod(g.x + bay * 0.5, bay) - bay * 0.5));
		}
		bd += bare / max(ALBEDO, vec3(0.002)) * part.y * in_ * max(dot(hit_n, S), 0.0) * ATTENUATION * LIGHT_COLOR / PI;      // ALBEDO carries the shade in there, the sun does not
	}
	DIFFUSE_LIGHT += bd; SPECULAR_LIGHT += bs;
}
