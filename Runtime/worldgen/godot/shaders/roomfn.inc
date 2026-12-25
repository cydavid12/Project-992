// Rooms behind glass. No texture and no geometry: the view ray is followed into a box with a stepped back wall, so rooms differ in depth.
// Everything is random by one number per window; who has light is decided per flat (homes) or per floor and tenant (offices), never per window: that was the chessboard at night.
#ifndef P992_LOD
#define P992_LOD 0
#endif
// Colours of lamps as light (linear, brightness 1). The night picture is balanced to 3900 K: a "warm" (1.0, 0.62, 0.32) is really 4000 K and came out cold white.
const vec3 K2700 = vec3(1.95, 0.77, 0.19), K3000 = vec3(1.82, 0.83, 0.27), K3500 = vec3(1.62, 0.875, 0.405), K4200 = vec3(1.42, 0.92, 0.61);
float office_zone(float house) { return 4.0 + floor(hash(vec2(house, 71.0)) * 5.0); }      // bays of 1.6 m that belong to one tenant
vec4 hash4(vec2 p) { vec4 q = fract(vec4(p.xyxy) * vec4(0.1031, 0.1030, 0.0973, 0.1099)); q += dot(q, q.wzxy + 33.33); return fract((q.xxyz + q.yzzw) * q.zywx); }
// at: bay and floor on the wall. wall: 0..1999, house * 100 + wall. share: how many windows have light at this hour. Returns tint * strength; tv: the light is a television
vec3 lamps_on(vec2 at, float wall, bool office, float share, out float tv) {
	tv = 0.0;
	if (office) {                                                    // one state for a floor all round the house, one per tenant, a few lamps stay on all night
		float house = floor(wall / 100.0);
		vec4 f = hash4(vec2(at.y * 3.7 + 1.0, house * 7.1 + 2.0)), z = hash4(vec2(floor(at.x / office_zone(house)) * 5.3 + at.y * 1.9 + 4.0, wall * 0.37 + 9.0));
		float on = max(step(f.x, share * 0.80) * step(z.x, 0.94) * mix(0.9, 1.7, f.y), step(z.y, share * 0.30) * mix(0.35, 1.0, z.z));
		return mix(K3500, K4200, f.z) * max(on, 0.022 * step(0.35, f.w) * step(0.001, share));
	}
	vec4 h = hash4(vec2(wall * 0.71, 6.0));                          // flats are two or three bays wide and lie above each other
	float unit = floor((at.x + floor(h.x * 3.0)) / (h.y < 0.55 ? 2.0 : 3.0)), inner = mix(0.68, 1.0, share);
	vec4 u = hash4(vec2(unit * 3.1 + 2.0, at.y * 7.3 + wall * 0.37)), r = hash4(vec2(at.x * 2.3 + 5.0, at.y * 4.1 + wall * 0.53));
	if (u.x > share / inner || r.x > inner) return vec3(0.0);
	tv = step(0.92, u.w);
	if (tv > 0.5 && r.w > 0.45) { tv = 0.0; return K2700 * 0.05; }   // the other windows of that flat only get what falls through the door
	vec3 t = u.y < 0.86 ? mix(K2700, K3000, r.y) : K4200;
	float cut = floor(p992_time * 0.45 + u.z * 40.0);               // the film changes its shot every two seconds or so
	return tv > 0.5 ? vec3(0.86, 0.97, 1.28) * (0.22 + 0.30 * hash(vec2(mod(cut, 512.0), u.z * 90.0))) : t * mix(0.22, 2.6, r.z * r.z);
}
vec3 curtain_cloth(float s) { return s < 0.62 ? mix(vec3(0.80, 0.78, 0.73), vec3(0.74, 0.70, 0.62), s / 0.62) : s < 0.80 ? vec3(0.52, 0.47, 0.40) : s < 0.92 ? vec3(0.42, 0.47, 0.50) : vec3(0.48, 0.25, 0.19); }
// Somebody standing or walking a few steps, q metres from the feet: head, neck, trunk, arms close to the body, legs
float someone(vec2 q, float tall, float px) {
	q *= 1.74 / tall; q.x = abs(q.x);
	float head = length((q - vec2(0.0, 1.62)) * vec2(1.22, 1.0)) - 0.115;
	float w = q.y > 1.40 ? mix(0.20, 0.05, smoothstep(1.40, 1.52, q.y)) : q.y > 0.92 ? mix(0.155, 0.205, smoothstep(0.98, 1.34, q.y)) : mix(0.075, 0.165, smoothstep(0.0, 0.92, q.y));
	float body = max(q.x - w, q.y - 1.53);
	if (q.y < 0.80) body = max(body, 0.022 - q.x);
	return 1.0 - smoothstep(-0.006 - px * 0.5, 0.006 + px * 0.5, min(head, body));
}
float boxy(vec2 q, vec2 c, vec2 half_, float px) { vec2 e = abs(q - c) - half_; return 1.0 - smoothstep(-px * 0.5, px * 0.5 + 0.001, max(e.x, e.y)); }
// p metres from the lower left inner corner of the room, d view ray (right, up, inwards), R room size, w0..w1 the window in it, at/wall see lamps_on, px metres per pixel on the glass
// returns the colour by day (already dim: a room gets a few hundredths of the light outside), glow: what its lamps send out, 1 = room_nits
vec3 behind(vec2 p, vec3 d, vec3 R, float w0, float w1, vec2 at, float wall, float seed, float kind, float share, float px, out vec3 glow) {
	glow = vec3(0.0);          // an `out` value is undefined on entry: Metal really fills it with rubbish (green windows on the Mac)
	bool office = kind >= 4.0; float tv = 0.0;
	vec3 L = lamps_on(at, wall, office, share, tv);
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
		float zone = office_zone(floor(wall / 100.0)); vec4 z = hash4(vec2(floor(at.x / zone) + at.y * 3.3, wall + 31.0));
		cloth = vec3(0.66, 0.65, 0.61); dense = 0.75;
		if (z.x < 0.45) on = smoothstep(-px, px, q.y - R.y * (z.y < 0.3 ? 0.30 : 0.55 + 0.35 * floor(e.x * 3.0) * 0.5));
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
		if (office) {                                                // one hall behind all windows of a tenant
			float zone = office_zone(floor(wall / 100.0)); o.x += mod(at.x, zone) * (W + 0.1) - w0; R.x = zone * (W + 0.1);
			a = hash4(vec2(floor(at.x / zone) * 3.0 + at.y * 11.0, wall + 1.7)); b = hash4(vec2(floor(at.x / zone) * 5.0 + at.y * 13.0, wall + 5.3)); R.z *= 0.6 + 0.9 * b.x;
		}
		vec3 k = 1.0 / (abs(d) + 1e-4);
		float tx = (d.x > 0.0 ? R.x - o.x : o.x) * k.x, ty = (d.y > 0.0 ? R.y - o.y : o.y) * k.y, tb = R.z * k.z;
		float cut = R.x * (0.32 + 0.36 * a.z), tn = R.z * (0.42 + 0.25 * b.y) * k.z, ts = (cut - o.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x);
		bool corner = false;                                         // one half of the room is less deep: a corridor, a bathroom, a niche
		if ((o.x + d.x * tn < cut) == (b.z < 0.5)) tb = tn; else if (ts > tn && ts < tb) { tb = ts; corner = true; }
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
					vec2 g = b.z < 0.6 ? vec2(2.4, 1.8) : vec2(2.4, 2.4), s = b.z < 0.6 ? vec2(0.10, 0.75) : vec2(0.30, 0.30), f = (fract(h.xz / g) - 0.5) * g;
					vec2 cov = 1.0 - smoothstep(s - far_px, s + far_px, abs(f)); own = cov.x * cov.y * 5.0;
					c *= 1.0 - 0.18 * step(min(abs(fract(h.x / 0.6) - 0.5), abs(fract(h.z / 0.6) - 0.5)), 0.012) * step(px, 0.02);
				} else if (a.w < 0.45) { vec2 f = (fract(h.xz / 1.4) - 0.5) * 1.4; own = (1.0 - smoothstep(0.045, 0.06 + far_px, length(f))) * 9.0; }     // small lamps let into the ceiling
				else own = (1.0 - smoothstep(0.0, 1.3, length(h.xz - lamp.xz))) * 0.12;                                                       // the round spot above a standing lamp
			}
		} else {
			vec2 s = t == tb && !corner ? h.xy : h.zy; float deep = t == tb && !corner ? R.x : R.z;
			if (office) {
				float n = hash(vec2(floor(s.x / 1.8), seed * 0.0 + b.x * 91.0));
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
			if (t2 < t) { float n = hash(vec2(floor(q2.x / 1.6), b.w * 77.0)); front = step(q2.y, 1.15) * step(0.25, n); if (front > 0.0) { c = vec3(0.30, 0.30, 0.31); h.z = z2; own = 0.0; } }
			if (t1 < t) {                                              // desks with screens; the backs are black
				vec2 f = vec2((fract(q1.x / 1.5) - 0.5) * 1.5, q1.y); float n = hash(vec2(floor(q1.x / 1.5), b.y * 53.0));
				front = max(boxy(f, vec2(0.0, 0.72), vec2(0.70, 0.02), px), n > 0.3 ? boxy(f, vec2(0.25 * (n - 0.6), 1.05), vec2(0.28, 0.17), px) : 0.0);
				if (front > 0.0) { c = mix(c, vec3(0.05), front); own *= 1.0 - front; h.z = z1; }
			}
		} else if (t2 < t) {
			front = boxy(q2, vec2(R.x * (0.2 + 0.6 * b.y), 0.38), vec2(0.55 + 0.5 * b.w, 0.36), px);
			if (front > 0.0) { c = mix(c, curtain_cloth(b.w) * 0.7, front); own *= 1.0 - front; h = mix(h, vec3(q2, z2), front); }
		}
		// people: about one lit home in seven, more at work; they shift a little and never stand still like dolls
		float many = office ? 0.22 : 0.15;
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
		vec3 near_lit = L * (c * level * 1.15 + own + shade_ * 5.0);
		vec3 near_day = c * (0.105 / (1.0 + 0.5 * h.z * h.z) + 0.012);
		day = mix(near_day, day, small); lit = mix(near_lit, lit, small);
	}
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
vec3 shop_room(vec2 p, vec3 d, float wide, int k, float px) {
	k = clamp(k, 0, 11);
	vec2 S = SHOP[k]; float sx = S.x / wide;
	vec3 o = vec3(p.x * sx, p.y, 0.0), r = normalize(vec3(d.x * mix(1.0, sx, 0.5), d.y, max(d.z, 0.03)));
	vec3 e = vec3(r.x > 0.0 ? S.x : 0.0, r.y > 0.0 ? 3.1 : 0.0, S.y);
	vec3 t = (e - o) / (abs(r) + 1e-4) * sign(r + 1e-6);
	vec3 h = o + r * min(max(t.x, 0.0), min(max(t.y, 0.0), t.z));
	vec2 c = vec2(S.x * 0.5, 1.6), q = c + (h.xy - c) * 4.0 / (4.0 + h.z);
	vec2 uv = clamp(vec2(q.x / S.x, 1.0 - q.y / 3.0), vec2(0.004), vec2(0.996));
	float l = clamp(log2(max(px * sx * 1024.0 / S.x, 1.0)), 0.0, 6.0);
	return textureLod(shops_t, (uv + vec2(float(k % 4), float(k / 4))) / vec2(4.0, 3.0), l).rgb;
}
// The houses opposite as a pane shows them by day: dull storeys and dark windows where the mirrored ray is too low for the sky. ndv: 1 = straight on. Goes into ALBEDO, so the light of the hour colours it
vec3 opposite(vec3 r, vec3 wp, vec3 n, float sky, float ndv, float px) {
	float out_ = max(dot(r, n), 0.06); vec3 h = wp + r * (24.0 / out_);
	vec2 g = vec2(dot(h, normalize(vec3(n.z, 0.0, -n.x) + 1e-5)) / 3.4, h.y / 3.2), f = abs(fract(g) - 0.5), w = vec2(0.06 + px * 2.0 / out_);
	vec2 s = 1.0 - smoothstep(vec2(0.26) - w, vec2(0.26) + w, f); float block = hash(floor(vec2(g.x / 6.0, 3.0)));
	vec3 wall = mix(vec3(0.62, 0.58, 0.50), vec3(0.50, 0.54, 0.56), block) * mix(1.0, 0.30, s.x * s.y);
	float k = 1.0 - ndv; k = 0.09 + 0.75 * k * k * k * k; return wall * k * (1.0 - sky);
}
// How much sky a pane can mirror: a low ray meets the houses opposite instead
float mirror(vec3 r, vec3 wp) { float n = texture(noise_t, vec2(atan(r.x, r.z) * 1.3, 0.3) + floor(wp.xz / 40.0) * 0.13).r; return mix(0.22, 1.0, smoothstep(0.10 + 0.35 * n, 0.22 + 0.45 * n, r.y)); }
