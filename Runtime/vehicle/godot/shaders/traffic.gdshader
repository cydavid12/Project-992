shader_type spatial;
render_mode cull_back, specular_schlick_ggx;
#include "traffic.gdshaderinc"
#include "crush.gdshaderinc"
#include "neon_light.gdshaderinc"
global uniform vec3 p992_origin;
uniform float lamp_gain = 1.0;
varying vec3 v_nrm; varying vec3 v_nc; varying vec3 v_nd;      // light of the signs at this corner
varying flat vec3 v_axle;              // middle of the wheel this point belongs to
varying float v_crush;                 // metres this point was pushed in an accident
void vertex() { v_pos = VERTEX; v_nrm = NORMAL; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 127); v_axle = vec3(floor(UV.x) * 0.01, fract(UV.x), UV.y); if (int(look[v_id].z + 0.5) == 6) plate_size(VERTEX, UV); v_arch = whole_car(VERTEX, NORMAL, COLOR.b, UV); v_crush = damage(VERTEX, NORMAL, COLOR.b, UV).x; vec3 nc, nd; p992_neon_near((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin, nc, nd); v_nc = nc; v_nd = nd; }
void fragment() {
	int id = v_id;
	 vec4 b = base_rough[id], k = look[id], e = lit_power[id]; int mode = int(k.z + 0.5); vec3 c = b.rgb; float metal = k.x, rough = b.a, coat = k.y; vec3 glow = e.rgb * e.a * level(int(k.w + 0.5));
	vec3 p = v_pos, n = normalize(v_nrm), an = abs(n), lean = vec3(0.0); float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0); float px = max(length(dFdx(p)), length(dFdy(p))), age = more.y, cut = 0.0, shade = 1.0;
	bool side = an.x > max(an.y, an.z), top = !side && an.y > an.z;
	// Mottle, streaks and the slight waves every pressed panel has; one read, laid on from the side the surface faces.
	vec2 flat_uv = side ? vec2(-p.z, p.y) : top ? vec2(-p.z, p.x) : p.xy; vec4 nz = texture(noise, flat_uv / vec2(1.3, -1.3) + vec2(state.z * 3.1, more.z * 7.7)); float mott = nz.r * 5.0 * 0.2;
	if (mode >= 1 && mode <= 5) {
		int l = int(more.x + 0.5); vec4 bx = box[l], mk = mark_at[l]; bool left_too = mark_too[l].y > 0.5; vec2 uv; vec4 q = vec4(0.5, 0.5, 1.0, 1.0); float fw = (-p.z - bx.x) / bx.y, up = 1.0 - p.y / bx.z;
		if (side) uv = left_too && p.x < 0.0 ? vec2(4.0 + fw * 1016.0, 396.0 + up * 232.0) : vec2(4.0 + fw * 1016.0, 4.0 + up * 384.0);
		else if (top) uv = vec2(4.0 + fw * 1016.0, 396.0 + (1.0 - abs(p.x) / bx.w) * 232.0); else uv = vec2((p.z < 0.0 ? 4.0 : 516.0) + (p.x / bx.w * 0.5 + 0.5) * 504.0, 636.0 + up * 384.0);
		if (more.x >= 0.0 && !(top && left_too)) q = texture(lines, vec3(uv / 1024.0, float(l)));
		vec2 g = q.xy * 2.0 - 1.0; g = sign(g) * max(abs(g) - 0.035, 0.0) * 0.4 * smoothstep(0.03, 0.006, px); lean = side ? vec3(0.0, g.y, -g.x) : top ? vec3(sign(p.x) * g.y, 0.0, -g.x) : vec3(g, 0.0);
		cut = clamp(line(q.a * 0.016, 0.0018, max(px, 0.0008)), 0.0, 1.0); shade = q.b;
		if (mode == 1) { c = paint.rgb; metal = max(metal, 0.0) + paint.a; c *= mix(1.0, 0.45, paint.a * pow(1.0 - facing, 2.0)); c *= 1.0 + paint.a * 0.25 * (h13(floor(p * 1500.0)) - 0.5) * smoothstep(0.0014, 0.0004, px);
			vec2 w = (nz.ba * 2.0 - 1.0) * 0.03 * mix(0.55, 1.3, age); lean += side ? vec3(0.0, w.y, -w.x) : top ? vec3(w.y, 0.0, -w.x) : vec3(w, 0.0);
			// The sun of many years: roof, bonnet and boot lid go chalky first, then the clear coat comes off in patches with a pale rim.
			float worn = smoothstep(0.80, 1.0, age) * smoothstep(0.35, 0.85, n.y); if (worn > 0.0) { float bare = smoothstep(0.02, 0.06, nz.r - 0.5 - (0.24 - 0.30 * worn)); float rim = bare * (1.0 - smoothstep(0.06, 0.12, nz.r - 0.5 - (0.24 - 0.30 * worn))); c = mix(c, c * 0.8 + 0.055, worn * 0.7); c = mix(c, vec3(0.42), rim * 0.5); coat *= (1.0 - bare) * (1.0 - 0.6 * worn); metal *= 1.0 - bare; rough = mix(rough, 0.62, max(bare, worn * 0.5)); }
			if (more.x >= 0.0 && !side && !top && px < 0.004) {           // emblem and name in chrome
				float m = 0.0; float s = floor(more.z * 7.999); vec2 a = vec2(p.x, p.y - (p.z > 0.0 ? mk.x : mark_too[l].x)) / 0.036; if (abs(a.x) < 1.0 && abs(a.y) < 1.0 && (p.z > 0.0 ? mk.x : mark_too[l].x) > 0.0) m = ink2(vec2(s * 128.0, 352.0), vec2(128.0), vec2(a.x, -a.y) * 0.5 + 0.5);
				if (p.z > 0.0 && mk.w > 0.0) { a = vec2(p.x - mk.y, p.y - mk.z) / (mk.w * vec2(3.3, 0.5)); if (abs(a.x) < 1.0 && abs(a.y) < 1.0) m = ink2(vec2(mod(s, 4.0) * 256.0, 496.0 + 64.0 * floor(s / 4.0)), vec2(256.0, 64.0), vec2(a.x, -a.y) * 0.5 + 0.5); }
				if (mk.w > 0.05) { c *= 1.0 - 0.45 * m; rough = mix(rough, 0.5, m); coat *= 1.0 - m; } else { c = mix(c, vec3(0.72), m); metal = mix(metal, 1.0, m); rough = mix(rough, 0.14, m); } } }
		else if (mode == 2) c = accent.rgb;
		else if (mode == 3) { c = mix(c, vec3(0.052, 0.050, 0.047), age * 0.55 + 0.1 * mott); rough = mix(rough, 0.72, age); }      // moulded plastic greys in the sun
		else if (mode == 4) c = mix(paint.rgb, accent.rgb, ink(5.0, UV));
		else c = mix(vec3(0.56, 0.57, 0.57), accent.rgb, ink(5.0, UV));
	}
	else if (mode == 6) { if (accent.a < 0.5) { vec3 o = plate_us(UV); vec3 ground = o.z < 0.72 ? vec3(0.62, 0.62, 0.59) : o.z < 0.86 ? mix(vec3(0.16, 0.36, 0.52), vec3(0.62), smoothstep(0.15, 0.6, UV.y)) : o.z < 0.95 ? mix(vec3(0.62), vec3(0.62, 0.30, 0.10), smoothstep(0.55, 0.95, UV.y)) : vec3(0.012); c = mix(ground, vec3(0.75, 0.24, 0.02), o.y); c = mix(c, o.z < 0.95 ? vec3(0.012, 0.055, 0.035) : vec3(0.6), o.x); }
		else { bool jp = accent.a > 1.5 && accent.a < 2.5; c = mix(vec3(0.66), jp ? vec3(0.015, 0.10, 0.045) : vec3(0.02, 0.022, 0.03), ink(accent.a, UV)); } }
	else if (mode == 7) { c = vec3(0.006); glow = vec3(1.0, 0.42, 0.04) * 0.4 * ink(4.0, UV); }
	else if (mode == 8) { c = mix(c, vec3(0.075, 0.077, 0.08), smoothstep(0.35, 0.9, state.z)); float dust = (0.15 + 0.7 * age) * smoothstep(1.0, 0.25, length(p.yz - v_axle.yz) / max(v_axle.y, 0.1)) * (0.5 + mott); c = mix(c, vec3(0.045, 0.036, 0.028), dust * 0.75); metal *= 1.0 - dust * 0.8; rough = mix(rough, 0.7, dust); }      // brake dust
	else if (mode == 9) { float s = fract(state.z * 7.31); c = s < 0.25 ? vec3(0.55) : s < 0.55 ? vec3(0.012) : s < 0.75 ? vec3(0.35, 0.02, 0.015) : vec3(0.02, 0.06, 0.20); }
	else if (mode == 16) { float s = h11(state.z * 31.0 + 2.0) * 6.0; c = s < 1.0 ? vec3(0.018) : s < 2.0 ? vec3(0.03, 0.05, 0.11) : s < 3.0 ? vec3(0.50, 0.49, 0.46) : s < 4.0 ? vec3(0.16) : s < 5.0 ? vec3(0.06, 0.065, 0.035) : vec3(0.19, 0.035, 0.028); }      // what the rider wears
	else if (mode == 17) { float s = h11(state.z * 47.0 + 5.0) * 3.0; c = s < 1.0 ? vec3(0.016) : s < 2.0 ? vec3(0.025, 0.040, 0.075) : vec3(0.17, 0.13, 0.085); }
	else if (mode == 10) c = mod(floor(p.z / 0.034) + floor(p.y / 0.034), 2.0) > 0.5 ? vec3(0.6) : vec3(0.012);
	else if (mode == 11) {                             // a painted box: rain streaks from the roof edge, road dirt thrown up on the doors and the lower flanks
		c = vec3(0.60, 0.60, 0.58) * mix(0.85, 1.0, mott); float run = nz.g * (0.03 + 0.09 * age), low = smoothstep(2.6, 1.0, p.y) * (0.20 + 0.45 * age) * (0.6 + 0.5 * nz.r) * (side ? 0.45 : 1.0); float g = clamp(run + low, 0.0, 0.8); c = mix(c, vec3(0.17, 0.155, 0.135), g); rough = mix(rough, 0.75, g); }
	else if (mode == 12 || mode == 13) {               // lamp insides: rows of small prisms, or a fluted bowl
		vec2 f = (side ? vec2(p.z, p.y) : p.xy) / (mode == 12 ? vec2(0.0085) : vec2(0.016, 0.2)); vec2 t = (fract(f) - 0.5) * (mode == 12 ? 1.1 : 0.8) * smoothstep(0.008, 0.002, px); lean = side ? vec3(0.0, t.y, t.x) : vec3(t, 0.0); c *= mode == 12 ? 0.75 + 0.5 * h13(vec3(floor(f), 1.0)) : 1.0; }
	else if (mode == 14) {                             // tyre: grooves and blocks round the tread, ribs and dust on the flank
		vec3 q = p - v_axle; float r = length(q.yz) / max(v_axle.y, 0.1), a = atan(q.y, q.z) / 6.28318; bool tread = an.x < 0.6 * length(n.yz) || r > 0.985; float near = smoothstep(0.004, 0.001, px);
		if (tread) { float row = floor(q.x / 0.034 + 0.5); float s = fract(a * 74.0 + row * 0.37 + q.x * 9.0); shade = 1.0 - 0.75 * near * smoothstep(0.20, 0.12, min(s, 1.0 - s)) - 0.25 * (1.0 - near); c = vec3(0.030, 0.029, 0.028); }
		else { float rib = smoothstep(0.35, 0.5, abs(fract(r * 24.0) - 0.5)); shade = 1.0 - 0.30 * near * rib * step(0.80, r); c = mix(vec3(0.016), vec3(0.045, 0.042, 0.038), 0.25 + 0.5 * age * mott); if (r > 0.74 && r < 0.80) shade = 1.0 - 0.18 * near * step(0.5, fract(a * 160.0)) * step(0.4, fract(a * 5.0)); }
		rough = 0.86; }
	if (v_crush > 0.002) {                                        // long thin scrapes, chips down to the primer on the folds, grime; most of the paint stays. Lamps out
		float w = smoothstep(0.04, 0.30, v_crush), g = cnoise(p * vec3(7.0, 46.0, 7.0) + p.zxy * 5.0), h2 = cnoise(p * 6.0 + 3.0), f = cnoise(p * 61.0); float thin = smoothstep(0.004, 0.0012, px);
		float scrape = smoothstep(0.030, 0.008, abs(g - 0.46)) * smoothstep(0.42, 0.60, h2), chip = smoothstep(0.70, 0.76, f) * smoothstep(0.50, 0.68, h2); float raw = w * max(scrape * 0.75, chip) * mix(0.35, 1.0, thin);
		if (mode != 1) raw *= 0.3; c = mix(c, vec3(0.20, 0.20, 0.205), raw); metal = mix(metal, 0.35, raw); rough = mix(rough, 0.55, max(raw, w * 0.30)); coat *= 1.0 - max(raw, w * 0.45); c *= 1.0 - 0.30 * w * smoothstep(0.55, 0.25, h2); glow *= 1.0 - smoothstep(0.05, 0.12, v_crush); }
	// Road film: heavy at the sills, streaky, thinning upward; a little settles on what faces the sky. Rain makes it dark and glossy.
	float h = COLOR.a * 3.6; float film = clamp((1.0 - smoothstep(0.15, 0.45 + state.x * 1.5, h)) * (0.10 + nz.r * 1.1 + 0.5 * (nz.g - 0.25)) * 1.15 * pow(max(state.x, 0.0001), 0.7) + smoothstep(0.55, 1.0, n.y) * state.x * 1.1 * (nz.r - 0.1) * float(mode < 6), 0.0, 1.0);
	bool dark_ = mode == 14 || (n.y < -0.25 && mode != 1); if (mode == 14) { film *= 0.4; c *= 0.62; } float wet = state.y; c = mix(c, mix(vec3(0.150, 0.132, 0.110), vec3(0.030, 0.026, 0.022), wet) * (dark_ ? 0.30 : 1.0), film);      // rubber and the lining of the arches stay nearly black: beams on the road reach them at arm's length and made pale dust white
	 metal *= 1.0 - film; rough = mix(rough, 0.85, film) * (1.0 - 0.6 * wet); coat = max(coat * (1.0 - film), wet * (mode == 14 ? 0.08 : 0.8));      // wet rubber is satin: under a mirror of 0.8 the tyres showed the street as if they were made of glass
	c = mix(c, vec3(0.004), cut * 0.96); coat *= 1.0 - cut; metal *= 1.0 - cut; rough = mix(rough, 0.9, cut);
	if (dot(lean, lean) > 0.0) NORMAL = normalize(NORMAL - (VIEW_MATRIX * (MODEL_MATRIX * vec4(lean, 0.0))).xyz);
	ALBEDO = c * mix(1.0, shade, 0.5); METALLIC = metal; ROUGHNESS = clamp(rough, 0.04, 1.0); CLEARCOAT = coat; CLEARCOAT_ROUGHNESS = mode == 14 ? 0.42 : 0.03 + 0.10 * age * age; SPECULAR = (mode == 14 ? 0.25 : 0.5) * (1.0 - cut); AO = COLOR.g * v_arch * shade; AO_LIGHT_AFFECT = 0.1 + 0.6 * (1.0 - v_arch); EMISSION = glow * mix(0.45, 1.0, facing) * lamp_gain;
	if (p992_neon_at.w > 0.004) { vec3 at = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz; EMISSION += AO * p992_neon_body(v_nc, v_nd, normalize(mat3(INV_VIEW_MATRIX) * NORMAL), normalize(at - CAMERA_POSITION_WORLD), ALBEDO, coat); }      // colour of signs and lit fronts
}
