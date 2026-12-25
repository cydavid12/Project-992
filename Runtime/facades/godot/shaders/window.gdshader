// Window pane with a room drawn behind it. UV 0..1 over the opening, UV2 = its size in metres,
// COLOR = (seed, seed, kind: 0 room / 0.5 shop or lobby / 1 frosted, 0 = loose leaf of an open window).
shader_type spatial;
global uniform float p992_night; global uniform float p992_time;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);
instance uniform vec4 cover : instance_index(2) = vec4(0.0);          // porch roof height, porch depth, its two ends along the front: what lies under it gets less sky
float cover_ao(vec3 p, vec4 cv) {
	if (cv.x <= 0.0) return 1.0;
	float inx = smoothstep(cv.z - 0.3, cv.z + 0.3, p.x) * smoothstep(cv.w + 0.3, cv.w - 0.3, p.x);
	float porch = smoothstep(cv.x + 0.05, cv.x - 0.25, p.y) * smoothstep(cv.y + 0.6, cv.y - 2.0, p.z) * step(-0.3, p.z) * inx;
	float awn = smoothstep(cv.x - 0.7, cv.x - 1.1, p.y) * smoothstep(cv.y + 3.0, cv.y + 1.5, p.z) * step(cv.y, p.z) * inx * 0.35;
	return 1.0 - 0.8 * porch - awn;
}
varying vec3 vt; varying vec3 wn; varying vec3 wv; varying vec3 lp;
void vertex() {
	lp = VERTEX;
	vec3 cam = (inverse(MODELVIEW_MATRIX) * vec4(0.0, 0.0, 0.0, 1.0)).xyz; vec3 d = VERTEX - cam;
	vec3 t = normalize(cross(vec3(0.0, 1.0, 0.0), NORMAL)); vt = vec3(dot(d, t), d.y, dot(d, NORMAL));
	wn = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz; wv = (MODEL_MATRIX * vec4(d, 0.0)).xyz;
}
float h11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
vec3 h31(float p) { vec3 q = fract(vec3(p) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
void fragment() {
	float kind = COLOR.b; vec2 size = UV2; bool shop = kind > 0.25 && kind < 0.75;
	float nr = max(1.0, floor(size.x / (shop ? 5.5 : 3.4) + 0.5)); float ri = floor(UV.x * nr); float u = fract(UV.x * nr);
	float seed = COLOR.r * 97.0 + COLOR.g * 31.0 + ri * 7.13; vec3 rs = h31(seed + 1.0), rs2 = h31(seed + 5.0);
	float rw = size.x / nr; float sill = shop ? 0.0 : 0.85; float rh = max(size.y + sill + 0.35, 2.5); float dep = shop ? 6.5 : 3.2 + rs.x * 1.5;
	vec3 d = normalize(vt); d.z = min(d.z, -0.05);
	vec3 p = vec3(u * rw, UV.y * size.y + sill, 0.0);
	// curtain plane 12 cm behind the glass
	vec2 cu = (p.xy + d.xy / -d.z * 0.12) / vec2(rw, rh); cu.y = (cu.y * rh - sill) / size.y;
	float ct = rs.y; vec4 cur = vec4(0.0); vec3 ccol = mix(vec3(0.85, 0.82, 0.74), mix(vec3(0.93), vec3(0.5, 0.42, 0.36 + 0.2 * rs2.z), step(0.8, rs2.x)), step(0.45, rs2.y));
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
	float lit = shop ? 1.0 : step(h11(seed + 3.0), 0.36); float tv = step(0.8, rs2.z);
	vec3 lc = shop ? vec3(1.0, 0.8, 0.55) : mix(mix(vec3(1.0, 0.66, 0.34), vec3(1.0, 0.86, 0.68), rs.z), vec3(0.55, 0.7, 1.0) * (0.7 + 0.3 * sin(p992_time * (3.0 + rs.x * 5.0) + seed)), tv);
	float power = lit * (shop ? 1.4 : mix(0.25, 1.3, rs2.x) * mix(1.0, 0.45, tv));
	vec3 roomL = col * lc * power * (0.5 + 0.9 * exp(-length(lpn) * 0.9)) + lc * lamp * power * 2.5;
	vec3 inside = col * day; vec3 glow = roomL;
	inside = mix(inside, cur.rgb * mix(0.34, 0.8, p992_night), cur.a * mix(0.8, 1.0, p992_night)); glow = mix(glow, cur.rgb * lc * power * 0.55, cur.a);
	if (kind > 0.75) { inside = vec3(0.6, 0.62, 0.6); glow = lc * power * 0.5; }
	// the street in the glass: sky comes from the engine's own reflection, the far side (trees, fronts, ground) is drawn here
	vec3 V = normalize(wv); vec3 N = normalize(wn); vec3 R = reflect(V, N); float ndv = clamp(dot(-V, N), 0.0, 1.0);
	float fc = 1.0 - ndv; fc = fc * fc; fc = fc * fc * (1.0 - ndv); float fr = 0.07 + 0.93 * fc; float az = atan(R.x, R.z);   // same as pow 5, without the exp
	float far_h = 4.0 + 11.0 * texture(noise_t, vec2(az * 0.9, 0.3)).r * smoothstep(0.25, 0.6, texture(noise_t, vec2(az * 0.23, 0.7)).g) + 2.0 * texture(noise_t, vec2(az * 4.0, 0.1)).b;
	float sky_h = (far_h - lp.y) / 38.0;
	float occ = smoothstep(sky_h + 0.03, sky_h - 0.03, R.y);
	vec3 far = R.y < 0.0 ? mix(vec3(0.62, 0.58, 0.5), vec3(0.3, 0.3, 0.28), smoothstep(0.0, -0.3, R.y)) : mix(vec3(0.10, 0.16, 0.05), vec3(0.30, 0.36, 0.14), texture(noise_t, vec2(az * 6.0, R.y * 5.0)).r);
	if (COLOR.a < 0.5) { inside = vec3(0.03); glow = vec3(0.0); }
	float mirror = clamp(fr * 2.2 + 0.2, 0.0, 1.0); float sky = (1.0 - occ) * (1.0 - p992_night);
	float edge = min((1.0 - UV.y) * size.y / 0.09, min(UV.x, 1.0 - UV.x) * size.x / 0.05); float fshade = mix(0.5, 1.0, smoothstep(0.0, 1.0, edge));
	ALBEDO = mix(inside * mix(1.0, 0.6, sky) * mix(0.62, 1.0, p992_night), far * (1.0 - 0.8 * p992_night), occ * mirror) * mix(fshade, 1.0, p992_night);
	float cvr = cover_ao(lp, cover); AO = cvr; AO_LIGHT_AFFECT = 0.5; SPECULAR = mix(0.5, 1.0, sky) * (1.0 - occ * 0.9) * cvr; ROUGHNESS = 0.05; METALLIC = 0.0;
	EMISSION = glow * p992_night * (1.0 - occ * mirror * 0.5) * 9.0 + far * flood.rgb * flood.a * 1.0 * occ * p992_night;
}
