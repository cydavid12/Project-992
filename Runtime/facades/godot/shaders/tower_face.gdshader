// One wall of a downtown tower, drawn on a flat sheet: windows that lie back in their openings, panes that each mirror a little differently, spandrels, blinds,
// lit rooms at night, stone joints. No picture of a facade is repeated: every pane is worked out from its own number, and every edge is the exact share of the
// pixel it covers, so a far wall melts into its mean colour instead of a flickering grid.
// UV = bays along, storeys up (whole numbers = grid lines). UV2.x = row of row_t (low byte), + 0.5 = far level (balconies painted, no geometry in front). UV2.y = metres above the foot.
// COLOR = wall paint, alpha = high byte of the row. One read of noise_t and one of the wall scans a pixel, none of the rooms uses a texture.
shader_type spatial;
render_mode specular_occlusion_disabled;      // see window.gdshader
global uniform float p992_night; global uniform float p992_wetness;
global uniform float p992_lit_home; global uniform float p992_lit_office; global uniform float p992_lit_shop;
global uniform vec3 p992_origin;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
uniform sampler2DArray p_t : filter_linear_mipmap_anisotropic, repeat_enable;      // the scans of the ordinary houses (worldgen, shared/walls_p.res): rg slope, b brightness, a roughness in one reading. 0 fine stucco, 1 rough stucco, 2 trowelled, 3 scratched, 6 cast concrete
uniform sampler2D row_t : filter_nearest, repeat_disable;      // 8 texels a row, 8 rows side by side: places/tower.py, row()
varying flat vec4 r0; varying flat vec4 r1; varying flat vec4 r2; varying flat vec4 r3; varying flat vec4 r4; varying flat vec4 r5; varying flat vec4 r6; varying flat vec4 r7;
varying vec3 vt; varying vec3 wp; varying flat vec3 wn; varying flat vec2 fl;      // fl: far level, seed
void vertex() {
	int k = int(UV2.x + 0.12) + 256 * int(COLOR.a * 255.0 + 0.5); float lv = step(0.25, fract(UV2.x + 0.12));      // UV2 is stored in 16 bits: room for its rounding
	ivec2 at = ivec2(8 * (k & 7), k >> 3);
	r0 = texelFetch(row_t, ivec2(at.x + 0, at.y), 0); r1 = texelFetch(row_t, ivec2(at.x + 1, at.y), 0); r2 = texelFetch(row_t, ivec2(at.x + 2, at.y), 0); r3 = texelFetch(row_t, ivec2(at.x + 3, at.y), 0);
	r4 = texelFetch(row_t, ivec2(at.x + 4, at.y), 0); r5 = texelFetch(row_t, ivec2(at.x + 5, at.y), 0); r6 = texelFetch(row_t, ivec2(at.x + 6, at.y), 0); r7 = texelFetch(row_t, ivec2(at.x + 7, at.y), 0);
	fl = vec2(lv, floor(fract(dot(r3.rgb, vec3(91.7, 57.3, 131.9))) * 255.0));      // the house's own number, out of its glass
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 d = wp - INV_VIEW_MATRIX[3].xyz; vec3 t = normalize(cross(vec3(0.0, 1.0, 0.0), wn)); vt = vec3(dot(d, t), d.y, dot(d, wn));
}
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
vec3 h3(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
float cut(float x, float a, float b, float w) { return (clamp(x + w * 0.5, a, b) - clamp(x - w * 0.5, a, b)) / w; }      // share of a pixel w wide that lies in a..b
float part(float x, float a, float b, float w) { return mix(cut(x, a, b, w) + cut(x - 1.0, a, b, w) + cut(x + 1.0, a, b, w), b - a, smoothstep(0.3, 0.7, w)); }      // the same for a pattern that repeats
float lines(float x, float n, float half_, float w) { float t = fract(x * n + 0.5) - 0.5; w *= n; float h = half_ * n; return mix(cut(t, -h, h, w), min(2.0 * h, 1.0), smoothstep(0.3, 0.7, w)); }
void fragment() {
	float mode = mod(r7.w, 2.0), led = floor(r7.w * 0.5 + 0.01) * 0.1; vec2 bay = r0.xy; float D = r0.z, rec = r0.w; vec2 f = fract(UV), id = floor(UV);
	vec2 fw = vec2(length(vec2(dFdx(UV.x), dFdy(UV.x))), length(vec2(dFdx(UV.y), dFdy(UV.y)))) + 1e-4;
	vec3 d = normalize(vt); d.z = min(d.z, -0.06); bool far = fl.x > 0.5; float seed = fl.y;
	vec2 slope = d.xy / -d.z / bay;      // how far the look moves along the wall per metre into it
	// the opening on the wall, then the same opening rec metres deeper: what is left between both is the reveal
	vec2 op = vec2(r1.y - r1.x, r1.w - r1.z); bool wide = op.x > 0.995, tall = op.y > 0.995;
	float open = (wide ? 1.0 : part(f.x, r1.x, r1.y, fw.x)) * (tall ? 1.0 : part(f.y, r1.z, r1.w, fw.y));
	vec2 qf = f + slope * rec; vec2 big = smoothstep(vec2(0.25), vec2(0.6), fw);
	float ix = wide ? 1.0 : mix(cut(qf.x, r1.x, r1.y, fw.x), clamp(1.0 - abs(slope.x) * rec / max(op.x, 0.01), 0.0, 1.0), big.x);
	float iy = tall ? 1.0 : mix(cut(qf.y, r1.z, r1.w, fw.y), clamp(1.0 - abs(slope.y) * rec / max(op.y, 0.01), 0.0, 1.0), big.y);
	float glass = open * ix * iy; float reveal = open - glass;
	vec2 gq = UV + slope * rec; vec2 gf = wide ? fract(gq) : qf; gf.y = tall ? fract(gq.y) : qf.y; vec2 gid = vec2(wide ? floor(gq.x) : id.x, tall ? floor(gq.y) : id.y);
	vec2 o = clamp((gf - r1.xz) / max(op, vec2(0.01)), 0.0, 1.0); vec2 ow = fw / max(op, vec2(0.01)); vec2 om = op * bay;
	// frames: the mullions, the head and the sill, one crossbar
	float nm = max(r2.x, 1.0); float fr = lines(o.x, nm, r2.z / om.x, ow.x);
	float bar = max(tall ? 0.0 : lines(o.y, 1.0, r2.z / om.y, ow.y), r2.y > 0.0 ? cut(o.y, r2.y - 0.5 * r2.z / om.y, r2.y + 0.5 * r2.z / om.y, ow.y) : 0.0); fr = 1.0 - (1.0 - fr) * (1.0 - min(bar, 1.0));
	float sp = r2.w > 0.0 ? mix(cut(o.y, 0.0, r2.w, ow.y) + cut(o.y - 1.0, 0.0, r2.w, ow.y) + cut(o.y + 1.0, 0.0, r2.w, ow.y), r2.w, big.y) : 0.0;
	if (tall && r2.w > 0.0) { float e = r2.z / om.y; fr = max(fr, cut(o.y, r2.w - e, r2.w + e, ow.y) * (1.0 - big.y)); }
	// each pane its own number; its differences fade out before a pane gets smaller than two pixels
	vec2 pid = vec2(gid.x * nm + min(floor(o.x * nm), nm - 1.0), gid.y * 3.0 + step(r2.y > 0.0 ? r2.y : 2.0, o.y)); vec3 h = h3(pid + seed * 3.7), h2 = h3(pid.yx * 1.7 + seed + 11.0);
	float see = 1.0 - smoothstep(0.2, 0.6, max(ow.x * nm, ow.y)); int use = int(r4.w + 0.5);
	vec2 pane = vec2(fract(o.x * nm), o.y);
	// behind the pane: the ceiling catches daylight near the window, the rest is dark
	float ceil_y = (1.0 - gf.y) * bay.y; float deep = d.y > 0.02 ? ceil_y * -d.z / d.y : 40.0; float ceilv = exp(-deep / 2.2);
	float room_day = 0.02 + 0.16 * ceilv; vec3 day = vec3(room_day);
	float down = use == 1 ? step(0.45, h.x) * (0.08 + 0.55 * h.y * h.y) : step(0.72, h.x) * h.y;      // blinds let down from the head
	float drape = use == 0 ? step(D > 0.05 ? 0.22 : 0.5, h.z) * (step(pane.x, 0.12 + 0.5 * h2.x * step(0.6, h2.y)) + step(1.0 - 0.1 - 0.2 * h2.z, pane.x)) : 0.0;
	float bl = use > 1 ? 0.0 : mix(use == 0 ? 0.34 : 0.22, clamp(step(1.0 - down, o.y) + drape, 0.0, 1.0), see);
	vec3 blc = mix(vec3(0.46, 0.45, 0.42), vec3(0.40, 0.36, 0.30), h2.z * see); day = mix(day, blc * (D > 0.05 ? 0.85 : 0.62), bl);
	vec3 lamp = vec3(1.0, 0.86, 0.68); float lit = 0.0; float power = 0.0;
	if (p992_night > 0.0) {      // offices keep whole floors on, flats single rooms of their own colour: lamps() with the house's own number as its place, so both levels agree
		float blur = smoothstep(0.25, 0.6, max(fw.x * 0.7, fw.y));
		if (use < 2) { lamp = lamps(vec3((gid.x + 0.5) * bay.x + seed * 31.0, gid.y * bay.y, seed * 17.0), use == 1, use == 1 ? p992_lit_office : p992_lit_home, blur).rgb; 
			// the room as a lamp two metres behind the pane shows it: bright round it, dark corners, something standing before the wall; a drawn curtain is an even glow
			vec2 rp = gf * bay + slope * bay * 2.0; vec2 lq = rp - vec2((0.1 + 0.8 * h2.x) * bay.x, use == 1 ? bay.y : 1.5); float round_ = 1.0 / (1.0 + 0.7 * dot(lq, lq)); float stands = step(rp.y, 0.45 + 0.7 * h2.z) * step(0.35, h2.y);
			float open_ = use == 1 ? 0.55 + 0.9 * ceilv : (0.22 + 1.15 * round_ + 0.35 * ceilv) * (1.0 - 0.65 * stands); power = (use == 1 ? 13.0 : 9.0) * mix(0.72, mix(open_, 0.42 + 0.35 * round_, clamp(step(1.0 - down, o.y) + drape, 0.0, 1.0)), see); }
		else { float share = use == 3 ? 1.0 : p992_lit_shop; lit = mix(share, step(h3(vec2(floor(gid.x / 2.0), gid.y) + seed * 1.3).x, share), 1.0 - blur); }
	}
	if (use >= 2 && use != 4) {      // shop, lobby and parking deck: a real box behind the glass, so it shifts as the car passes
		float wd = bay.x * (use == 3 ? 2.0 : 1.0), dep = use == 3 ? 14.0 : 7.0; vec3 p = vec3(mod(gq.x, use == 3 ? 2.0 : 1.0) * bay.x, gf.y * bay.y, 0.0); vec3 e = vec3(abs(d.x) < 1e-3 ? 1e-3 : d.x, abs(d.y) < 1e-3 ? 1e-3 : d.y, d.z);
		vec3 tt = (vec3(e.x > 0.0 ? wd : 0.0, e.y > 0.0 ? bay.y : 0.0, -dep) - p) / e; float t = min(tt.y, use == 3 ? tt.z : min(tt.x, tt.z)); vec3 q = p + e * t; vec3 k = h3(vec2(gid.x, seed + 5.0)); float z = -q.z / dep;
		vec3 c; float glow = 0.0;
		if (t == tt.y && e.y > 0.0) { c = vec3(0.62); vec2 l = abs(fract(q.xz / vec2(2.4, 1.9)) - 0.5); glow = use == 3 ? smoothstep(0.06, 0.03, l.x) * step(l.y, 0.33) * step(fract(q.z / 5.7), 0.34) * 9.0 : smoothstep(0.07, 0.045, length(l)) * 6.0; }
		else if (t == tt.y) c = use == 3 ? vec3(0.16 + 0.06 * step(0.04, fract(q.x / 2.6))) : mix(vec3(0.42, 0.38, 0.33), vec3(0.25), step(0.5, k.x)) * (0.92 + 0.08 * step(0.03, fract(q.x))) ;
		else if (t == tt.z) c = use == 3 ? vec3(0.12) : mix(mix(vec3(0.5, 0.44, 0.36), vec3(0.24, 0.17, 0.11), step(0.5, k.y)), vec3(0.75, 0.73, 0.7), step(q.y, 1.1) * step(abs(q.x - wd * 0.5), wd * 0.28));      // a desk before a panelled wall
		else c = mix(vec3(0.6, 0.57, 0.52), vec3(0.35, 0.28, 0.22), k.z);
		if (use == 2 && t != tt.y && k.y < 0.75) {      // shelves with goods on the walls, up to head height
			vec2 g = vec2((t == tt.z ? q.x : q.z) / mix(0.16, 0.5, k.x), q.y / 0.42); vec3 it = h3(floor(g) + seed + k.z * 31.0); vec2 u = fract(g); float gy = q.y / 0.42;
			float box = step(u.x, 0.55 + 0.4 * it.x) * step(u.y, 0.35 + 0.5 * it.y) * step(0.12, it.z); float shelf = step(0.92, u.y);
			vec3 goods = mix(vec3(dot(it.zxy, vec3(0.34))), it.zxy, 0.3) * mix(vec3(1.0, 0.9, 0.78), vec3(0.8, 0.95, 1.0), k.z); c = mix(c, mix(mix(c * 0.45, goods, box), vec3(0.55, 0.5, 0.42), shelf), step(0.6, gy) * step(gy, 5.0) * see); }
		if (use == 3) {      // a parking deck: rows of tubes with dark between them, whole bays with their tubes gone, and the cars that stand behind the parapet
			float dz = abs(fract(q.z / 5.7 + 0.33) - 0.5) * 5.7; float dead = step(0.22, h3(vec2(floor(gid.x / 3.0), gid.y) + seed * 1.9).y); c *= mix(0.42, (0.10 + 1.25 * exp(-dz * dz * 0.6)) * mix(0.22, 1.0, dead), see); glow *= dead;
			float tc = 1.5 / -e.z; vec2 cp = vec2(gq.x * bay.x, p.y) + e.xy * tc; vec3 ch = h3(vec2(floor(cp.x / 2.7), gid.y + 3.0) + seed); float cx = abs(fract(cp.x / 2.7) - 0.5) * 2.7;
			if (tc < t && ch.x > 0.35 && cp.y < 1.45 + 0.35 * step(0.7, ch.y) - 0.9 * smoothstep(0.55, 0.95, cx)) { c = mix(c, vec3(0.03 + 0.30 * ch.z * ch.z) * (0.5 + 0.5 * dead) * (cp.y > 1.0 ? 0.35 : 1.0), see); glow *= 1.0 - see; }
		}
		// the lamps hang from the ceiling: walls are washed from above, not evenly
		vec3 lc = use == 3 ? vec3(0.9, 1.0, 0.92) : mix(K3000, K3500, k.x) * 0.9; c = mix(vec3(0.33), c, see); glow *= see;
		day = c * mix(0.34, 0.03, clamp(z * 1.6, 0.0, 1.0)) * (use == 3 ? 0.7 : 0.5); c *= t == tt.y ? 1.0 : mix(0.62, 1.15, clamp(q.y / bay.y, 0.0, 1.0)) * (0.88 + 0.12 * cos((t == tt.z ? q.x / 2.4 : q.z / 1.9) * 6.28318) * see); lamp = lc * (c * (1.25 - 0.5 * z) + glow); if (p992_night > 0.0) power = lit * (use == 3 ? 7.0 : 15.0); bl = 0.0;
	}
	// what the pane mirrors: open sky, dark under the balcony above, darker where a neighbour stands against the sky
	vec3 R = vec3(d.x, d.y, -d.z); float shade = 1.0;
	if (D > 0.05) { float yq = gf.y * bay.y; shade = 1.0 - 0.8 * smoothstep(-0.25, 0.25, yq + R.y / R.z * D - bay.y + 0.2) * (far ? 0.75 : 1.0); }
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), wn)); vec2 tilt = ((h2.xy - 0.5) * vec2(0.016, 0.010) + (pane - 0.5) * (h.yz - 0.5) * vec2(0.018, 0.012)) * see;
	vec3 Rw = T * (R.x + tilt.x * 2.0) + vec3(0.0, R.y + tilt.y * 2.0, 0.0) + wn * R.z; vec3 at = wp + p992_origin; float rise = Rw.y / length(Rw.xz); float az = atan(Rw.z, Rw.x);
	float city = 0.0; { const int i = 0;      // a row of neighbours, their roofs at their own heights; as many as the street has, not a picture
		float ns = i == 0 ? 11.0 : 19.0; float a = (az / 6.28318 + 0.5) * ns + dot(at.xz, vec2(0.011, 0.007)) * (i == 0 ? 1.0 : 0.4); vec3 g = h3(vec2(floor(a), float(i) * 7.0 + 2.0)); float gap = smoothstep(0.0, 0.02, min(fract(a), 1.0 - fract(a)) - 0.06 * g.z);
		float top = (mix(14.0, i == 0 ? 95.0 : 190.0, g.x * g.x) - at.y) / mix(26.0, 45.0, g.y) / (i == 0 ? 1.0 : 3.5); city = max(city, smoothstep(top + 0.02, top - 0.02, rise) * gap * (i == 0 ? 0.62 : 0.42) * (0.8 + 0.4 * g.z)); }
	vec3 F = r3.rgb * shade * (1.0 - city * (use == 4 ? 0.0 : 1.0)); vec3 through = (vec3(1.0) - r3.rgb) * vec3(0.72, 0.86, 0.85);
	F = mix(vec3(dot(F, vec3(0.3, 0.55, 0.15))), F, 0.6) * vec3(1.06, 1.0, 0.80);      // the zenith alone would make every pane electric blue; a real coating greys it
	float mc = use == 4 ? 0.0 : city * shade;                                         // and the mirrored neighbours are sunlit walls, not black
	vec3 dif = day * through + r3.rgb * mc * vec3(0.30, 0.285, 0.26); float rough = mix(r3.w, 0.16, big.y);
	// spandrel: glass with nothing behind it, a shade off the panes above
	vec3 spf = F * 0.8; vec3 spd = r7.rgb * 0.55; float spk = mode > 0.5 ? 1.0 : 0.0; if (spk > 0.5) { spf = vec3(0.04); spd = r7.rgb; }
	F = mix(F, spf, sp); dif = mix(dif, spd, sp); vec3 glowc = lamp * power * (1.0 - sp);
	if (use == 4) { float sl = lines(o.y, floor(om.y / 0.16), 0.052 / om.y, ow.y); dif = mix(vec3(0.02), r4.rgb * 0.9, sl); F = vec3(0.03); glowc = vec3(0.0); rough = 0.55; fr = 0.0; }
	if (use == 3) F = vec3(0.0);
	// the wall: paint or stone in panels, soot that runs from the sills, dirt at the foot
	vec2 m = vec2(UV.x * bay.x + seed * 1.7, UV2.y); vec4 nz = texture(noise_t, m * 0.043); vec4 nz2 = nz.yxwz; vec4 pm = texture(p_t, vec3(m * (r6.x > 0.0 ? 0.37 : 0.52), r6.x > 0.0 ? 6.0 : 0.0)); float px = length(fwidth(m)) + 1e-4;
	float zone = 1.0; if (mode > 0.25 && mode < 0.75) zone = 1.0 - (1.0 - part(f.y, r1.z, r1.w, fw.y)) ;      // band of its own colour between the rows of windows
	vec3 wall = mix(r7.rgb, COLOR.rgb, zone); float joint = 0.0;
	if (r6.x > 0.0) { joint = max(lines(m.x / r6.x, 1.0, 0.006 / r6.x, px / r6.x), lines(m.y / r6.y, 1.0, 0.006 / r6.y, px / r6.y)); vec3 pn = h3(floor(m / r6.xy) + seed); wall *= 1.0 + (pn.x - 0.5) * 0.10 * (1.0 - smoothstep(0.3, 1.0, px / r6.y)); }
	wall *= pm.b * pm.b * 2.5 * (0.93 + 0.14 * nz.r) + (nz2.b - 0.5) * r6.w; wall *= 1.0 - joint * r6.z;
	float below = f.y < r1.z ? (r1.z - f.y) * bay.y : (r1.z + 1.0 - f.y) * bay.y; float run = part(f.x, r1.x, r1.y, fw.x) * exp(-below / (0.35 + nz2.a)) * smoothstep(0.45, 0.8, nz2.a) * (1.0 - smoothstep(0.10, 0.45, px)) * step(0.35, h3(id + seed).x); wall = mix(wall, wall * vec3(0.46, 0.43, 0.38), run * r5.w);
	wall = mix(wall, wall * vec3(0.55, 0.52, 0.46), smoothstep(1.6 * nz.g, 0.0, UV2.y) * 0.7); wall *= 1.0 - 0.3 * p992_wetness;
	// soft shade round every opening, and the head keeps sky and daylight off the top of the pane; far away its mean
	vec2 off = max(max(r1.xz - f, f - r1.yw), vec2(0.0)) * bay; wall *= 1.0 - mix(0.20 * exp(-length(off) * 12.0) + 0.12 * exp(-length(off) * 3.0), 0.09, big.y);
	float lid = 1.0 - 0.60 * mix(exp(-(1.0 - o.y) * om.y / (rec * 2.0 + 0.08)), clamp((rec * 2.0 + 0.08) / max(om.y, 0.1), 0.0, 1.0), big.y);
	// shade in the depth of the openings and under the balconies
	float up = (1.0 - f.y) * bay.y; float vis = D > 0.05 ? mix(0.4, 1.0, up / sqrt(up * up + D * D)) : 1.0; vec3 side = wall * mix(0.8, 0.5, smoothstep(0.0, 0.02, 0.5 * op.y + r1.z - qf.y < 0.0 ? 1.0 - iy : 0.0));
	float G = glass * (1.0 - fr), M = glass * fr, W = 1.0 - open;
	vec3 A = wall * W + side * reveal + r4.rgb * M + dif * G * lid; vec3 Em = glowc * G; vec3 Fs = F * G; float rr = mix(mix(0.86, 0.45, r5.z) + pm.a - 0.82, 0.42, M); rr = mix(rr, rough, clamp(G / max(1.0 - reveal, 0.05), 0.0, 1.0));
	if (far && r5.y > 0.0) {      // far level: balcony slabs, rails and the shade behind them as shares of the storey
		float slab = part(f.y, 1.0 - r5.x / bay.y, 1.0, fw.y), rail = part(f.y, 0.0, 1.05 / bay.y, fw.y); vec3 rc = r5.y < 1.5 ? mix(r3.rgb * 0.5 + 0.05, vec3(0.34, 0.38, 0.38), 0.5) : COLOR.rgb * 0.9; float k = r5.y < 1.5 ? 0.35 : r5.y < 2.5 ? 1.0 : 0.3;
		A *= mix(1.0, vis, 0.6); Fs *= vis; A = mix(A, rc, rail * k); Fs *= 1.0 - rail * k * 0.4; A = mix(A, mix(COLOR.rgb, vec3(0.80, 0.79, 0.75), 0.6), slab); Fs *= 1.0 - slab; Em *= (1.0 - slab) * (1.0 - rail * k * 0.5); rr = mix(rr, 0.8, slab);
	}
	if (far && led > 0.05) {      // far level: a ledge over the windows, a light edge and its shade on the glass and the wall below
		float y0 = (tall ? 0.0 : r1.w) + 0.05 / bay.y, y1 = y0 + 0.13 / bay.y; float edge = part(f.y, y0, y1, fw.y), sh = part(f.y, y0 - led * 0.95 / bay.y, y0, fw.y) * smoothstep(0.0, 0.3, led) * 0.5;
		A *= 1.0 - sh; Fs *= 1.0 - sh; A = mix(A, COLOR.rgb * 0.95, edge); Fs *= 1.0 - edge; Em *= 1.0 - edge; }
	Fs *= lid; vec3 S = A * mix(1.0, vis, 0.35) + Fs; float metal = clamp(dot(Fs, vec3(0.33)) / max(dot(S, vec3(0.33)), 1e-3), 0.0, 1.0);      // F0 and the light from behind, as the engine's one colour and its share of metal
	ALBEDO = S; METALLIC = metal; SPECULAR = 0.35; ROUGHNESS = mix(rr, rr * 0.75, p992_wetness); EMISSION = Em * p992_night; AO = vis * (1.0 - 0.35 * reveal); AO_LIGHT_AFFECT = 0.25;
	vec2 e = (pm.xy * 2.0 - 1.0) * vec2(0.6, -0.6) * W; vec3 n = wn + T * (tilt.x * G + e.x) + vec3(0.0, tilt.y * G + e.y, 0.0); n *= inversesqrt(max(dot(n, n), 0.05)); NORMAL = (VIEW_MATRIX * vec4(n, 0.0)).xyz;
}
