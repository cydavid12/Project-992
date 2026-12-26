// Looks of all traffic. COLOR: r material number, g sky visibility, a height above the road / 3.6 m. Per car: instance uniforms, so equal cars are drawn together.
uniform vec4 base_rough[128];          // rgb, roughness
uniform vec4 lit_power[128];           // rgb when lit, radiance
uniform vec4 look[128];                // metal, coat, mode, lamp channel
uniform sampler2D letters : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D marks : filter_linear_mipmap_anisotropic, repeat_disable;          // plate letters, emblems, names (export/lines.py)
uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;            // r mottle, g streaks, ba slope of the slight waves in painted panels
uniform sampler2DArray lines : filter_linear_mipmap_anisotropic, repeat_disable;      // per kind: rg slope of pressed shapes, b shade, a distance to the next panel gap
uniform vec4 box[40];                  // per kind: rear end, length, height, half width (metres, forward from the middle between the axles)
uniform vec4 mark_at[40];              // per kind: height of the rear emblem; name: x, height, size
uniform vec4 mark_too[40];             // per kind: height of the front emblem; 1 = the lines hold the left flank instead of the roof
instance uniform vec4 paint = vec4(0.36, 0.37, 0.38, 0.45);      // rgb linear, metallic share
instance uniform vec4 accent = vec4(0.3, 0.3, 0.3, 0.0);         // rgb linear, a: row of the plate style
instance uniform vec4 lamps_a = vec4(0.0);                       // head, drl, tail, brake
instance uniform vec4 lamps_b = vec4(0.0);                       // turn left, turn right, reverse, inside + sign
instance uniform vec4 state = vec4(0.05, 0.0, 0.5, 0.0);         // dirt, wet, seed, beacon
instance uniform vec4 more = vec4(0.0);                          // number of the kind, age 0..1, second seed
instance uniform vec4 roll = vec4(0.0);                          // wheel angle front, rear (rad), steering (rad, + left), people: 0 none, 1 driver, 2 and a passenger. A bike without a rider stands on its side stand, its bar turned by roll.z
varying float v_arch;                  // share of light that reaches this point of a wheel inside its arch
// COLOR.b, a whole number: 0 body, 1 front wheel, 2 rear wheel, 3 driver, 4 passenger, 5 something only some cars carry, 6 side stand, 7 fork and bar of a bike, 8 its front wheel. A wheel's UV holds its centre: whole centimetres across plus height as the fraction, metres along.
float whole_car(inout vec3 p, inout vec3 n, float code, vec2 at) {
	int part = int(code * 255.0 + 0.5); float open = 1.0;
	if (part == 0) return open;
	if (part == 5) { if (fract(state.z * 5.17) > 0.4) p = vec3(0.0, 0.3, 0.0); return open; }      // a tool chest or a ladder: not every car has one
	if (part == 6) { if (roll.w > 0.5) p = vec3(0.0, 0.3, 0.0); return open; }
	if (part > 2 && part < 6) { if (roll.w < float(part) - 2.5) p = vec3(0.0, 0.3, 0.0); return open; }
	vec3 c = vec3(floor(at.x) * 0.01, fract(at.x), at.y);
	if (part > 6 && roll.w < 0.5) {          // parked: fork, bar and wheel turn together about the raked steering axis, 24 degrees
		const vec3 ax = vec3(0.0, 0.9135, 0.4067); float s = sin(roll.z), k = cos(roll.z); c.z += 0.03; p -= c; p = p * k + cross(ax, p) * s + ax * dot(ax, p) * (1.0 - k) + c; n = n * k + cross(ax, n) * s + ax * dot(ax, n) * (1.0 - k); return part == 8 ? 0.6 : open; }
	if (part == 7) return open;
	if (part == 8) part = 1;
	float a = -(part == 1 ? roll.x : roll.y), s = sin(a), k = cos(a); p -= c;
	p.yz = vec2(p.y * k - p.z * s, p.y * s + p.z * k); n.yz = vec2(n.y * k - n.z * s, n.y * s + n.z * k); open = mix(1.0, 0.25, smoothstep(0.35, 0.95, p.y / max(c.y, 0.1)));
	if (part == 1) { s = sin(roll.z); k = cos(roll.z); p.xz = vec2(p.x * k + p.z * s, p.z * k - p.x * s); n.xz = vec2(n.x * k + n.z * s, n.z * k - n.x * s); }
	p += c; return open;
}
varying vec3 v_pos;
varying flat int v_id;        // whole number per triangle: interpolated, it can leave the table on sliver triangles
float h13(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }
float h11(float x) { return fract(sin(x * 127.1 + 11.7) * 43758.5453); }
// American plates are 12 by 6 inches, European and Gulf ones 520 by 110 mm, Japanese 330 by 165. Florida wants none in front, so most noses go without.
void plate_size(inout vec3 p, vec2 uv) {
	if (accent.a < 0.5) { if (p.z < 0.0 && fract(state.z * 3.77) > 0.12) p = vec3(0.0, 0.3, 0.0); return; }
	bool jp = accent.a > 1.5 && accent.a < 2.5; p.x *= jp ? 1.08 : 1.705; p.y += (0.5 - uv.y) * (jp ? 0.013 : -0.042);
}
float level(int ch) {
	if (ch == 1) return lamps_a.x; if (ch == 2) return lamps_a.y; if (ch == 3) return lamps_a.z; if (ch == 4) return lamps_a.w; if (ch == 5) return lamps_b.x; if (ch == 6) return lamps_b.y;
	if (ch == 7) return lamps_b.z; if (ch == 8 || ch == 9) return lamps_b.w; if (ch == 10) return state.w; if (ch == 11) return max(lamps_a.z * 0.32, lamps_a.w); return 0.0; }
// One invented text: the row picks the style, the car's seed the text.
float ink(float row, vec2 uv) { uv = clamp(uv, 0.004, 0.996); return texture(letters, vec2((floor(state.z * 7.999) + uv.x) / 8.0, (5.0 - row + uv.y) / 6.0)).r; }
// Share of the pixel that a line of half width w covers, d from its middle: thin lines grow pale with distance instead of flickering.
float line(float d, float w, float px) { return (clamp(d + px * 0.5, -w, w) - clamp(d - px * 0.5, -w, w)) / px; }
float ink2(vec2 at, vec2 size, vec2 uv) { uv = clamp(uv, 0.01, 0.99); return texture(marks, (at + uv * size) / 1024.0).r; }
// American plate: three letters or digits, a small sun, three more; the county below. x ink, y sun, z which kind of plate.
vec3 plate_us(vec2 uv) {
	float kind = h11(more.z * 91.0 + 3.0); vec2 q = vec2(uv.x * 304.8, uv.y * 152.4); vec3 o = vec3(0.0, 0.0, kind);
	if (q.y > 40.0 && q.y < 108.0) { float x = (q.x - 14.0) / 34.6; float g = x > 4.5 ? x - 1.0 : x; int i = int(floor(g)); 
		if (x > 0.0 && i < 7 && i >= 0 && x < 8.0 && !(x > 3.5 && x < 4.5)) { bool digit = i == 2 || i == 3 ? h11(more.z * 17.0) > 0.5 : i > 3 && !(i == 6 && h11(more.z * 23.0) > 0.5); float r = h11(more.z * 311.0 + float(i) * 7.31); int c = digit ? 26 + int(r * 9.99) : int(r * 25.99); o.x = ink2(vec2(float(c % 16) * 64.0, float(c / 16) * 112.0), vec2(64.0, 112.0), vec2(fract(x > 4.5 ? g - 0.5 + 0.5 : g), (q.y - 40.0) / 68.0)); } }
	else if (q.y > 122.0 && q.y < 140.0 && q.x > 95.0 && q.x < 210.0) o.x = ink2(vec2(floor(h11(more.z * 53.0) * 3.99) * 256.0, 640.0), vec2(256.0, 48.0), vec2((q.x - 95.0) / 115.0, (q.y - 122.0) / 18.0));
	vec2 e = min(q, vec2(304.8, 152.4) - q); o.x = max(o.x, 1.0 - smoothstep(2.0, 3.2, min(e.x, e.y))); vec2 b = abs(vec2(abs(q.x - 152.4) - 89.0, min(abs(q.y - 14.0), abs(q.y - 138.0)))); o.x = max(o.x, 1.0 - smoothstep(3.0, 4.0, length(b)));
	o.y = 1.0 - smoothstep(13.0, 14.5, length(q - vec2(152.4 + 17.3, 74.0))); return o; }
