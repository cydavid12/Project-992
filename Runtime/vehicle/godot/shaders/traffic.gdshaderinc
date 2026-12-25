// Looks of all traffic. COLOR: r material number, g sky visibility, a height above the road / 3.6 m. Per car: instance uniforms, so equal cars are drawn together.
uniform vec4 base_rough[128];          // rgb, roughness
uniform vec4 lit_power[128];           // rgb when lit, radiance
uniform vec4 look[128];                // metal, coat, mode, lamp channel
uniform sampler2D letters : filter_linear_mipmap_anisotropic, repeat_disable;
instance uniform vec4 paint = vec4(0.36, 0.37, 0.38, 0.45);      // rgb linear, metallic share
instance uniform vec4 accent = vec4(0.3, 0.3, 0.3, 0.0);         // rgb linear, a: row of the plate style
instance uniform vec4 lamps_a = vec4(0.0);                       // head, drl, tail, brake
instance uniform vec4 lamps_b = vec4(0.0);                       // turn left, turn right, reverse, inside + sign
instance uniform vec4 state = vec4(0.05, 0.0, 0.5, 0.0);         // dirt, wet, seed, beacon
instance uniform vec4 roll = vec4(0.0);                          // wheel angle front, rear (rad), steering (rad, + left), people: 0 none, 1 driver, 2 and a passenger
instance uniform float crumple = 0.0;                            // 0 whole .. 1 nose folded. No extra pass: the vertex moves, one lamp goes dark.
// Folded nose (-Z is ahead): the last metre goes back unevenly, more on one side, and the hood buckles. Wheels and people stay.
void crumple_at(inout vec3 p, inout vec3 n, float code) {
	if (crumple <= 0.001 || code > 0.002) return;
	float f = 1.0 - smoothstep(-2.25, -1.05, p.z); if (f <= 0.0) return;
	float side = state.z < 0.5 ? p.x : -p.x; vec2 w = sin(p.xy * vec2(9.0, 13.0) + state.z * 40.0);
	p.z += crumple * f * (0.30 + 0.16 * side + 0.05 * (w.x + w.y));
	p.y += crumple * 0.13 * f * (1.0 - f) * 4.0 * smoothstep(0.60, 0.85, p.y) - crumple * 0.03 * f;
	n = normalize(n + crumple * f * 0.5 * vec3(w.y, w.x, 0.0));
}
varying float v_arch;                  // share of light that reaches this point of a wheel inside its arch
// COLOR.b, a whole number: 0 body, 1 front wheel, 2 rear wheel, 3 driver, 4 passenger. A wheel's UV holds its centre: whole centimetres across plus height as the fraction, metres along.
float whole_car(inout vec3 p, inout vec3 n, float code, vec2 at) {
	int part = int(code * 255.0 + 0.5); float open = 1.0;
	if (part == 0) return open;
	if (part > 2) { if (roll.w < float(part) - 2.5) p = vec3(0.0, 0.3, 0.0); return open; }
	vec3 c = vec3(floor(at.x) * 0.01, fract(at.x), at.y); float a = -(part == 1 ? roll.x : roll.y), s = sin(a), k = cos(a); p -= c;
	p.yz = vec2(p.y * k - p.z * s, p.y * s + p.z * k); n.yz = vec2(n.y * k - n.z * s, n.y * s + n.z * k); open = mix(1.0, 0.25, smoothstep(0.35, 0.95, p.y / max(c.y, 0.1)));
	if (part == 1) { s = sin(roll.z); k = cos(roll.z); p.xz = vec2(p.x * k + p.z * s, p.z * k - p.x * s); n.xz = vec2(n.x * k + n.z * s, n.z * k - n.x * s); }
	p += c; return open;
}
varying vec3 v_pos;
varying flat int v_id;        // whole number per triangle: interpolated, it can leave the table on sliver triangles
float h13(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }
float vnoise(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(h13(i), h13(i + vec3(1, 0, 0)), f.x), mix(h13(i + vec3(0, 1, 0)), h13(i + vec3(1, 1, 0)), f.x), f.y), mix(mix(h13(i + vec3(0, 0, 1)), h13(i + vec3(1, 0, 1)), f.x), mix(h13(i + vec3(0, 1, 1)), h13(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
float level(int ch) {
	if (ch == 1) return lamps_a.x; if (ch == 2) return lamps_a.y; if (ch == 3) return lamps_a.z; if (ch == 4) return lamps_a.w; if (ch == 5) return lamps_b.x; if (ch == 6) return lamps_b.y;
	if (ch == 7) return lamps_b.z; if (ch == 8 || ch == 9) return lamps_b.w; if (ch == 10) return state.w; if (ch == 11) return max(lamps_a.z * 0.32, lamps_a.w); return 0.0; }
// One invented text: the row picks the style, the car's seed the text.
float ink(float row, vec2 uv) { uv = clamp(uv, 0.004, 0.996); return texture(letters, vec2((floor(state.z * 7.999) + uv.x) / 8.0, (5.0 - row + uv.y) / 6.0)).r; }
