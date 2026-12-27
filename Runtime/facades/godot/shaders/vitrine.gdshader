// Shop glass of 41st Street and Collins Avenue: display on plinths behind the pane, the shop with shelves and lit ceiling behind that, bars and stickers on the glass.
// UV = 0..1 over the whole front of one shop, UV2 = its size in metres, COLOR = (seed, panes / 16, trade 0..1, 1 front / 0 door leaf).
// One texture read. Opening hours come from p992_lit_shop (share of shops open now): a closed shop keeps one weak lamp or has its shutter down.
shader_type spatial;
render_mode specular_occlusion_disabled;      // see window.gdshader
global uniform float p992_night; global uniform float p992_lit_shop;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
varying vec3 vt;
void vertex() {
	vec3 cam = (inverse(MODELVIEW_MATRIX) * vec4(0.0, 0.0, 0.0, 1.0)).xyz; vec3 d = VERTEX - cam; vec3 t = normalize(cross(vec3(0.0, 1.0, 0.0), NORMAL)); vt = vec3(dot(d, t), d.y, dot(d, NORMAL));
}
float h11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
vec3 h31(float p) { vec3 q = fract(vec3(p) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
float box(vec2 p, vec2 a, vec2 b, float w) { vec2 e = min(p - a, b - p); return smoothstep(-w, w, min(e.x, e.y)); }
// muted goods: most things in a window are white, wood, black or one brand colour
vec3 goods(float s, vec3 brand) { vec3 h = h31(s); vec3 k = h.x < 0.34 ? vec3(0.80, 0.78, 0.73) : h.x < 0.55 ? vec3(0.36, 0.24, 0.14) : h.x < 0.72 ? vec3(0.06) : h.x < 0.9 ? brand : h * 0.7 + 0.05; return k * (0.75 + 0.4 * h.y); }
void fragment() {
	vec2 size = UV2; float seed = floor(COLOR.r * 255.0 + 0.5) / 255.0 * 251.0 + 3.0, trade = COLOR.b; bool hall = trade > 0.985; vec3 a = h31(seed), b = h31(seed + 11.0); bool door = COLOR.a < 0.5;
	vec2 g = UV * size; float px = max(length(dFdx(g)), length(dFdy(g))); vec3 d = normalize(vt); d.z = min(d.z, -0.06);
	float open = step(h11(seed + 5.0), p992_lit_shop * 1.02); float shut = (1.0 - open) * step(a.z, 0.22);
	vec3 warm = mix(vec3(1.72, 0.80, 0.28), vec3(1.34, 0.88, 0.58), b.z);      // 3000 to 4200 K as light; the night picture is balanced to 3900 K, so (1, 0.88, 0.7) was a blue-white sheet
	float dep = 5.0 + 5.0 * a.x, H = size.y + 0.55, base = door ? 0.0 : 0.45; vec3 p = vec3(g.x, g.y, 0.0);
	vec3 brand = mix(vec3(0.05, 0.16, 0.30), mix(vec3(0.42, 0.07, 0.06), vec3(0.08, 0.26, 0.16), step(0.66, b.x)), step(0.33, b.x));
	// the room
	vec3 tA = (vec3(d.x > 0.0 ? size.x + 0.3 : -0.3, d.y > 0.0 ? H : -base, -dep) - p) / d; float t = min(min(tA.x, tA.y), tA.z); vec3 q = p + d * t; float depth = -q.z; float w = px * (1.0 + depth * 0.35) + 0.004;
	vec3 wall = mix(vec3(0.74, 0.72, 0.67), mix(vec3(0.60, 0.55, 0.47), brand * 1.4 + 0.1, step(0.75, a.y)), step(0.45, a.y)); vec3 col; vec3 lamp = vec3(0.0); float far_fade = smoothstep(0.25, 0.04, w);
	if (t == tA.y && d.y > 0.0) {      // ceiling: rows of panels or small spots
		col = vec3(0.66); vec2 c2 = fract(vec2(q.x, q.z) / vec2(2.4, 1.8)) - 0.5; float pan = a.x > 0.45 ? box(c2, vec2(-0.25, -0.12), vec2(0.25, 0.12), w * 0.4) : smoothstep(0.08 + w, 0.08 - w, length(c2 * vec2(1.0, 0.75)));
		lamp = warm * mix(0.07, pan, far_fade) * 7.0;
	} else if (t == tA.y) { col = mix(vec3(0.42, 0.40, 0.37), vec3(0.30, 0.19, 0.11) * (0.8 + 0.4 * h11(floor(q.x * 5.0))), step(0.5, b.y)); }
	else {      // shelves along back and side walls
		vec2 s2 = t == tA.z ? q.xy : vec2(-q.z, q.y); col = wall; float sh = (s2.y + base - 0.3) / 0.46; float row = floor(sh); vec2 it = vec2(fract(s2.x * 3.1 + row * 0.37), fract(sh)); float id = floor(s2.x * 3.1 + row * 0.37) + row * 17.0 + seed;
		float on = step(0.0, row) * step(row, 3.5 + 2.0 * b.z) * step(0.25, h11(floor(s2.x / 2.6) + seed)); float tall = 0.35 + 0.55 * h11(id + 2.0);
		vec3 rack = mix(wall * 0.45, goods(id, brand), box(it, vec2(0.08, 0.06), vec2(0.92, tall), w * 1.5)); if (hall) { float ba = abs(fract(s2.x * 5.5) - 0.5) * 2.0; col = mix(wall, mix(vec3(0.36, 0.22, 0.13), vec3(0.23, 0.14, 0.085), smoothstep(0.62 - w * 6.0, 0.62 + w * 6.0, ba) * far_fade), step(0.35, b.z)); } else col = mix(col, mix(wall * 0.55, rack, far_fade), on);      // the hall of a hotel: timber slats or plain plaster
	}
	float sky = 0.55 / (1.0 + depth * depth * 0.5) + 0.018;      // daylight reaches a metre or two behind the glass
	vec3 inside = col * sky, glow = col * warm * (0.55 + 0.45 * smoothstep(dep, 0.0, depth)) + lamp;
	// things in the middle of the shop, then the display close to the glass: two flat layers that slide against each other
	for (int i = 0; i < 2; i++) {
		if ((door || hall) && i == 1) break;
		float z = i == 0 ? 2.9 : 0.55; vec2 r = p.xy + d.xy / -d.z * z; float lw_ = px * (1.0 + z * 0.4) + 0.004; float cell = i == 0 ? 1.9 : 1.15; float cid = floor(r.x / cell); vec3 h = h31(cid * 7.0 + seed + float(i) * 31.0); float fx = (fract(r.x / cell) - 0.5) * cell; float y = r.y + base;
		if (r.x < 0.0 || r.x > size.x || h.x < (i == 0 ? 0.45 : 0.30)) continue;
		vec3 oc; float cov;
		if (i == 0) { cov = box(vec2(fx, y), vec2(-0.75, -1.0), vec2(0.75, 0.95), lw_); oc = mix(vec3(0.42, 0.30, 0.19), wall * 0.8, h.y); float top_ = box(vec2(fx, y), vec2(-0.55 + h.z * 0.3, 0.95), vec2(0.1 + h.z * 0.4, 1.15 + 0.25 * h.y), lw_); cov = max(cov, top_); oc = mix(oc, goods(cid + seed, brand) * (hall ? 0.35 : 1.0), top_); }
		else if (trade < 0.45) {      // clothes: a bust or a whole figure on a low plinth, soft outline
			float yy = y - 0.35; float body = smoothstep(lw_, -lw_, length(vec2(fx * 1.0, (yy - 1.10) * 0.52)) - 0.21) + smoothstep(lw_, -lw_, abs(fx) - (0.20 + 0.10 * smoothstep(0.95, 0.3, yy))) * step(0.25, yy) * step(yy, 0.95); body += smoothstep(lw_, -lw_, length(vec2(fx, (yy - 1.63) * 0.78)) - 0.085) + smoothstep(lw_, -lw_, abs(abs(fx) - 0.07) - 0.035) * step(0.0, yy) * step(yy, 0.35);
			cov = clamp(body, 0.0, 1.0); oc = mix(goods(cid * 3.0 + seed, brand), vec3(0.62, 0.56, 0.50), smoothstep(1.42, 1.5, yy) + step(yy, 0.25)); oc *= 0.75 + 0.35 * smoothstep(0.24, -0.10, fx);
			float pl = box(vec2(fx, y), vec2(-0.45, -1.0), vec2(0.45, 0.35), lw_); cov = max(cov, pl); oc = mix(oc, vec3(0.70, 0.68, 0.64), pl);
		} else {      // goods in stacks on boxes of different height
			float ph = 0.25 + 0.55 * h.y; float pl = box(vec2(fx, y), vec2(-0.48, -1.0), vec2(0.48, ph), lw_); vec2 it = vec2(fract(fx * 3.4), (y - ph) / 0.27); float rr = floor(it.y); float cnt = floor(3.0 * h.z + 0.5) - abs(floor(fx * 3.4)) * 0.8;
			float gd = step(0.0, it.y) * step(rr, cnt) * step(abs(fx), 0.46) * box(vec2(it.x, fract(it.y)), vec2(0.06, 0.02), vec2(0.94, 0.90), lw_ * 3.4); cov = max(pl, gd); oc = mix(vec3(0.62, 0.60, 0.55), goods(floor(fx * 3.4) + rr * 9.0 + cid * 5.0 + seed, brand), gd);
		}
		inside = mix(inside, oc * (0.55 / (1.0 + z * z * 0.5)), cov); glow = mix(glow, oc * warm * (i == 0 ? 1.0 : 1.6), cov);
	}
	// blinds of an office, a paper poster, the block of opening hours by the door
	if (trade > 0.8 && !door && !hall) { float sl = 0.62 + 0.38 * smoothstep(0.25, 0.5, abs(fract(g.y * 20.0) - 0.5) * 2.0); sl = mix(0.8, sl, smoothstep(0.03, 0.012, px)); float bl = step(size.y * (0.12 + 0.75 * a.x * step(0.3, b.z)), g.y); inside = mix(inside, vec3(0.62, 0.60, 0.55) * sl * 0.45, bl * 0.92); glow = mix(glow, warm * 0.72 * sl * 0.6, bl * 0.92); }
	vec3 stick = vec3(0.0); float sc = 0.0;
	if (!door && !hall && b.z > 0.62) { vec2 pc = g - vec2((0.12 + 0.6 * a.y) * size.x, size.y * (0.25 + 0.2 * a.z)); vec2 ps = vec2(0.34, 0.48); sc = box(pc, -ps * 0.5, ps * 0.5, px); float ln2 = step(0.55, fract(pc.y * 14.0)) * step(abs(pc.x), 0.12) * step(pc.y, 0.05); stick = mix(mix(vec3(0.72), brand * 1.6 + 0.05, step(0.0, pc.y + 0.02)), vec3(0.15), ln2 * smoothstep(0.02, 0.008, px)); }
	if (door) { vec2 pc = g - vec2(size.x * 0.5, 1.45); float hrs = step(0.4, fract(pc.y * 26.0)) * step(abs(pc.x), 0.11 - 0.03 * step(0.5, fract(pc.y * 13.0))) * step(abs(pc.y), 0.15); sc = max(sc, hrs * 0.8 * smoothstep(0.014, 0.006, px)); stick = vec3(0.75); }
	// bars of the frame, always at least a pixel soft; heavier bar at transom height
	float n = max(1.0, floor(COLOR.g * 16.0 + 0.5)); float pw = size.x / n; float bx = min(fract(g.x / pw), 1.0 - fract(g.x / pw)) * pw; float tr = size.y > 2.45 && !door ? abs(g.y - (size.y - 0.62)) : 9.0; float ed = min(min(bx, min(g.x, size.x - g.x) - 0.02), min(tr, min(g.y, size.y - g.y) - 0.02));
	float bar = smoothstep(0.028 + px, 0.028 - px, ed) * min(1.0, 0.056 / max(px, 0.02)); vec3 bc = a.y < 0.5 ? vec3(0.50, 0.51, 0.52) : a.y < 0.85 ? vec3(0.035) : vec3(0.62, 0.61, 0.57);
	float ns = texture(noise_t, g * vec2(0.31, 0.9) + seed).g; float dirt = clamp(smoothstep(0.55, 0.9, ns) * smoothstep(0.5, 0.0, g.y) + smoothstep(0.12, 0.0, ed) * 0.35, 0.0, 1.0);
	float rib = 0.6 + 0.4 * abs(sin(g.y * 39.0)); rib = mix(rib, 0.8, smoothstep(0.02, 0.05, px));
	float opaque = max(sc, bar); vec3 alb = mix(inside * (1.0 - dirt * 0.4) + dirt * 0.03, stick, sc); alb = mix(alb, bc, bar); alb = mix(alb, vec3(0.45, 0.46, 0.46) * rib, shut); opaque = max(opaque, shut);
	float tilt = (h11(floor(g.x / pw) + seed) - 0.5) * 0.02;      // each pane hangs a little differently
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(0.0, tilt, 0.0, 0.0)).xyz + (VIEW_MATRIX * vec4(1.0, 0.0, 0.0, 0.0)).xyz * tilt);
	ALBEDO = alb; ROUGHNESS = mix(0.035 + dirt * 0.4, 0.55, opaque); SPECULAR = mix(0.707, 0.4, opaque); METALLIC = 0.0;
	float power = open * (6.0 + 9.0 * b.y) + (1.0 - open) * step(0.4, a.x) * 0.5;
	EMISSION = glow * power * (1.0 - opaque) * p992_night * (1.0 - dirt * 0.3) + mix(vec3(0.0), stick * 1.2, sc * (1.0 - bar)) * p992_night * open;
}
