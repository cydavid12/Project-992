#include common
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley, specular_occlusion_disabled;      // see pane.gdshader
// Far walls and sides nobody comes near. UV window cells (bays, floors), UV2 window size as a share of the cell, CUSTOM0 (sill share, kind, seed, cell width + 100 * storey height * 10)
// P992_LOD, set by pack.gd: see wall.gdshader. The recess shadow, chips and cracks exist in level 0 only: from 170 m on they are thinner than a pixel.
uniform float room_nits = 16.0;
varying vec3 w;
varying flat vec4 cu;
varying flat vec3 row0;   // xz: where the row of windows begins, on the wall
#if P992_LOD == 0
varying flat vec3 geo_n;
varying vec3 hole_p;   // written below, read in light(). xy: point on the glass, metres from the opening's lower left. z: how much this pixel is glass the sun can miss
varying vec3 hole_w;   // xy: opening size. z: recess depth
varying float hole_px;
#endif
#include wallfn
#include roomfn
void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; cu = CUSTOM0;
	cu.z = mod(CUSTOM0.z, 100.0); CUSTOM0_v = vec4(cu.z, 0.0, floor(CUSTOM0.z / 100.0) * 0.1, 0.0); wall_span = UV2.y;      // hundreds of z: height of the coping in tenths of a metre, 0 not said
	wall_look = wall_kind(floor(cu.z + 1e-4), 1.0, COLOR.a); COLOR.rgb = house_paint(COLOR.rgb, wall_house());
	vec3 wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); row0 = w - normalize(cross(vec3(0.0, 1.0, 0.0), wn)) * (UV.x * (cu.w - floor(cu.w / 100.0) * 100.0));
#if P992_LOD == 0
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
vec3 frame_mean(bool tower) { return tower ? vec3(0.07, 0.075, 0.08) : vec3(0.42, 0.41, 0.38); }
float edge_cav(vec2 q, vec2 ws) {   // ambient is not a sun: the head stays darker than the sill
	float dl = q.x, dr = ws.x - q.x, db = q.y, dt = ws.y - q.y;
	if (dt <= dl && dt <= dr && dt <= db) return 0.50;
	if (db <= dl && db <= dr && db <= dt) return 0.88;
	return 0.70;
}
void fragment() {
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, max(-dot(v, n), 0.05));
	float fh = floor(cu.w / 100.0) / 10.0, cw = cu.w - floor(cu.w / 100.0) * 100.0;
	vec2 cell = vec2(cw, fh), id = floor(UV), f = fract(UV);
	vec2 aa = clamp(fwidth(UV), vec2(1e-5), vec2(1.0));
	vec2 gy = vec2(dFdx(w.y), dFdy(w.y)), gv = vec2(dFdx(UV.y), dFdy(UV.y)); float storey = clamp(dot(gy, gv) / max(dot(gv, gv), 1e-12), fh, fh + 0.1);      // CUSTOM0 holds the storey in tenths only
	float kind = cu.y, k0 = floor(kind + 0.001);
	bool tower = k0 == 5.0, open = k0 == 4.0, shop = k0 == 2.0;
	vec2 lo = vec2(0.5 - UV2.x * 0.5, cu.x), hi = vec2(0.5 + UV2.x * 0.5, cu.x + UV2.y);
	vec2 in2 = smoothstep(lo - aa * 0.75, lo + aa * 0.75, f) * (1.0 - smoothstep(hi - aa * 0.75, hi + aa * 0.75, f));
	vec2 fa = smoothstep(vec2(0.17), vec2(0.38), aa); in2 = mix(in2, UV2, fa);      // each way by itself: under three pixels a window the grid melts into its mean, the Mac draws at 0.58 of its size
	float m = in2.x * in2.y, far = max(fa.x, fa.y);
	vec3 c = vec3(0.0); float r = 1.0;
	vec2 wp = UV * cell; float ppm = max(aa.x * cw, aa.y * fh), near = 1.0 - smoothstep(0.05, 0.25, ppm);
#if P992_LOD >= 3
	c = COLOR.rgb * mix(0.90, 1.06, texture(noise_t, w.xz * 0.01 + UV.x * 0.02).r); r = 0.82;   // plaster grain is under a pixel; the window tint below still reads
#else
#if P992_LOD == 2
	vec4 pm = p_mean;
#else
	vec4 pm = wall_read(wp);
#endif
	wall_colour(wp, max(length(aa * cell), 1e-4), pm, n, w, CUSTOM0_v.z, w.y - max(wp.y, 0.0) + 0.001, COLOR, vec3(1e4), c, r);   // the facade has no free channel for a corner
#endif
#if P992_LOD < 2
	vec2 off = max(max(lo - f, f - hi), vec2(0.0)) * cell; float de = length(off), below = (lo.y - f.y) * fh;
	if (near > 0.0 && !tower) {
		c *= 1.0 - near * (0.20 * exp(-de * 16.0) + 0.12 * exp(-de * 3.5));
		if (below > 0.0 && below < 1.6 && off.x < 0.06 && wall_look.w > 0.02) {      // below a sill: the same water marks, not under every window
			float run = textureLod(run_t, vec2(wp.x / 12.0 + wall_house() * 0.61 + id.y * 0.23, 0.002 + below / 1.7), log2(max(ppm * 170.0, 1.0))).r;
			c *= mix(vec3(1.0), vec3(0.44, 0.42, 0.37), near * clamp(run * (2.6 * wall_look.w - 0.12), 0.0, 0.75) * step(0.45, hash(id + wall_house())) * smoothstep(0.06, 0.02, off.x));
		}
#if P992_LOD == 0
		float crease = exp(-below * below / (0.00028 + ppm * ppm)) * step(0.0, below) * (1.0 - far);   // the sill's shadow line, one pixel tall, no negative pow
		c = mix(c, c * vec3(0.62, 0.58, 0.52), clamp(crease * 0.7, 0.0, 0.5));
		wall_wear(de, wp, wall_look.z * near, ppm, c, r);
#endif
	}
#if P992_LOD == 0
	vec3 joint = vec3(0.0); if (m < 0.98) { wall_marks(wp, COLOR.a, ppm, c); joint = wall_joint(wp, ppm); c *= 1.0 - 0.45 * joint.x; }
#endif
#endif
	float seed = floor(cu.z) * 13.0 + id.x * 3.0 + id.y * 57.0 + fract(cu.z) * 100.0;
	vec2 p = (f - lo) * cell, ws = (hi - lo) * cell;
	vec3 glow = vec3(0.0), g = vec3(0.0);
	bool fancy = false;
	float rd = 0.0, px = ppm, ins = 0.0, sky = 0.0, rev = 0.0, lip = 0.0, gap = 0.0, mull = 0.0, lid = 1.0;
	vec2 pin = vec2(0.0);
	vec3 hn = n;
	// plain wall between the windows is almost the whole front: no room is worked out behind it, the mix would throw it away. p992_once 0 measures the difference
	if (m >= 0.004 || p992_once < 0.5) {
		fancy = (k0 == 1.0 || shop || tower) && ws.x > 0.2 && ws.y > 0.2;
		rd = !fancy ? 0.0 : (tower ? 0.05 : (shop ? 0.22 : 0.17));
		pin = p + d.xy / max(d.z, 0.05) * max(rd, 0.02);
		ins = step(0.0, pin.x) * step(pin.x, ws.x) * step(0.0, pin.y) * step(pin.y, ws.y);
		float side = 0.7, evening = smoothstep(0.05, 0.6, p992_night);
		if (open) { g = vec3(0.035); glow = vec3(1.0, 0.85, 0.6) * 0.05 * evening; }
		else if (k0 == 3.0) { g = vec3(0.55) * (0.85 + 0.15 * step(0.5, fract(p.y * 5.0))); }
		else if (shop) { float nb = mod(id.x, 3.0); vec3 q = shop_room(vec2(pin.x + nb * cw + 0.2, pin.y + cu.x * fh), d, cw * 3.0, int(hash(vec2(floor(id.x / 3.0), floor(cu.z))) * 11.0), px); g = q * 0.36; glow = q * shop_lamp(floor(id.x / 3.0) + floor(cu.z)) * mix(0.06, 1.0, step(hash(vec2(floor(id.x / 3.0), floor(cu.z) + 5.0)), p992_lit_shop)); }
		else g = behind(pin + vec2(side, cu.x * fh), d, vec3(ws.x + 2.0 * side, fh - 0.3, tower ? 8.0 : 4.2), side, side + ws.x, vec3(row0.x + T.x * (id.x + 0.5) * cw, w.y - f.y * storey, row0.z + T.z * (id.x + 0.5) * cw), T, seed, tower ? 4.0 : 1.0, tower ? p992_lit_office : p992_lit_home, px, far, glow);
		if (tower) { float q = floor(fract(kind) * 10.0 + 0.5); vec3 coat = q < 0.5 ? vec3(0.55, 0.78, 0.80) : q < 1.5 ? vec3(0.52, 0.68, 0.86) : vec3(0.62); g *= coat; glow *= mix(coat, vec3(0.9), 0.6); }
		sky = mirror_at(reflect(v, n), w, length(VERTEX));
		float day = 1.0 - evening;
		vec3 skycol = mix(vec3(0.38, 0.48, 0.58), vec3(0.74, 0.80, 0.86), sky);
		if (fancy) g = mix(g * (shop ? mix(1.0, 0.42, day) : 1.0), skycol, day * sky * 0.12);   // dark by day, still enough curtain to read; night stays the room
		float fw = tower ? 0.045 : 0.062;
#if P992_LOD >= 2
		if (fancy) { lid = 0.80; g = mix(g, frame_mean(tower), 0.16); }      // from 620 m frames, reveals and tilted panes are a tenth of a pixel: their mean. Worked out one by one they were a printed grain
#else
		if (fancy && rd > 0.01) {
			float ein = min(min(pin.x, ws.x - pin.x), min(pin.y, ws.y - pin.y));
			rev = (1.0 - smoothstep(-px, px, ein)) * (1.0 - far);                 // back-plane hit outside the hole: the ray met a reveal first
			vec2 pf = p + d.xy / max(d.z, 0.05) * (rd * 0.60);
			float fe = min(min(pf.x, ws.x - pf.x), min(pf.y, ws.y - pf.y));
			float reach = smoothstep(-px, px, fe) * (1.0 - smoothstep(0.08, 0.30, px)); rev *= 1.0 - smoothstep(0.20, 0.50, px);
			lip = (1.0 - smoothstep(fw * 0.48, fw * 0.48 + px, fe)) * reach * (1.0 - far);
			gap = smoothstep(fw * 0.42, fw * 0.42 + px, fe) * (1.0 - smoothstep(fw, fw + px, fe)) * (1.0 - far) * (1.0 - smoothstep(0.08, 0.30, px));
			if (!tower) mull = (1.0 - smoothstep(fw * 0.40, fw * 0.40 + px, abs(pf.x - ws.x * 0.5))) * smoothstep(fw, fw + px, fe) * (1.0 - far) * (1.0 - smoothstep(0.08, 0.30, px));
			lid = 1.0 - 0.60 * exp(-max(ws.y - pin.y, 0.0) / max(rd * 2.2, 0.12)); g *= mix(0.74, 1.0, smoothstep(0.0, 0.20, ein)) * lid;      // the head keeps sky and daylight off the top of the pane
			// no two panes of a front hang exactly alike and each is a little hollow: a fifth of a degree breaks the mirrored sky at every joint
			vec2 lie = vec2(hash(vec2(seed, 4.4)), hash(vec2(seed, 6.6))) - 0.5 + (pin / ws - 0.5) * 0.7;
			hn = normalize(n + (T * lie.x + vec3(0.0, lie.y, 0.0)) * (tower ? 0.016 : 0.022) * (1.0 - far));
			if (rev > 0.45) hn = edge_face(pin, ws, n, T, 0.28);
			else if (gap > 0.35) hn = edge_face(pf, ws, n, T, 0.16);
		}
#endif
	}
	float evening2 = smoothstep(0.05, 0.6, p992_night);
	vec3 frame = tower ? vec3(0.12, 0.13, 0.14) : vec3(0.76, 0.74, 0.68), hole = g;
	hole = mix(hole, frame * 0.38, clamp(gap, 0.0, 1.0));
	hole = mix(hole, frame * (tower ? 1.0 : 1.06), clamp(max(lip, mull), 0.0, 1.0));
	hole = mix(hole, c * (fancy ? edge_cav(pin, ws) : 1.0), clamp(rev, 0.0, 1.0));
	float occ = max(rev, max(lip, max(gap, mull)));
	float glass = m * max(ins, far) * (1.0 - occ) * float(fancy);
#if P992_LOD == 0
	hole_p = vec3(pin, glass * (1.0 - smoothstep(0.06, 0.16, px)));
	hole_w = vec3(max(ws, vec2(0.2)), rd);
	hole_px = px;
#endif
#if P992_LOD >= 1
	// from 170 m: what floors and roof do to a wall. Shade below every slab of a tall house, a dark line under the coping, a darker street floor. Shares of the pixel, so nothing flickers
	float top_ = CUSTOM0_v.z; c *= 1.0 - 0.30 * smoothstep(4.0, 0.0, max(wp.y, 0.0)); if (top_ > 0.0) c *= 1.0 - 0.34 * exp(-max(top_ - wp.y, 0.0) * 0.8);
	if (top_ > 18.0) { float s = max(aa.y, 0.02); c *= 1.0 - 0.30 * mix(smoothstep(0.62, 1.0, f.y), 0.19, smoothstep(0.2, 0.45, s)); }
#endif
	ALBEDO = mix(c, hole, m);
#if P992_LOD < 3
	float bs = (lo.y - f.y) * fh; if (bs < 0.0 || abs(f.x - 0.5) > UV2.x * 0.5 + 0.02) bs = 1e3;
	AO = mix(wall_open(CUSTOM0_v.z > 0.0 ? max(CUSTOM0_v.z - wp.y, 0.0) : 1e3, vec3(1e3, bs, 1e3), max(wp.y, 0.0), 1.0), 1.0, m); AO_LIGHT_AFFECT = 0.28; ALBEDO *= mix(1.0, AO, 0.45);
#endif
	EMISSION = glow * m * (1.0 - occ) * (shop ? 48.0 : room_nits) * mix(0.05, 1.0, evening2);   // a lamp left on at noon was a white pane; night keeps the room
	EMISSION = broken(EMISSION) ? vec3(0.0) : clamp(EMISSION, vec3(0.0), vec3(1500.0));
	ROUGHNESS = mix(r, mix(0.012, 0.14, far), glass);
	SPECULAR = mix(mix(0.22, 0.62, wall_sheen()), (tower ? GLASS_COATED : GLASS) * sky * lid, glass);
	METALLIC = tower ? 0.25 * glass : 0.0;
	vec3 view_hole = normalize((VIEW_MATRIX * vec4(hn, 0.0)).xyz);
#if P992_LOD < 2
	if (m < 0.99) {
		vec3 sm = normalize(NORMAL);
#if P992_LOD == 0
		vec2 e = wall_slope(wp, ppm, COLOR.a, pm, 0.7 * near) + joint.yz;
#else
		vec2 e = (pm.xy * 2.0 - 1.0) * vec2(-0.7, 0.7) * near;
#endif
		NORMAL = normalize(mix(lean(sm, VERTEX, wp, e), view_hole, m));
	} else
#endif
	NORMAL = view_hole;
}
#define P992_OWN_LIGHT
#include bounce
#if P992_LOD == 0
float recess_cover(vec3 Lw) {
	float cover = 1.0;
	if (hole_p.z > 0.02 && hole_w.z > 0.01) {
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
void light() {
	float cover = 1.0;
#if P992_LOD == 0
	if (LIGHT_IS_DIRECTIONAL) cover = recess_cover(normalize((INV_VIEW_MATRIX * vec4(LIGHT, 0.0)).xyz));
#endif
	street_light(cover, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, LIGHT_IS_DIRECTIONAL, VIEW_MATRIX, ROUGHNESS, DIFFUSE_LIGHT, SPECULAR_LIGHT);
}
