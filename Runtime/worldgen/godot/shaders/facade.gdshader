#include common
#ifndef P992_CHEAP
#define P992_CHEAP 1
#endif
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley;
// Far walls. UV window cells (bays, floors), UV2 window size as a share of the cell, CUSTOM0 (sill share, kind, seed, cell width + 100 * storey height * 10)
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform float size = 2.4;
uniform float room_nits = 36.0;
uniform float base_z = 0.0;
varying vec3 w;
varying flat vec4 cu;
#if P992_LOD < 2
varying vec3 geo_n;
varying vec3 hole_p;   // xy: point on the glass, metres from the opening's lower left. z: how much this pixel is glass the sun can miss
varying vec3 hole_w;   // xy: opening size. z: recess depth
varying float hole_px;
#endif
#include wallfn
#include roomfn
void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; cu = CUSTOM0; CUSTOM0_v = vec4(CUSTOM0.z, 0.0, 0.0, 0.0); wall_span = UV2.y;
#if P992_LOD < 2
	geo_n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);   // the flat wall, so a bumped normal cannot move the recess shadow
#endif
}
// The face of a reveal or a frame, pointing into the hole and tipped outward so a facing sun is not black.
vec3 edge_face(vec2 q, vec2 ws, vec3 nrm, vec3 T, float outk) {
	float dl = q.x, dr = ws.x - q.x, db = q.y, dt = ws.y - q.y;
	vec3 s = T;
	if (dr <= dl && dr <= db && dr <= dt) s = -T;
	else if (db <= dl && db <= dr && db <= dt) s = vec3(0.0, 1.0, 0.0);
	else if (dt <= dl && dt <= dr && dt <= db) s = vec3(0.0, -1.0, 0.0);
	return normalize(s * 0.9 + nrm * outk);
}
float edge_cav(vec2 q, vec2 ws) {   // ambient is not a sun: the head stays darker than the sill
	float dl = q.x, dr = ws.x - q.x, db = q.y, dt = ws.y - q.y;
	if (dt <= dl && dt <= dr && dt <= db) return 0.50;
	if (db <= dl && db <= dr && db <= dt) return 0.88;
	return 0.70;
}
void fragment() {
#if P992_LOD < 2
	vec3 n = normalize(geo_n);
#else
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
#endif
	vec3 v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, max(-dot(v, n), 0.05));
	float fh = floor(cu.w / 100.0) / 10.0, cw = cu.w - floor(cu.w / 100.0) * 100.0;
	vec2 cell = vec2(cw, fh), id = floor(UV), f = fract(UV);
	vec2 aa = clamp(fwidth(UV), vec2(1e-5), vec2(1.0));
	float kind = cu.y, k0 = floor(kind + 0.001);
	bool tower = k0 == 5.0, open = k0 == 4.0, shop = k0 == 2.0;
	vec2 lo = vec2(0.5 - UV2.x * 0.5, cu.x), hi = vec2(0.5 + UV2.x * 0.5, cu.x + UV2.y);
	vec2 in2 = smoothstep(lo - aa * 0.5, lo + aa * 0.5, f) * (1.0 - smoothstep(hi - aa * 0.5, hi + aa * 0.5, f));
	float m = in2.x * in2.y, cover = UV2.x * UV2.y, far = smoothstep(0.35, 1.1, max(aa.x, aa.y));
	m = mix(m, cover, far);
	vec3 c = vec3(0.0); float r = 1.0;
#if P992_LOD >= 3
	c = COLOR.rgb * mix(0.90, 1.06, texture(noise_t, w.xz * 0.01 + UV.x * 0.02).r); r = 0.82;   // plaster grain is under a pixel; the window tint below still reads
#else
	wall_colour(UV * cell, n, w, 0.0, 0.0, COLOR, vec3(1e4), c, r);   // the facade has no free channel for a corner
#endif
	vec2 wp = UV * cell; float ppm = max(aa.x * cw, aa.y * fh), near = 1.0 - smoothstep(0.05, 0.25, ppm);
#if P992_LOD < 2
	vec2 off = max(max(lo - f, f - hi), vec2(0.0)) * cell; float de = length(off), below = (lo.y - f.y) * fh;
	if (near > 0.0 && !tower) {
		float run = texture(noise_t, vec2(wp.x / 0.8, wp.y / 9.0)).g, ends = smoothstep(0.35, 0.0, min(abs(f.x - lo.x), abs(f.x - hi.x)) * cw);
		c *= 1.0 - near * 0.22 * exp(-de * 16.0);
		c *= mix(vec3(1.0), vec3(0.58, 0.55, 0.49), near * step(0.0, below) * exp(-below * 2.0) * smoothstep(1.0, 0.4, below / max(lo.y * fh, 0.01)) * smoothstep(0.10, 0.0, off.x) * smoothstep(0.50, 0.85, run + 0.25 * ends) * (0.10 + 0.45 * COLOR.a));
		float crease = exp(-below * below / (0.00028 + ppm * ppm)) * step(0.0, below) * (1.0 - far);   // the sill's shadow line, one pixel tall, no negative pow
		c = mix(c, c * vec3(0.62, 0.58, 0.52), clamp(crease * 0.7, 0.0, 0.5));
		wall_wear(de, wp, mix(COLOR.a, COLOR.a * 0.18, wall_fresh()) * near, ppm, c, r);
	}
	if (m < 0.98) wall_marks(wp, COLOR.a, ppm, c);
#endif
	float seed = floor(cu.z) * 13.0 + id.x * 3.0 + id.y * 57.0 + fract(cu.z) * 100.0;
	vec2 p = (f - lo) * cell, ws = (hi - lo) * cell;
	vec3 glow = vec3(0.0), g = vec3(0.0);
	bool fancy = false;
	float rd = 0.0, px = ppm, ins = 0.0, sky = 0.0, rev = 0.0, lip = 0.0, gap = 0.0, mull = 0.0;
	vec2 pin = vec2(0.0);
	vec3 hn = n;
	// plain wall between the windows is almost the whole front: no room is worked out behind it, the mix would throw it away. p992_once 0 measures the difference
	if (m >= 0.004 || p992_once < 0.5) {
		fancy = (k0 == 1.0 || shop || tower) && ws.x > 0.2 && ws.y > 0.2;
		rd = !fancy ? 0.0 : (tower ? 0.05 : (shop ? 0.22 : 0.17));
		pin = p + d.xy / max(d.z, 0.05) * max(rd, 0.02);
		ins = step(0.0, pin.x) * step(pin.x, ws.x) * step(0.0, pin.y) * step(pin.y, ws.y);
		float side = 0.7, s1 = hash(vec2(seed, 2.0)), evening = smoothstep(0.05, 0.6, p992_night);
		float lit = step(s1, shop ? p992_lit_shop : tower ? p992_lit_office : p992_lit_home);
		float ch = hash(vec2(seed, 8.0));   // cream, rust, blue-grey, white: widened here so the real pane keeps its own palette
		vec3 cur = mix(mix(vec3(0.86, 0.82, 0.72), vec3(0.55, 0.28, 0.22), smoothstep(0.22, 0.42, ch)), mix(vec3(0.42, 0.50, 0.56), vec3(0.93, 0.92, 0.88), smoothstep(0.72, 0.90, ch)), smoothstep(0.42, 0.68, ch));
		if (open) { g = vec3(0.035); glow = vec3(1.0, 0.85, 0.6) * 0.05 * evening; }
		else if (k0 == 3.0) { g = vec3(0.55) * (0.85 + 0.15 * step(0.5, fract(p.y * 5.0))); }
		else if (shop) { float nb = mod(id.x, 3.0); vec3 q = shop_room(vec2(pin.x + nb * cw + 0.2, pin.y + cu.x * fh), d, cw * 3.0, int(hash(vec2(floor(id.x / 3.0), floor(cu.z))) * 11.0), px); g = q * 0.36; glow = q * vec3(1.0, 0.76, 0.50) * 130.0 / 110.0 * mix(0.06, 1.0, step(hash(vec2(floor(id.x / 3.0), floor(cu.z) + 5.0)), p992_lit_shop)); }
		else g = behind(pin + vec2(side, cu.x * fh), d, vec3(ws.x + 2.0 * side, fh - 0.3, tower ? 8.0 : 4.2), side, side + ws.x, seed, tower ? 4.0 : 1.0, cur, lit, glow);
		if (tower) { float q = floor(fract(kind) * 10.0 + 0.5); g *= q < 0.5 ? vec3(0.45, 0.62, 0.66) : q < 1.5 ? vec3(0.42, 0.55, 0.70) : vec3(0.5); }
		sky = mirror(reflect(v, n), w);
		float day = 1.0 - evening;
		vec3 skycol = mix(vec3(0.38, 0.48, 0.58), vec3(0.74, 0.80, 0.86), sky);
		if (fancy) g = mix(g * mix(1.0, 0.42, day), skycol, day * sky * 0.34);   // dark by day, still enough curtain to read; night stays the room
		float fw = tower ? 0.045 : 0.062;
		if (fancy && rd > 0.01) {
			float ein = min(min(pin.x, ws.x - pin.x), min(pin.y, ws.y - pin.y));
			rev = (1.0 - smoothstep(-px, px, ein)) * (1.0 - far);                 // back-plane hit outside the hole: the ray met a reveal first
			vec2 pf = p + d.xy / max(d.z, 0.05) * (rd * 0.60);
			float fe = min(min(pf.x, ws.x - pf.x), min(pf.y, ws.y - pf.y));
			float reach = smoothstep(-px, px, fe);
			lip = (1.0 - smoothstep(fw * 0.48, fw * 0.48 + px, fe)) * reach * (1.0 - far);
			gap = smoothstep(fw * 0.42, fw * 0.42 + px, fe) * (1.0 - smoothstep(fw, fw + px, fe)) * (1.0 - far);
			if (!tower) mull = (1.0 - smoothstep(fw * 0.40, fw * 0.40 + px, abs(pf.x - ws.x * 0.5))) * smoothstep(fw, fw + px, fe) * (1.0 - far);
			g *= mix(0.74, 1.0, smoothstep(0.0, 0.20, ein));
			if (rev > 0.45) hn = edge_face(pin, ws, n, T, 0.28);
			else if (gap > 0.35) hn = edge_face(pf, ws, n, T, 0.16);
		}
	}
	float evening2 = smoothstep(0.05, 0.6, p992_night);
	vec3 frame = tower ? vec3(0.12, 0.13, 0.14) : vec3(0.76, 0.74, 0.68), hole = g;
	hole = mix(hole, frame * 0.38, clamp(gap, 0.0, 1.0));
	hole = mix(hole, frame * (tower ? 1.0 : 1.06), clamp(max(lip, mull), 0.0, 1.0));
	hole = mix(hole, c * (fancy ? edge_cav(pin, ws) : 1.0), clamp(rev, 0.0, 1.0));
	float occ = max(rev, max(lip, max(gap, mull)));
	float glass = m * max(ins, far) * (1.0 - occ) * float(fancy);
#if P992_LOD < 2
	hole_p = vec3(pin, glass * (1.0 - smoothstep(0.06, 0.16, px)));
	hole_w = vec3(max(ws, vec2(0.2)), rd);
	hole_px = px;
#endif
	ALBEDO = mix(c, hole, m);
	EMISSION = glow * m * (1.0 - occ) * (shop ? 110.0 : room_nits) * mix(0.05, 1.0, evening2);   // a lamp left on at noon was a white pane; night keeps the room
	EMISSION = any(isnan(EMISSION)) ? vec3(0.0) : clamp(EMISSION, vec3(0.0), vec3(1500.0));
	ROUGHNESS = mix(r, 0.05, glass);
	SPECULAR = mix(mix(0.22, 0.62, wall_sheen()), (tower ? 1.0 : 0.85) * sky, glass);
	METALLIC = tower ? 0.25 * glass : 0.0;
	vec3 view_hole = normalize((VIEW_MATRIX * vec4(hn, 0.0)).xyz);
	if (m < 0.99) {
		vec3 sm = normalize(NORMAL);
		vec2 guv = wp / (size * wall_grain());
#if P992_LOD >= 2
		NORMAL = normalize(mix(sm, view_hole, m));   // bump weight was already 0 (near == 0) at this distance
#else
		NORMAL = normalize(mix(bump(wall_waves(sm, VERTEX, wp, ppm, COLOR.a), VERTEX, guv, texture(n_t, guv).xyz, 0.7 * near), view_hole, m));
#endif
	} else NORMAL = view_hole;
}
#if P992_LOD < 2
float recess_cover() {
	float cover = 1.0;
	if (hole_p.z > 0.02 && hole_w.z > 0.01) {
		vec3 Lw = normalize((INV_VIEW_MATRIX * vec4(LIGHT, 0.0)).xyz);
		vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), geo_n));
		vec3 S = vec3(dot(Lw, T), Lw.y, -dot(Lw, geo_n));          // opening axes: right, up, inward. Sun in front has S.z < 0
		if (S.z < -0.03) {
			float t_out = -hole_w.z / S.z;
			vec2 g = hole_p.xy, ws = hole_w.xy;
			float th = 1e3;
			if (S.x < -1e-3) { float t = -g.x / S.x; if (t > 0.0) th = min(th, t); }
			if (S.x > 1e-3) { float t = (ws.x - g.x) / S.x; if (t > 0.0) th = min(th, t); }
			if (S.y < -1e-3) { float t = -g.y / S.y; if (t > 0.0) th = min(th, t); }
			if (S.y > 1e-3) { float t = (ws.y - g.y) / S.y; if (t > 0.0) th = min(th, t); }
			float band = hole_px / max(length(S.xy), 0.05);
			float sh = 1.0 - smoothstep(-band, band, th - t_out);
			cover = mix(1.0, mix(0.42, 1.0, 1.0 - sh), hole_p.z);
		}
	}
	return cover;
}
#endif
#if P992_CHEAP == 0
void street_terms(float cover, vec3 L, vec3 N, vec3 V, vec3 lc, float atten, float directional, vec3 up, float rough, float spec, out vec3 diff, out vec3 spe) {
	float nl = max(dot(N, L), 0.0);
	diff = nl * cover * atten * lc / PI;
	if (directional > 0.5) diff += lc / PI * vec3(1.0, 0.93, 0.82) * max(dot(L, up), 0.0) * 0.14 * (0.5 - 0.5 * dot(N, up));
	vec3 h = normalize(V + L);
	float a = max(rough * rough, 0.002), nh = max(dot(N, h), 0.0), nv = max(dot(N, V), 0.001), vh = max(dot(V, h), 0.0);
	float a2 = a * a, q = nh * nh * (a2 - 1.0) + 1.0;
	float vis = 0.5 / max(mix(2.0 * nl * nv, nl + nv, a), 0.0001);
	spe = min(a2 / (PI * q * q), 400.0) * vis * (0.04 + 0.96 * pow(1.0 - vh, 5.0)) * nl * cover * atten * lc * spec * 2.0;
}
void light() {
	float cover = 1.0;
#if P992_LOD < 2
	cover = recess_cover();
#endif
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	vec3 bd; vec3 bs;
	street_terms(cover, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, LIGHT_IS_DIRECTIONAL ? 1.0 : 0.0, up, ROUGHNESS, 0.5, bd, bs);   // SPECULAR is not visible in light() here. Glass shine is the low roughness.
	DIFFUSE_LIGHT += bd; SPECULAR_LIGHT += bs;
}
#else
#include cheap
void light() {
	float cover = 1.0;
#if P992_LOD < 2
	cover = recess_cover();
#endif
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	vec3 bd; vec3 bs;
	cheap_terms(cover, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, LIGHT_IS_DIRECTIONAL ? 1.0 : 0.0, up, ROUGHNESS, 0.5, 0.0, vec3(0.04), 0.0, bd, bs);
	DIFFUSE_LIGHT += bd; SPECULAR_LIGHT += bs;
}
#endif
