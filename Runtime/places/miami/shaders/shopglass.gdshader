#include common
render_mode diffuse_burley, specular_occlusion_disabled;
// Shop window (Runtime/venue/fronts.py): behind the glass a room (picture looked up along the view ray), in front of it goods 45 cm behind the pane, on the pane letters, notices, blinds or paper;
// after closing time the lamps go down to a few and a grille or shutter comes down. Reads: room 1, goods 1 where there are any, sheet 1 where letters or a notice can be, smears 1 to about 25 m, sky 1; the old pane has 3.
uniform sampler2D rooms_t : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D shows_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D signs_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float shop_nits = 80.0;
global uniform float p992_hour;
varying flat vec4 cu; varying flat vec2 size; varying vec3 w;
#include roomfn
const vec2 RS[16] = vec2[](vec2(6.6, 7.0), vec2(5.4, 5.0), vec2(5.6, 4.5), vec2(7.0, 9.0), vec2(9.0, 6.5), vec2(5.0, 7.0), vec2(7.6, 8.0), vec2(7.6, 8.0), vec2(6.4, 7.0), vec2(6.4, 7.0), vec2(5.6, 5.5), vec2(7.0, 7.0), vec2(6.0, 7.0), vec2(8.0, 8.0), vec2(7.0, 6.5), vec2(8.0, 8.0));
// light of each room: colour and strength. A pharmacy or laundry is cold and bright, a bar a few amber lamps
const vec4 LT[16] = vec4[](vec4(1.0, 0.82, 0.60, 0.9), vec4(1.0, 0.84, 0.66, 1.2), vec4(1.0, 0.72, 0.42, 1.0), vec4(0.92, 0.95, 0.90, 1.25), vec4(1.0, 0.74, 0.46, 0.8), vec4(1.0, 0.80, 0.56, 1.1), vec4(0.86, 0.96, 1.0, 1.4), vec4(1.0, 0.92, 0.82, 0.8), vec4(0.88, 0.95, 1.0, 1.3), vec4(1.0, 0.70, 0.40, 0.7), vec4(1.0, 0.72, 0.42, 0.9), vec4(1.0, 0.80, 0.58, 0.9), vec4(1.0, 0.86, 0.70, 0.8), vec4(1.0, 0.93, 0.84, 1.1), vec4(0.84, 0.97, 0.98, 1.3), vec4(1.0, 0.62, 0.30, 0.55));
void vertex() { cu = CUSTOM0; size = UV2; w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; }
// 1 open, 0 closed; the minutes round closing time run through, so that a shutter is seen moving
float opened(float packed) { float o = floor(packed / 1000.0 + 0.001) * 0.1, c = mod(packed + 0.5, 1000.0) * 0.1; if (c < 0.2) return 0.0; if (c - o > 23.8) return 1.0; float h = p992_hour; if (h < 5.0 && h + 24.0 < c) h += 24.0; return smoothstep(o - 0.02, o + 0.02, h) * (1.0 - smoothstep(c - 0.02, c + 0.02, h)); }
void fragment() {
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz); vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n)); vec3 d = vec3(dot(v, T), v.y, max(-dot(v, n), 0.03));
	int a = int(cu.x + 0.5); int room = a & 31, show = (a >> 5) & 31; bool flip = a >= 1024; int b = int(cu.z + 0.5); int let = b & 127, place = (b >> 7) & 3, shut = (b >> 9) & 3; float seed = float(b >> 11);
	float left = floor(cu.w / 1000.0 + 0.0001) * 0.01, wide = mod(cu.w + 0.25, 1000.0) * 0.01; float px = max(length(dFdx(UV)), length(dFdy(UV))); float on = opened(cu.y); float cover = COLOR.a; bool empty = cover > 0.9;
	// the room: the ray is followed to walls, floor or ceiling and looked up in the picture taken from 4 m before the front
	vec2 S = RS[room & 15]; float sx = S.x / max(size.x, 2.0); sx = clamp(sx, 0.55, 2.2); float W = S.x / sx; vec2 p = vec2(clamp(UV.x + (size.x - W) * -0.5, 0.0, W), UV.y); if (flip) { p.x = W - p.x; d.x = -d.x; }
	vec3 o = vec3(p.x * sx, p.y, 0.0), r = normalize(vec3(d.x * mix(1.0, sx, 0.5), d.y, d.z)); vec3 e = vec3(r.x > 0.0 ? S.x : 0.0, r.y > 0.0 ? 3.1 : 0.0, S.y); vec3 t = (e - o) / (abs(r) + 1e-4) * sign(r + 1e-6); vec3 h = o + r * min(max(t.x, 0.0), min(max(t.y, 0.0), t.z));
	vec2 m = vec2(S.x * 0.5, 1.6), q = m + (h.xy - m) * 4.0 / (4.0 + max(h.z, 0.8)); vec2 uv = clamp(vec2(q.x / S.x, 1.0 - q.y / 3.0), vec2(0.004), vec2(0.996)); float l = clamp(log2(max(px * sx * 768.0 / S.x, 1.0)), 0.0, 6.0);
	vec3 rc = textureLod(rooms_t, (uv + vec2(float(room & 3), float(room >> 2))) / 4.0, l).rgb; if (flip) d.x = -d.x;
	float lamps = empty ? 0.0 : mix(0.05, 1.0, on); vec3 c = rc * mix(0.95, 0.46, clamp(h.z / S.y * 1.4, 0.0, 1.0)), glow = rc * LT[room & 15].rgb * shop_nits * LT[room & 15].a * mix(0.75, 1.25, fract(seed * 0.377)) * lamps;
	// goods in the window, standing on the window floor
	if (show < 12 && !empty) {
		vec2 g = vec2(UV.x, UV.y - size.y) + d.xy / d.z * 0.45; float gx = (g.x - left - wide * 0.5) / 3.0; if (flip) gx = -gx; gx += 0.5; float gy = 1.0 - g.y / 2.25;
		if (gx > 0.003 && gx < 0.997 && gy > 0.003 && gy < 0.997) { vec4 s = textureLod(shows_t, (vec2(gx, gy) + vec2(float(show & 3), float(show >> 2))) / vec2(4.0, 3.0), clamp(log2(max(px * 256.0, 1.0)), 0.0, 5.0)); float k = smoothstep(0.35, 0.65, s.a); c = mix(c, s.rgb * 0.78, k); glow = mix(glow, s.rgb * mix(LT[room & 15].rgb, vec3(1.0, 0.80, 0.58), 0.5) * shop_nits * LT[room & 15].a * mix(0.10, 1.0, on), k); }
	}
	// shutter behind the glass
	if (shut > 0 && on < 0.999 && !empty && mod(seed, 3.0) < 2.5) {
		float y = UV.y + d.y / d.z * 0.12, x = UV.x + d.x / d.z * 0.12; if (y > 3.0 * on) {
			if (shut == 1) { vec2 z = vec2(x + y * 0.55, x - y * 0.55) / 0.13; vec2 f = abs(fract(z) - 0.5), fw = fwidth(z); float bar = max(smoothstep(0.44 - fw.x, 0.47, f.x), smoothstep(0.44 - fw.y, 0.47, f.y)); bar = mix(bar, 0.16, clamp(max(fw.x, fw.y) * 1.5, 0.0, 1.0)); c = mix(c, vec3(0.20), bar); glow *= 1.0 - bar; }
			else { float z = y / 0.085, f = clamp(fwidth(z) * 1.5, 0.0, 1.0); c = vec3(0.27, 0.27, 0.26) * mix(0.55 + 0.5 * fract(z), 0.8, f); glow = vec3(0.0); } } }
	// on the pane
	float ro = 0.008 + 0.05 * p992_wetness, clear = 1.0; vec3 sheet = COLOR.rgb;
	if (cover > 0.4 && cover < 0.6) { float k = 0.86 * step(UV.y, 1.32) * step(0.42, UV.y); c = mix(c, sheet * 0.55, k); glow = mix(glow, vec3(dot(glow, vec3(0.33))) * vec3(1.0, 0.95, 0.85), k); }
	else if (cover > 0.6 && !empty) { float y = UV.y + d.y / d.z * 0.06; float z = fract(y / 0.05), f = smoothstep(0.12, 0.35, px / 0.05); float drop = mix(1.0, 2.6, hash(vec2(left, seed))); if (y > drop) { c = sheet * mix(0.35 + 0.35 * smoothstep(0.0, 0.7, z), 0.55, f); glow = glow * 0.12 + sheet * vec3(1.0, 0.78, 0.52) * 18.0 * lamps; } }
	else if (empty) { float x = UV.x + 0.12 * hash(vec2(floor(UV.y / 1.1), seed)); float s = hash(vec2(floor(x / 0.9), floor(UV.y / 1.1) + seed)); float up_ = 2.1 + 0.5 * hash(vec2(floor(UV.x / 1.8), seed)); if (UV.y < up_) { c = sheet * mix(0.62, 0.86, s) * (1.0 - 0.25 * smoothstep(0.03, 0.0, fract(x / 0.9) * 0.9)); glow = vec3(0.0); } }
	else if (cover > 0.1 && cover < 0.4 && UV.y > 2.32) { float k = 0.9; c = mix(c, sheet * 0.6, k); glow *= 1.0 - k; }           // painted band over the transom
	if (let < 88) {
		vec2 z; vec2 cell; vec2 dim; if (let < 56) { float hh = min(wide * 0.86 / 7.11, 0.42); dim = vec2(hh * 7.11, hh); z = vec2(UV.x - left - wide * 0.5, UV.y - 1.72); cell = vec2(float(let & 3) * 0.25, float(let >> 2) * 144.0 / 3072.0); }
		else { int k = let - 56; dim = vec2(0.42, 0.63); float cx = place == 0 ? wide * 0.5 : place == 1 ? min(0.34, wide * 0.5) : max(wide - 0.34, wide * 0.5); z = vec2(UV.x - left - cx, UV.y - 1.52); cell = vec2(float(k & 15) / 16.0, (2016.0 + float(k >> 4) * 384.0) / 3072.0); }
		vec2 f = z / dim + 0.5; if (f.x > 0.004 && f.x < 0.996 && f.y > 0.004 && f.y < 0.996) {
			vec2 ext = let < 56 ? vec2(0.25, 144.0 / 3072.0) : vec2(0.0625, 0.125); vec2 su = cell + vec2(f.x, 1.0 - f.y) * ext; vec4 s = textureLod(signs_t, su, clamp(log2(max(px / dim.x * ext.x * 4096.0, 1.0)), 0.0, 5.0));
			if (let < 56) { c = mix(c, vec3(0.80, 0.78, 0.72), s.a); glow = mix(glow, glow * 0.25, s.a); }
			else if (let == 77) { float tube = max(s.r, s.b); float al = s.a * 0.55; c = mix(c, vec3(0.01), al); glow = mix(glow, vec3(0.0), al) + s.rgb * s.rgb * s.a * step(0.5, on) * step(0.004, fract(p992_time * 0.031 + seed * 0.17)) * 900.0 * tube; }
			else { c = mix(c, s.rgb * 0.72, s.a); glow = mix(glow, s.rgb * vec3(1.0, 0.8, 0.55) * 20.0 * lamps, s.a); }
			clear = 1.0 - 0.35 * s.a; }
	}
	// smears and dust low on the glass
	vec4 n4 = vec4(0.5); if (px < 0.02) n4 = textureLod(noise_t, UV / 2.7 + seed * 0.13, max(log2(px / 2.7 * float(textureSize(noise_t, 0).x)), 0.0));
	float dust = smoothstep(0.55, 0.0, UV.y - size.y) * 0.10 + smoothstep(0.62, 0.95, n4.a) * 0.06; c = mix(c, vec3(0.40, 0.37, 0.32), dust); glow *= 1.0 - dust;
	glow *= mix(6.5, 1.0, smoothstep(0.02, 0.5, p992_night));      // by day the eye is on the shade of the arcade, and the picture on the sunlit road
	if (cover > 0.02 && cover < 0.08) glow *= vec3(0.50, 0.33, 0.19);      // the quiet windows of the Design District (design.py): a third of the light, and warmer
	ALBEDO = c * 0.88; EMISSION = clamp(glow, vec3(0.0), vec3(1500.0)); if (broken(EMISSION)) EMISSION = vec3(0.0);
	vec2 wob = (n4.rg - 0.5) * 0.020; vec3 wn = normalize(n + T * wob.x + vec3(0.0, wob.y, 0.0)); NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ROUGHNESS = ro + dust * 0.8; SPECULAR = GLASS * clear * mirror_at(reflect(v, n), w, length(VERTEX)); METALLIC = 0.0;
}
