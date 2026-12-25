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
