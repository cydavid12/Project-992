// Rooms behind glass. No texture and no geometry: the view ray is followed into a box with a stepped back wall, so rooms differ in depth.
// Furniture and curtains are random by one number per window; who has light is lamps() below: rooms of homes, whole floors of offices.
#ifndef P992_LOD
#define P992_LOD 0
#endif
// LAMPS (this block is the same text in every window shader; Runtime/worldgen/tools/lamps_sync.py copies it from roomfn.inc)
// Who has light at this hour, how much and of what colour. at: middle of the window in the city, metres, y = floor of the room. Smooth functions of the place and no table, so the near pane and
// the far wall find the same rooms without knowing of each other, a window never flickers between two answers, and lamps go out one after another while share falls.
// Colours are light, brightness 1. The night picture is balanced to 3900 K: (1.0, 0.62, 0.32) is really 4000 K and came out cold white.
// share: windows with light now. blur 0..1: a pixel holds many windows, then the mean is returned. Result: rgb tint * strength, a = 1 for a television
const vec3 K2700 = vec3(1.95, 0.77, 0.19), K3000 = vec3(1.82, 0.83, 0.27), K3500 = vec3(1.62, 0.875, 0.405), K4200 = vec3(1.42, 0.92, 0.61);
float lamp_tri(float x) { return abs(fract(x) - 0.5) * 2.0; }
vec4 lamps(vec3 at, bool office, float share, float blur) {
	if (share <= 0.001) return vec4(0.0);
	if (office) {      // a floor goes dark as one, tenants are 20 to 40 m wide; a few lamps stay on late, single rooms are empty
		float storey_ = lamp_tri(at.y * 0.4391 + 0.8 * sin(at.y * 0.93 + at.x * 0.004 + at.z * 0.003) + at.x * 0.0011), te = lamp_tri(at.y * 0.7177 + at.x * 0.0231 + at.z * 0.0217 + 0.35 * sin(at.x * 0.11 + at.z * 0.13 + at.y * 1.9));
		float on = smoothstep(0.0, 0.05, share * 1.05 - storey_) * smoothstep(0.0, 0.05, 0.90 - te), late = smoothstep(0.0, 0.05, share * 0.34 - lamp_tri(te * 0.5 + storey_ * 1.7 + 0.31));
		float room = lamp_tri(at.x * 0.1571 + at.z * 0.1693 + at.y * 0.611 + 0.6 * sin(at.x * 0.47 - at.z * 0.39 + at.y)); on = max(on * mix(0.12, 1.0, smoothstep(0.08, 0.13, room)) * mix(0.75, 1.15, room), late * 0.5);
		return vec4(mix(K3500, K4200, lamp_tri(storey_ * 2.3 + te * 0.4)) * mix(on * mix(0.8, 1.5, te), share * 0.9, blur), 0.0);
	}
	float full = 0.5 + 0.5 * sin(at.x * 0.043 + 1.7 * sin(at.z * 0.031) + at.y * 0.05), want = share * (0.66 + 0.76 * full);      // a fuller or an emptier house
	float p = at.y * 0.7391 + at.x * 0.0473 + at.z * 0.0531 + 0.55 * sin(at.x * 0.53 + at.y * 2.17 + at.z * 0.41) + 0.45 * sin(at.y * 1.31 - at.x * 0.37 + at.z * 0.62);
	float q = at.y * 0.4177 - at.x * 0.1733 + at.z * 0.1931 + 0.7 * sin(at.x * 0.31 - at.y * 1.77 + at.z * 0.29), l = lamp_tri(q), t = lamp_tri(q * 1.37 + p * 0.71 + 0.2);
	float on = smoothstep(0.0, 0.05, want - lamp_tri(p)), tv = smoothstep(0.93, 0.95, t) * (1.0 - blur);
	vec3 c = mix(mix(K2700, K3000, t * 1.3), K4200, smoothstep(0.80, 0.84, t)) * mix(0.18, 2.4, l * l);
	return vec4(mix(mix(c, vec3(0.98, 1.00, 1.18) * mix(0.25, 0.6, l), tv) * on, mix(K3000, K3500, 0.3) * 0.92 * share, blur), tv * on);
}
// END LAMPS
vec4 hash4(vec2 p) { vec4 q = fract(vec4(p.xyxy) * vec4(0.1031, 0.1030, 0.0973, 0.1099)); q += dot(q, q.wzxy + 33.33); return fract((q.xxyz + q.yzzw) * q.zywx); }
vec3 curtain_cloth(float s) { return s < 0.62 ? mix(vec3(0.80, 0.78, 0.73), vec3(0.74, 0.70, 0.62), s / 0.62) : s < 0.80 ? vec3(0.52, 0.47, 0.40) : s < 0.92 ? vec3(0.42, 0.47, 0.50) : vec3(0.48, 0.25, 0.19); }
// Somebody standing or walking a few steps, q metres from the feet: head, neck, trunk, arms close to the body, legs
float someone(vec2 q, float tall, float px) {
	q *= 1.74 / tall; q.x = abs(q.x);
	float head = length((q - vec2(0.0, 1.62)) * vec2(1.22, 1.0)) - 0.115;
	float half_w = q.y > 1.40 ? mix(0.20, 0.05, smoothstep(1.40, 1.52, q.y)) : q.y > 0.92 ? mix(0.155, 0.205, smoothstep(0.98, 1.34, q.y)) : mix(0.075, 0.165, smoothstep(0.0, 0.92, q.y));
	float body = max(q.x - half_w, q.y - 1.53);
	if (q.y < 0.80) body = max(body, 0.022 - q.x);
	return 1.0 - smoothstep(-0.006 - px * 0.5, 0.006 + px * 0.5, min(head, body));
}
float boxy(vec2 q, vec2 c, vec2 half_, float px) { vec2 e = abs(q - c) - half_; return 1.0 - smoothstep(-px * 0.5, px * 0.5 + 0.001, max(e.x, e.y)); }
// p metres from the lower left inner corner of the room, d view ray (right, up, inwards), R room size, w0..w1 the window in it, at see lamps(), px metres per pixel on the glass
// returns the colour by day (already dim: a room gets a few hundredths of the light outside), glow: what its lamps send out, 1 = room_nits
vec3 behind(vec2 p, vec3 d, vec3 R, float w0, float w1, vec3 at, vec3 T, float seed, float kind, float share, float px, float blur, out vec3 glow) {
	glow = vec3(0.0);          // an `out` value is undefined on entry: Metal really fills it with rubbish (green windows on the Mac)
	bool office = kind >= 4.0; vec4 who4 = lamps(at, office, share, blur); vec3 L = who4.rgb; float tv = who4.a;
	if (tv > 0.0) { float cut = floor(p992_time * 0.45 + seed * 7.0); L *= mix(1.0, 0.55 + 0.9 * hash(vec2(mod(cut, 512.0), mod(seed, 97.0))), tv); }      // the film changes its shot every two seconds or so
	float along = mod(dot(at.xz, T.xz), 1008.0) - 0.5 * (w0 + w1);      // offices are one hall behind all windows: lamps and desks go on from pane to pane
	vec4 a = hash4(vec2(seed, 1.7)), b = hash4(vec2(seed, 5.3)), e = hash4(vec2(seed, 21.0));
	d.z = max(d.z, 0.02);
	float through = 1.0 - d.z; through *= through; through = 0.88 * (1.0 - through * through * (1.0 - d.z)); // two panes: what they mirror at a flat angle does not come through
	float small = P992_LOD >= 2 ? 1.0 : smoothstep(0.10, 0.30, px);  // under five pixels a window is one tone; the ray stops here
	vec3 cloth = curtain_cloth(e.w);
	vec2 q = p + d.xy / max(d.z, 0.08) * 0.10; float W = max(w1 - w0, 0.1), x = (q.x - w0) / W;       // the curtain hangs 10 cm behind the glass
	vec3 lamp = vec3(R.x * (0.2 + 0.6 * a.x), a.w < 0.45 ? R.y - 0.08 : 1.35, R.z * (0.3 + 0.35 * a.y));
	// curtains: how much of the glass they cover here, and how much light passes them
	float on = 0.0, dense = 0.55, stripe = 1.0;
	if (office) {
		float z = lamp_tri(at.y * 0.557 + along * 0.017);
		cloth = vec3(0.66, 0.65, 0.61); dense = 0.75;
		if (e.y < 0.25 + 0.5 * z) on = smoothstep(-px, px, q.y - R.y * (0.35 + 0.55 * e.x));
	} else {
		float folds = 0.5 + 0.5 * sin(q.x * (34.0 + 12.0 * e.y) + 1.8 * sin(q.x * 9.0 + seed));
		folds = mix(folds, 0.5, smoothstep(0.02, 0.06, px)); stripe = mix(0.66, 1.0, folds);
		if (e.x < 0.34) { float g = 0.07 + 0.24 * e.y; on = max(1.0 - smoothstep(-px, px, (x - g) * W), smoothstep(-px, px, (x - 1.0 + g * (0.4 + e.z)) * W)); }  // drawn aside
		else if (e.x < 0.54) { on = mix(0.55, 0.8, folds); dense = 0.18; }                                                // thin, closed: the room shows faintly
		else if (e.x < 0.64) { on = 1.0; dense = 0.80; }                                                                  // thick, closed
		else if (e.x < 0.80) { on = smoothstep(-px, px, q.y - R.y * (0.22 + 0.62 * e.y)); stripe = 1.0; }                 // roller blind
		else if (e.x < 0.88) { float f = smoothstep(0.012, 0.03, px); on = smoothstep(-px, px, q.y - R.y * (0.15 + 0.5 * e.y)) * mix(0.55 + 0.45 * smoothstep(0.1, 0.5, fract(q.y / 0.05)), 0.82, f); stripe = 1.0; }   // slats
	}
	vec3 day = office ? vec3(0.030, 0.031, 0.031) : vec3(0.036, 0.033, 0.029), lit = L * (office ? 0.95 : 0.45);       // far away: the mean of the room below
	float shade = 0.0;
#if P992_LOD < 2
	if (small < 1.0) {
		vec3 o = vec3(p, 0.0);
		if (office) { o.x += along; R.z *= 0.75 + 0.6 * lamp_tri(at.y * 0.311); }
		vec3 k = 1.0 / (abs(d) + 1e-4);
		float tx = office ? 1e3 : (d.x > 0.0 ? R.x - o.x : o.x) * k.x, ty = (d.y > 0.0 ? R.y - o.y : o.y) * k.y, tb = R.z * k.z;
		float cut = R.x * (0.32 + 0.36 * a.z), tn = R.z * (0.42 + 0.25 * b.y) * k.z, ts = (cut - o.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x);
		bool corner = false;                                         // one half of the room is less deep: a corridor, a bathroom, a niche
		if (office) ; else if ((o.x + d.x * tn < cut) == (b.z < 0.5)) tb = tn; else if (ts > tn && ts < tb) { tb = ts; corner = true; }
		float t = min(min(tx, ty), tb); vec3 h = o + d * t; float far_px = px * (1.0 + 0.25 * h.z);
		vec3 paint = office ? vec3(0.62, 0.62, 0.59) : a.w < 0.60 ? vec3(0.70, 0.66, 0.59) : a.w < 0.80 ? vec3(0.55, 0.57, 0.54) : vec3(0.56, 0.43, 0.33), c = paint;
		float own = 0.0;                                             // shines by itself: bulbs, screens
		if (t == ty) {
			if (d.y < 0.0) {
				c = office ? vec3(0.17, 0.17, 0.18) : mix(vec3(0.27, 0.17, 0.10), vec3(0.46, 0.43, 0.38), step(0.5, b.w)) * (0.85 + 0.15 * step(0.5, fract(h.x * 2.6 + floor(h.z) * 0.37)));
				if (!office) c = mix(c, curtain_cloth(b.x), boxy(h.xz, vec2(R.x * 0.5, R.z * 0.42), vec2(R.x * 0.27, 0.9), far_px));      // carpet
			} else {
				c = vec3(0.74);
				if (office) {                                        // rows of long lamps running away from the window, or square ones
					bool rows = fract(at.y * 0.173) < 0.6; vec2 g = rows ? vec2(2.4, 1.8) : vec2(2.4, 2.4), s = rows ? vec2(0.10, 0.75) : vec2(0.30, 0.30), f = (fract(h.xz / g) - 0.5) * g;
					vec2 cov = 1.0 - smoothstep(s - far_px, s + far_px, abs(f)); own = cov.x * cov.y * 5.0;
					c *= 1.0 - 0.18 * step(min(abs(fract(h.x / 0.6) - 0.5), abs(fract(h.z / 0.6) - 0.5)), 0.012) * step(px, 0.02);
				} else if (a.w < 0.45) { vec2 f = (fract(h.xz / 1.4) - 0.5) * 1.4; own = (1.0 - smoothstep(0.045, 0.06 + far_px, length(f))) * 9.0; }     // small lamps let into the ceiling
				else own = (1.0 - smoothstep(0.0, 1.3, length(h.xz - lamp.xz))) * 0.12;                                                       // the round spot above a standing lamp
			}
		} else {
			vec2 s = t == tb && !corner ? h.xy : h.zy; float deep = t == tb && !corner ? R.x : R.z;
			if (office) {
				float n = hash(vec2(floor(s.x / 1.8), floor(at.y) + 3.0));
				c = mix(paint, vec3(0.20, 0.23, 0.25), step(n, 0.35) * step(s.y, 2.3) * step(0.1, s.y));                                   // glass doors, cupboards
				if (s.y < 1.1 && n > 0.6) c = vec3(0.35, 0.30, 0.25);
			} else {
				float door = boxy(s, vec2(deep * (0.16 + 0.22 * a.y), 1.0), vec2(0.43, 1.03), far_px); c = mix(c, vec3(0.34, 0.25, 0.17), door);
				if (b.x > 0.68) { c = mix(c, vec3(0.70, 0.69, 0.66), step(s.y, 0.9) + step(1.45, s.y) * step(s.y, 2.15)); own = 0.55 * boxy(s, vec2(deep * 0.5, 1.40), vec2(deep, 0.05), far_px); }   // kitchen
				else {
					c = mix(c, mix(vec3(0.10 + 0.5 * e.y), 0.08 + 0.5 * hash4(vec2(seed, 47.0)).xyz, 0.4), boxy(s, vec2(deep * (0.62 + 0.18 * a.y), 1.60), vec2(0.25 + 0.5 * e.z, 0.22 + 0.2 * b.y), far_px));   // picture
					c = mix(c, curtain_cloth(b.z) * 0.6, boxy(s, vec2(deep * (0.58 + 0.24 * b.w), 0.35), vec2(0.95, 0.42), far_px));                                   // sofa, bed, sideboard
				}
			}
		}
		// what stands free in the room, on two planes
		float z1 = min(R.z * 0.30, 1.6), t1 = z1 * k.z, z2 = R.z * 0.52, t2 = z2 * k.z; vec2 q1 = o.xy + d.xy * t1, q2 = o.xy + d.xy * t2; float front = 0.0;
		if (office) {
			if (t2 < t) { float n = hash(vec2(floor(q2.x / 1.6), floor(at.y) + 5.0)); front = step(q2.y, 1.15) * step(0.25, n); if (front > 0.0) { c = vec3(0.30, 0.30, 0.31); h.z = z2; own = 0.0; } }
			if (t1 < t) {                                              // desks with screens; the backs are black
				vec2 f = vec2((fract(q1.x / 1.5) - 0.5) * 1.5, q1.y); float n = hash(vec2(floor(q1.x / 1.5), floor(at.y) + 8.0));
				front = max(boxy(f, vec2(0.0, 0.72), vec2(0.70, 0.02), px), n > 0.3 ? boxy(f, vec2(0.25 * (n - 0.6), 1.05), vec2(0.28, 0.17), px) : 0.0);
				if (front > 0.0) { c = mix(c, vec3(0.05), front); own *= 1.0 - front; h.z = z1; }
			}
		} else if (t2 < t) {
			front = boxy(q2, vec2(R.x * (0.2 + 0.6 * b.y), 0.38), vec2(0.55 + 0.5 * b.w, 0.36), px);
			if (front > 0.0) { c = mix(c, curtain_cloth(b.w) * 0.7, front); own *= 1.0 - front; h = mix(h, vec3(q2, z2), front); }
		}
		// people: one lit home in ten, a few more at work; they shift a little and never stand still like dolls
		float many = office ? 0.13 : 0.10;
		if (e.z < many && t1 < t) {
			float s = e.z / many, go = sin(p992_time * (0.05 + 0.06 * s) + s * 40.0), px1 = w0 + W * (0.3 + 0.4 * s) + go * 0.35;
			vec2 f = p + d.xy * t1; float tall = 1.56 + 0.30 * fract(s * 7.0), who = someone(vec2(f.x - px1 + 0.01 * sin(p992_time * 0.9 + s * 9.0), f.y), tall, px);
			vec3 wear = f.y > tall * 0.855 ? vec3(0.36, 0.24, 0.17) * mix(0.35, 1.0, fract(s * 13.0)) : mix(vec3(0.07, 0.08, 0.10), vec3(0.42, 0.40, 0.37), step(0.55, fract(s * 5.0)) * step(tall * 0.55, f.y));
			c = mix(c, wear, who); own *= 1.0 - who; h = mix(h, vec3(f, z1), who); shade = who;
		}
		vec3 to = h - lamp; float near_l = dot(to, to);
		float level = office ? mix(1.0, 0.72, clamp(h.z / R.z, 0.0, 1.0)) : tv > 0.5 ? 0.45 + 0.9 / (1.0 + 0.6 * near_l) : a.w < 0.45 ? 0.62 + 0.30 * h.y / R.y * step(h.y, 2.3) : 0.10 + 1.55 / (1.0 + 0.75 * near_l);
		float shade_ = 0.0;                                          // the lampshade itself
		if (!office && a.w >= 0.45 && tv < 0.5) { float tl = lamp.z * k.z; if (tl < t) { vec2 f = o.xy + d.xy * tl - lamp.xy; shade_ = boxy(f, vec2(0.0), vec2(0.17 - 0.25 * f.y * 0.5, 0.13), px) * (1.0 - shade); } }
		vec3 near_lit = L * (c * level * 1.15 + own * (1.0 - tv) + shade_ * 5.0);
		vec3 near_day = c * (0.105 / (1.0 + 0.5 * h.z * h.z) + 0.012);
		day = mix(near_day, day, small); lit = mix(near_lit, lit, small);
	}
#endif
#if P992_LOD >= 1
	{ float f = smoothstep(0.18, 0.55, px); on = mix(on, 0.30, f); cloth = mix(cloth, vec3(0.62, 0.59, 0.53), f); }      // a window under a few pixels: the mean of curtains. One pale or dark dot a window was the printed grain of far towers
#endif
	// cloth: lit from behind it glows round the lamp; by day it is the brightest thing in the window
	vec2 l2 = q - lamp.xy; float round_ = office ? 0.9 : 0.35 + 1.0 / (1.0 + 0.9 * dot(l2, l2));
	vec3 through_cloth = L * cloth * stripe * round_ * mix(0.62, 0.20, dense) * (1.0 - 0.45 * shade);
	day = mix(day, cloth * stripe * mix(0.30, 0.42, dense), on); lit = mix(lit, through_cloth + lit * (1.0 - dense) * 0.25, on);
	glow = clamp(lit * through, vec3(0.0), vec3(14.0));
	return day * through;
}
// Photographs of real rooms (bake_shops.py): the ray's end point in the room is looked up in the picture taken from 4 m in front of the shop
uniform sampler2D shops_t : source_color, filter_linear_mipmap, repeat_disable;
const vec2 SHOP[12] = vec2[](vec2(6.6, 7.0), vec2(5.4, 5.0), vec2(5.6, 4.5), vec2(7.0, 9.0), vec2(9.0, 6.5), vec2(5.0, 7.0), vec2(7.6, 8.0), vec2(7.6, 8.0), vec2(6.4, 7.0), vec2(6.4, 7.0), vec2(5.6, 5.5), vec2(12.0, 7.0));
vec3 shop_lamp(float room) { return mix(K3000, K4200, 0.15 + 0.75 * hash(vec2(room, 17.0))) * 0.85; }      // bakery or bank
vec3 shop_room(vec2 p, vec3 d, float wide, int k, float px) {
	k = clamp(k, 0, 11);
	vec2 S = SHOP[k]; float sx = S.x / wide;
	vec3 o = vec3(p.x * sx, p.y, 0.0), r = normalize(vec3(d.x * mix(1.0, sx, 0.5), d.y, max(d.z, 0.03)));
	vec3 e = vec3(r.x > 0.0 ? S.x : 0.0, r.y > 0.0 ? 3.1 : 0.0, S.y);
	vec3 t = (e - o) / (abs(r) + 1e-4) * sign(r + 1e-6);
	vec3 h = o + r * min(max(t.x, 0.0), min(max(t.y, 0.0), t.z));
	vec2 c = vec2(S.x * 0.5, 1.6), q = c + (h.xy - c) * 4.0 / (4.0 + max(h.z, 0.8));      // nearer than that the picture shows the cut wall of the shopfront, not the room
	vec2 uv = clamp(vec2(q.x / S.x, 1.0 - q.y / 3.0), vec2(0.004), vec2(0.996));
	float l = clamp(log2(max(px * sx * 1024.0 / S.x, 1.0)), 0.0, 6.0);
	return textureLod(shops_t, (uv + vec2(float(k % 4), float(k / 4))) / vec2(4.0, 3.0), l).rgb;
}
// What a pane mirrors. Within 110 m the street probes (street_probes.gd) hold the houses opposite and the engine reads them with the right parallax: all of it counts. Before, every low ray was cut
// to 0.22 here as well, which is squared in F0 = 0.16 * SPECULAR^2: a window at eye level mirrored 0.3 % instead of 8 %, the matt black panes. Beyond the probes only the sky map is left, and a
// low ray meets houses there, about half as bright as the horizon.
float mirror(vec3 r, vec3 wp) { float n = textureLod(noise_t, vec2(atan(r.x, r.z) * 1.3, 0.3) + floor(wp.xz / 40.0) * 0.13, 2.0).r; return mix(0.68, 1.0, smoothstep(0.10 + 0.35 * n, 0.22 + 0.45 * n, r.y)); }
float mirror_at(vec3 r, vec3 wp, float dist) { return dist < 110.0 ? 1.0 : mix(1.0, mirror(r, wp), smoothstep(110.0, 180.0, dist)); }
// F0 of a pane: one sheet has two faces, 8 % (SPECULAR 0.707); the laminated and double panes of this coast 11 to 13 % (0.86), coated ones 15 % (0.97). One face alone, 4 %, does not exist in a wall.
const float GLASS = 0.86, GLASS_COATED = 0.97;
