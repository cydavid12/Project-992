// Window pane with a room drawn behind it. UV 0..1 over the opening, UV2 = its size in metres,
// COLOR = (seed, seed, kind: 0 room / 0.15 room behind a balcony / 0.5 shop or lobby / 1 frosted, 0 = loose leaf of an open window).
shader_type spatial;
render_mode specular_occlusion_disabled;      // the engine dims reflections by the brightness of the ambient light: after dark to a few per cent
global uniform float p992_night; global uniform float p992_time; global uniform float p992_lit_home; global uniform vec3 p992_origin;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);
instance uniform vec4 cover : instance_index(2) = vec4(0.0);          // porch roof height, porch depth, its two ends along the front: what lies under it gets less sky
uniform float glass_on = 1.0;       // 0 (P992_GLASS=0): dull pane, no street mirror
uniform float mirror_on = 0.0;      // the one planar front, set by the street probes
uniform float mirror_gain = 1.0;    // 1000/kcd_to_picture: the mirror picture is already exposed
uniform vec4 mirror_plane = vec4(0.0); // xyz unit normal toward the street, w = dot(n, point)
uniform vec3 mirror_min = vec3(0.0);
uniform vec3 mirror_max = vec3(0.0);
uniform sampler2D mirror_tex : filter_linear, hint_default_black;
float cover_ao(vec3 p, vec4 cv) {
	if (cv.x <= 0.0) return 1.0;
	float inx = smoothstep(cv.z - 0.3, cv.z + 0.3, p.x) * smoothstep(cv.w + 0.3, cv.w - 0.3, p.x);
	float porch = smoothstep(cv.x + 0.05, cv.x - 0.25, p.y) * smoothstep(cv.y + 0.6, cv.y - 2.0, p.z) * step(-0.3, p.z) * inx;
	float awn = smoothstep(cv.x - 0.7, cv.x - 1.1, p.y) * smoothstep(cv.y + 3.0, cv.y + 1.5, p.z) * step(cv.y, p.z) * inx * 0.35;
	return 1.0 - 0.8 * porch - awn;
}
varying flat vec3 mid; varying flat vec3 side;      // foot of the opening in the city, and the way along the wall: lamps() below
varying vec3 vt; varying vec3 wn; varying vec3 wv; varying vec3 lp;
void vertex() {
	lp = VERTEX;
	vec3 cam = (inverse(MODELVIEW_MATRIX) * vec4(0.0, 0.0, 0.0, 1.0)).xyz; vec3 d = VERTEX - cam;
	vec3 t = normalize(cross(vec3(0.0, 1.0, 0.0), NORMAL)); vt = vec3(dot(d, t), d.y, dot(d, NORMAL));
	side = normalize((MODEL_MATRIX * vec4(t, 0.0)).xyz); mid = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin - side * (UV.x - 0.5) * UV2.x; mid.y -= UV.y * UV2.y;
	wn = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz; wv = (MODEL_MATRIX * vec4(d, 0.0)).xyz;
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
float h11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
vec3 h31(float p) { vec3 q = fract(vec3(p) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
void fragment() {
	float kind = COLOR.b; vec2 size = UV2; bool shop = kind > 0.25 && kind < 0.75;
	float nr = max(1.0, floor(size.x / (shop ? 5.5 : 3.4) + 0.5)); float ri = floor(UV.x * nr); float u = fract(UV.x * nr);
	float seed = floor(COLOR.r * 255.0 + 0.5) / 255.0 * 97.0 + floor(COLOR.g * 255.0 + 0.5) / 255.0 * 31.0 + ri * 7.13;      // whole steps: the last digits of an interpolated value differ per pixel, and the hash blows them up
	vec3 rs = h31(seed + 1.0), rs2 = h31(seed + 5.0);
	float rw = size.x / nr; float sill = shop ? 0.0 : 0.85; float rh = max(size.y + sill + 0.35, 2.5); float dep = shop ? 6.5 : 3.2 + rs.x * 1.5;
	vec3 d = normalize(vt); d = mix(d, vec3(1e-5), lessThan(abs(d), vec3(1e-5))); d.z = min(d.z, -0.05);
	vec3 p = vec3(u * rw, UV.y * size.y + sill, 0.0);
	// curtain plane 12 cm behind the glass
	vec2 cu = (p.xy + d.xy / -d.z * 0.12) / vec2(rw, rh); cu.y = (cu.y * rh - sill) / size.y;
	bool loggia = kind > 0.05 && kind < 0.25; float ct = loggia ? rs.y * 0.74 : rs.y; vec4 cur = vec4(0.0); vec3 ccol = mix(vec3(0.85, 0.82, 0.74), mix(vec3(0.93), vec3(0.5, 0.42, 0.36 + 0.2 * rs2.z), step(0.8, rs2.x)), step(0.45, rs2.y));
	float fold = 0.72 + 0.28 * sin(cu.x * rw * 38.0 + sin(cu.y * 3.0 + seed) * 1.5);
	if (!shop && kind < 0.75) {
		if (ct < 0.28) { float a = 0.08 + rs2.x * 0.25, b = 0.08 + rs2.y * 0.25; float cv = step(cu.x, a) + step(1.0 - b, cu.x); cur = vec4(ccol * fold, min(cv, 1.0)); }
		else if (ct < 0.38) { cur = vec4(vec3(0.9) * (0.8 + 0.2 * fold), 0.62); }
		else if (ct < 0.56) { float lv = 0.15 + rs2.x * 0.75; float sl = fract(cu.y * size.y * 22.0); cur = vec4(vec3(0.82, 0.8, 0.74) * (0.55 + 0.45 * smoothstep(0.0, 0.5, sl)), step(lv, cu.y) * (0.75 + 0.25 * step(0.25, sl))); }
		else if (ct < 0.64) { cur = vec4(ccol * fold * 0.95, step(rs2.z * 0.25, cu.x) * step(cu.x, 1.0 - rs2.x * 0.1)); }
	}
	// the room: nearest of side walls, floor, ceiling, back wall
	vec3 tA = (vec3(d.x > 0.0 ? rw : 0.0, d.y > 0.0 ? rh : 0.0, -dep) - p) / d; float t = min(min(tA.x, tA.y), tA.z); vec3 hit = p + d * t;
	vec3 wallc = mix(vec3(0.78, 0.74, 0.66), vec3(0.55 + 0.3 * rs.z, 0.62, 0.6 + 0.25 * rs2.y), step(0.6, rs.z)); vec3 col;
	float depthf = clamp(-hit.z / dep, 0.0, 1.0);
	if (t == tA.y) { col = d.y > 0.0 ? vec3(0.85) : mix(vec3(0.33, 0.24, 0.16), vec3(0.4, 0.4, 0.42), step(0.5, rs2.z)) * (0.8 + 0.2 * step(0.5, fract(hit.x * 2.0))); }
	else if (t == tA.z) {
		col = wallc; vec2 b = hit.xy / vec2(rw, rh);
		if (shop) { vec2 g = fract(b * vec2(rw * 1.1, 4.0)); float row = floor(b.y * 4.0); vec3 goods = h31(floor(b.x * rw * 4.4) + row * 13.0 + seed);
			col = mix(vec3(0.25, 0.2, 0.16), mix(goods, vec3(0.75, 0.7, 0.6), 0.65), step(0.12, g.y) * step(g.y, 0.8) * step(0.1, g.x) * step(row, 2.5) * step(0.5, row)); }
		else {
			float door = step(abs(b.x - 0.2 - 0.6 * rs.x), 0.45 / rw) * step(b.y, 2.05 / rh); col = mix(col, vec3(0.42, 0.3, 0.2), door);
			vec2 pc = abs(b - vec2(0.75 - 0.5 * rs.x, 0.62)) * vec2(rw, rh); col = mix(col, h31(seed + 9.0) * 0.6 + 0.1, step(pc.x, 0.35) * step(pc.y, 0.25) * step(0.3, rs2.x));
		}
	} else { col = wallc * 0.9; float bed = step(hit.y, 0.55) * step(-hit.z, 2.1) * step(0.5, rs.x); col = mix(col, vec3(0.8, 0.78, 0.74), bed); }
	// a lamp: bright shade near one side wall
	vec2 lpn = (hit.xy - vec2(d.x > 0.0 ? rw - 0.4 : 0.4, 1.25)); float lamp = smoothstep(0.24, 0.1, length(lpn * vec2(1.0, 1.4))) * step(t, tA.z + 0.001) * step(tA.z - 0.001, t);
	float day = mix(0.42, 0.07, depthf) + 0.25 * smoothstep(1.6, 0.0, -hit.z) * step(hit.y, 0.01);
	// night: only some rooms are lit, each with its own colour and strength
	vec4 who = lamps(mid + side * ((ri + 0.5) / nr - 0.5) * size.x, false, shop ? 0.0 : p992_lit_home * 0.85 + 0.10 * p992_night, 0.0);      // these fronts are hotels and small flats: fuller than the town late in the evening
	vec3 lc = shop ? mix(K3000, K4200, 0.1 + 0.7 * rs2.z) : who.rgb;
	float power = shop ? 1.1 : 0.85 * mix(1.0, 0.55 + 0.9 * h11(mod(floor(p992_time * 0.45 + seed), 512.0)), who.a);      // a film changes its shot every two seconds or so
	vec3 roomL = col * lc * power * (0.5 + 0.9 * exp(-length(lpn) * 0.9)) + lc * lamp * power * 2.5;
	vec3 inside = col * day; vec3 glow = roomL;
	inside = mix(inside, cur.rgb * mix(0.34, 0.8, p992_night), cur.a * mix(0.8, 1.0, p992_night)); glow = mix(glow, cur.rgb * lc * power * 0.55, cur.a);
	if (kind > 0.75) { inside = vec3(0.6, 0.62, 0.6); glow = lc * power * 0.5; }
	// real glass: the engine reflects the street (box probes + SSR). A painted skyline fought that and killed SPECULAR.
	bool open_leaf = COLOR.a < 0.5; bool frosted = kind > 0.75;
	if (open_leaf) { inside = vec3(0.03); glow = vec3(0.0); }
	vec3 N = normalize(wn); vec3 V = normalize(wv);
	float tilt = 0.0; float lean = 0.0;
	if (glass_on > 0.5 && !open_leaf && !frosted) {   // each pane a fraction of a degree off, so neighbours don't mirror alike
		tilt = (h11(seed + 2.7) - 0.5) * 0.040 + sin(UV.y * 6.28318 + seed) * 0.005;
		lean = (h11(seed + 8.1) - 0.5) * 0.028 + sin(UV.x * 3.14159 + seed * 1.7) * 0.005;
		vec3 T = cross(vec3(0.0, 1.0, 0.0), N);
		if (dot(T, T) < 1e-6) T = cross(vec3(1.0, 0.0, 0.0), N);
		T = normalize(T); vec3 B = normalize(cross(N, T));
		N = normalize(N + T * tilt + B * lean);
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(N, 0.0)).xyz);
	float ndv = clamp(dot(-V, N), 0.02, 1.0);
	float fc = (1.0 - ndv) * (1.0 - ndv); float fres = 0.12 + 0.88 * fc * fc * (1.0 - ndv);   // Schlick, laminated glass: F0 = 12% (the same as SPECULAR 0.86)
	vec2 edge_m = vec2(min(UV.x, 1.0 - UV.x) * size.x, min(UV.y, 1.0 - UV.y) * size.y);
	float rim = smoothstep(0.14, 0.0, min(edge_m.x, edge_m.y));
	float dirt = rim * 0.45;
	if (glass_on > 0.5) {   // one noise read: streaks the cleaner missed, heaviest at the frame
		vec3 ns = texture(noise_t, UV * vec2(size.x * 0.42, size.y * 1.6) + seed).rgb;
		dirt += smoothstep(0.58, 0.88, ns.r) * rim * 0.55 + smoothstep(0.62, 0.92, ns.g) * smoothstep(0.20, 0.0, edge_m.x) * 0.75 + smoothstep(0.70, 0.95, ns.b) * smoothstep(0.08, 0.0, edge_m.y) * 0.35;
	} else dirt *= 0.25;
	dirt = clamp(dirt, 0.0, 1.0);
	float rough = mix(0.006 + h11(seed + 4.2) * 0.012, 0.82, dirt);
	if (frosted) rough = 0.55;
	if (open_leaf) rough = 0.94;
	if (glass_on < 0.5) rough = mix(0.42, 0.72, dirt);
	float spec = open_leaf ? 0.02 : mix(0.86, 0.24, dirt);
	if (glass_on < 0.5) spec *= 0.25;
	float shown = mix(shop ? 0.06 : 0.03, 0.72, p992_night);   // the room is not a sunlit wall; by day the street wins, at night the lamps show
	float drawn = shop || frosted || open_leaf ? 0.0 : cur.a * (1.0 - p992_night) * (loggia ? 0.40 : 0.20);      // cloth hangs right behind the pane, daylight reaches it: white curtains are what one sees of a room by day
	ALBEDO = open_leaf ? vec3(0.02) : (inside * shown * (1.0 - 0.7 * drawn) + cur.rgb * drawn) * (1.0 - dirt * 0.55);
	EMISSION = glow * p992_night * 9.0 * (1.0 - dirt * 0.4) * (open_leaf ? 0.0 : 1.0) + flood.rgb * flood.a * p992_night * 0.35;
	if (mirror_on > 0.5 && glass_on > 0.5 && !open_leaf && !frosted) {
		vec3 wp = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
		vec3 lo = min(mirror_min, mirror_max) - vec3(0.35); vec3 hi = max(mirror_min, mirror_max) + vec3(0.35);
		float box = step(lo.x, wp.x) * step(wp.x, hi.x) * step(lo.y, wp.y) * step(wp.y, hi.y) * step(lo.z, wp.z) * step(wp.z, hi.z);
		float on = box * step(abs(dot(mirror_plane.xyz, wp) - mirror_plane.w), 0.45);
		if (on > 0.5) {   // two reads, this front only: the inner pane of insulated glass sits ~18 mm back, greener and weaker
			vec2 fade = smoothstep(vec2(0.0), vec2(0.04), SCREEN_UV) * smoothstep(vec2(1.0), vec2(0.96), SCREEN_UV);
			// The mirror camera stays right-handed (a flipped basis would turn the room's inside faces toward it). The reflected ray is the other side of that picture.
			vec2 uv = clamp(vec2(1.0 - SCREEN_UV.x, SCREEN_UV.y) + vec2(-tilt, lean) * 0.22, vec2(0.002), vec2(0.998));
			vec2 gap = vec2(-0.012, -0.004) * (0.30 + 0.70 * (1.0 - ndv));   // inner pane, wider when the glass is glanced
			vec2 smear = vec2(dirt * 0.016, dirt * 0.005);   // the viewport has no mips; dirt just pulls the two reads apart
			vec3 a = textureLod(mirror_tex, clamp(uv + smear, vec2(0.002), vec2(0.998)), 0.0).rgb;
			vec3 b = textureLod(mirror_tex, clamp(uv + gap - smear, vec2(0.002), vec2(0.998)), 0.0).rgb * vec3(0.86, 0.95, 0.92);
			vec3 refl = mix(a + b * 0.48, (a + b) * 0.5, dirt);
			EMISSION += refl * fade.x * fade.y * (1.0 - dirt * 0.55) * mirror_gain * fres;
			ALBEDO *= 1.0 - fres * 0.85;
			spec = 0.12;   // probes and SSR stay on the other panes; here they would be a third copy of the same street
		}
	}
	float cvr = cover_ao(lp, cover); AO = cvr; AO_LIGHT_AFFECT = 0.5; SPECULAR = spec * cvr; ROUGHNESS = rough; METALLIC = 0.0;
}
// The engine's own highlight has no lower limit: on a pane this smooth a street lamp became one white-hot pixel here and there, dancing over the glass. Same limits as the panes of worldgen (bounce.inc).
void light() {
	float nl = max(dot(NORMAL, LIGHT), 0.0); vec3 beam = LIGHT_COLOR * (nl * ATTENUATION); DIFFUSE_LIGHT += beam * (1.0 / PI);
	if (nl > 0.0 && ROUGHNESS < 0.5) {
		vec3 h = VIEW + LIGHT; h *= inversesqrt(max(dot(h, h), 1e-6)); float a = max(ROUGHNESS * ROUGHNESS, 0.002), nh = max(dot(NORMAL, h), 0.0), nv = max(dot(NORMAL, VIEW), 0.05), f = 1.0 - clamp(dot(VIEW, h), 0.0, 1.0), f2 = f * f, a2 = a * a, q = nh * nh * (a2 - 1.0) + 1.0;
		SPECULAR_LIGHT += beam * (min(a2 / (PI * q * q), 400.0) * 0.5 / max(mix(2.0 * nl * nv, nl + nv, a), 0.0001) * (0.08 + 0.92 * f2 * f2 * f));
	}
}
