#ifndef P992_LOD
#define P992_LOD 0
#endif
// fine: furniture, pictures and goods are drawn; false where a pixel is over 10 cm and none of them can be made out.
// Interior mapping: the view ray is followed into a box behind the pane. p metres from the lower left inner corner, d ray (right, up, inwards), R room size
vec3 room(vec2 p, vec3 d, vec3 R, float seed, float kind, float lit, bool fine, out vec3 glow) {
	glow = vec3(0.0);          // an `out` value is undefined on entry: Metal really fills it with rubbish (green windows on the Mac)
#if P992_LOD >= 2
	// This lod is on from 620 m, where a chair is under a pixel. A flat lit wall is the same picture and skips the ray.
	float s1 = hash(vec2(seed, 1.7));
	vec3 c = mix(vec3(0.50, 0.46, 0.40), vec3(0.62, 0.56, 0.46), s1);
	glow = vec3(1.0, 0.72, 0.44) * lit * 0.55;
	return c * ((kind > 1.5 && kind < 3.5) ? 0.42 : 0.30);
#else
	d.z = max(d.z, 0.02);
	vec3 o = vec3(p, 0.0);
	vec3 k = (step(vec3(0.0), d) * R - o) / (abs(d) + 1e-4) * (sign(d) + step(abs(sign(d)), vec3(0.0)));
	k = abs(k);
	float t = min(k.x, min(k.y, k.z));
	vec3 h = o + d * t;
	float s1 = hash(vec2(seed, 1.7)), s2 = hash(vec2(seed, 5.3)), s3 = hash(vec2(seed, 9.1));
	vec3 wallc = mix(vec3(0.62, 0.58, 0.50), mix(vec3(0.60, 0.64, 0.62), vec3(0.66, 0.50, 0.40), s2), s1 * 0.8);
	vec3 c = vec3(0.0);
	bool shop = kind > 1.5 && kind < 3.5;
	if (t == k.y) {
		if (d.y < 0.0) {
			vec2 g = h.xz / 0.6; float ck = hash(floor(g) + seed);
			c = shop ? mix(vec3(0.42, 0.39, 0.34), vec3(0.52, 0.49, 0.43), ck) : mix(vec3(0.24, 0.15, 0.09), vec3(0.40, 0.36, 0.30), s3) * mix(0.85, 1.1, ck);
		} else {
			c = vec3(0.70);
			vec2 g = abs(fract(h.xz / vec2(1.8, 2.0)) - 0.5);
			glow += vec3(1.0, 0.72, 0.44) * (1.0 - smoothstep(0.10, 0.14, max(g.x, g.y * 0.6))) * 3.0;
		}
	} else {
		c = wallc;
		vec2 q = t == k.z ? h.xy : h.zy;
		if (!fine) c = shop && q.y < 2.2 && s3 < 0.75 ? mix(wallc * 0.5, vec3(0.43), 0.35) : wallc;
		else if (shop) {                                             // shelves with goods, or a counter
			vec2 g = vec2(q.x / 0.32, q.y / 0.45); vec2 id = floor(g), f = fract(g);
			float n = hash(id + seed * 3.0), n2 = hash(id * 1.7 + seed);
			vec3 goods = 0.12 + 0.62 * vec3(hash(id + 3.1), hash(id + 7.7), hash(id + 1.3));
			goods = mix(vec3(dot(goods, vec3(0.333))), goods, 0.55);
			float box = step(f.x, 0.55 + 0.4 * n) * step(f.y, 0.45 + 0.4 * n2) * step(0.09, f.y);
			c = q.y < 2.2 && s3 < 0.75 ? mix(wallc * 0.5, goods, box) : wallc;
			if (q.y > 2.3 && q.y < 2.9 && hash(vec2(floor(q.x / 1.7), seed)) > 0.5) c = goods;
		} else {
			vec2 id = floor(q / vec2(1.5, 3.0)); vec2 f = fract(q / vec2(1.5, 3.0));
			float n = hash(id + seed);
			if (n > 0.35 && abs(f.x - 0.5) < 0.12 + 0.18 * n && abs(f.y - 0.52) < 0.08 + 0.06 * s1) c = mix(vec3(0.75), vec3(0.2, 0.25, 0.3), hash(id + 4.0));
			if (q.y < 0.9 && hash(id + 9.0) > 0.45) c = mix(vec3(0.16, 0.11, 0.08), vec3(0.45, 0.44, 0.42), hash(id + 2.0));   // sofa, cupboard
		}
	}
	// free-standing things halfway into the room
	float zt = R.z * (0.35 + 0.3 * s2) / d.z;
	if (fine && zt < t) {
		vec2 q = o.xy + d.xy * zt; vec2 id = vec2(floor(q.x / 0.9), seed); float hh = shop ? 1.0 + 0.5 * hash(id) : 0.5 + 0.7 * hash(id);
		if (hash(id + 0.5) > 0.42 && q.y < hh && abs(fract(q.x / 0.9) - 0.5) < 0.38) { c = mix(vec3(0.12, 0.10, 0.09), vec3(0.55, 0.50, 0.45), hash(id + 6.0)); h.z = R.z * 0.4; }
	}
	float fall = 1.0 / (1.0 + h.z * h.z * (shop ? 0.10 : 0.30));
	float day = (shop ? 0.42 : 0.30) * fall + 0.03;
	// One lamp stands or hangs somewhere in the room: a bright shade, walls that fall off from it, dark corners. Homes warm, offices (kind >= 4) cooler and even.
	bool office = kind >= 4.0;
	vec3 lamp = vec3(R.x * (0.2 + 0.6 * s1), office || s3 > 0.6 ? R.y * 0.93 : 1.25, R.z * (0.35 + 0.45 * s2));
	vec3 tint = office ? vec3(1.0, 0.88, 0.72) : mix(vec3(1.0, 0.62, 0.32), vec3(1.0, 0.76, 0.50), s2);
	vec3 far3 = h - lamp;
	float fall2 = office ? 0.75 : 1.5 / (1.0 + 0.55 * dot(far3, far3));
	float tl = clamp((lamp.z - o.z) / d.z, 0.0, 60.0);                       // where the ray passes the lamp
	vec2 off = o.xy + d.xy * tl - lamp.xy;
	float shade = office || tl > t ? 0.0 : 1.0 - smoothstep(0.13, 0.17, length(off * vec2(1.0, 0.8)));
	float level = mix(0.45, 1.0, hash(vec2(seed, 13.0)));
	glow = clamp((c * tint * fall2 * level + tint * shade * 3.0 + (office ? glow * 0.5 : vec3(0.0))) * lit, vec3(0.0), vec3(6.0));
	return c * day;
#endif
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
	vec2 c = vec2(S.x * 0.5, 1.6), q = c + (h.xy - c) * 4.0 / (4.0 + max(h.z, 0.8));      // nearer than that the picture shows the cut wall of the shopfront, not the room
	
	vec2 uv = clamp(vec2(q.x / S.x, 1.0 - q.y / 3.0), vec2(0.004), vec2(0.996));
	float l = clamp(log2(max(px * sx * 1024.0 / S.x, 1.0)), 0.0, 6.0);
	return textureLod(shops_t, (uv + vec2(float(k % 4), float(k / 4))) / vec2(4.0, 3.0), l).rgb;
}
vec3 behind(vec2 p, vec3 d, vec3 R, float w0, float w1, float seed, float kind, vec3 curtain, float lit, bool fine, out vec3 glow) {
	vec3 c = room(p, d, R, seed, kind, lit, fine, glow);
#if P992_LOD < 2
	if (kind < 1.5 || kind >= 4.0) {                                 // curtains, blinds
		vec2 q = p + d.xy / max(d.z, 0.05) * 0.10;
		float s = hash(vec2(seed, 21.0)), a = hash(vec2(seed, 33.0)), x = (q.x - w0) / max(w1 - w0, 0.1);
		float folds = 0.5 + 0.5 * (1.0 - smoothstep(0.02, 0.06, fwidth(p.x))) * sin(q.x * (38.0 + 10.0 * a) + 1.8 * sin(q.x * 9.0 + seed));
		float on = 0.0; vec3 cc = curtain;
		if (s < 0.44) { float e = 0.10 + 0.36 * a; on = step(x, e) + step(1.0 - e * 0.8, x); cc *= mix(0.62, 1.0, folds); }
		else if (s < 0.62) { on = 1.0; cc *= mix(0.72, 1.0, folds); }
		else if (s < 0.84) { float e = R.y * (0.25 + 0.65 * a); on = step(e, q.y); float l = fract(q.y / 0.05); float f = smoothstep(0.12, 0.35, fwidth(p.y) / 0.05); cc *= mix(0.55 + 0.45 * smoothstep(0.0, 0.7, l), 0.78, f); }
		on = clamp(on, 0.0, 1.0);
		c = mix(c, cc * 0.62, on);
		glow = mix(glow, curtain * vec3(1.0, 0.64, 0.34) * 0.42 * lit, on);
	}
#endif
	return c;
}
// How much sky a pane can mirror: a low ray meets the houses opposite instead
float mirror(vec3 r, vec3 wp) { float n = texture(noise_t, vec2(atan(r.x, r.z) * 1.3, 0.3) + floor(wp.xz / 40.0) * 0.13).r; return mix(0.22, 1.0, smoothstep(0.10 + 0.35 * n, 0.22 + 0.45 * n, r.y)); }
// The engine's reflection of a pane: near the car the street probes hold the houses opposite themselves, darkening it again would leave flat glass; farther off there is only the sky.
float mirror_near(float guess, float dist) { return mix(max(guess, 0.8), guess, smoothstep(35.0, 80.0, dist)); }
