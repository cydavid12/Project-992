shader_type spatial;
// A thunderhead far out over the sea or the Everglades, seen only when a flash inside it lights it up. UV.x along the horizon, UV.y down.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
#include "res://cast/shaders/behind.gdshaderinc"
varying vec3 dir;
void vertex() { dir = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD; }
uniform vec3 light = vec3(0.0);
uniform vec2 from = vec2(0.5, 0.6);   // where in the cloud
uniform float seed = 0.0;
float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); vec4 h = fract(sin(vec4(dot(i, vec2(127.1, 311.7)), dot(i + vec2(1, 0), vec2(127.1, 311.7)), dot(i + vec2(0, 1), vec2(127.1, 311.7)), dot(i + vec2(1, 1), vec2(127.1, 311.7)))) * 43758.5453); return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y); }
float lumps(vec2 p) { return n2(p) * 0.5 + n2(p * 2.1 + 7.0) * 0.27 + n2(p * 4.3 + 3.0) * 0.15 + n2(p * 8.9) * 0.08; }
void fragment() {
	vec2 p = vec2(UV.x, 1.0 - UV.y); float w = abs(p.x - 0.5) * 2.0, body = (0.80 - 0.62 * pow(w, 1.6)) * (0.62 + 0.62 * n2(vec2(p.x * 5.0 + seed, 1.0))); vec2 q = p * vec2(9.0, 3.2) + seed;
	float h = lumps(q), g = lumps(q + (from - p) * vec2(0.9, 0.5)); float in_cloud = smoothstep(0.0, 0.10, body - p.y + (h - 0.5) * 0.36);
	float near = exp(-dot((p - from) * vec2(3.6, 1.7), (p - from) * vec2(3.6, 1.7)) * 2.2), relief = clamp(0.62 + (h - g) * 3.2, 0.12, 1.6);
	ALBEDO = light * in_cloud * near * relief * (0.55 + 0.45 * smoothstep(0.0, 0.25, p.y)) * smoothstep(0.0, 0.05, p.y) * smoothstep(1.0, 0.85, w) * through(normalize(dir)) * 8.0; ALPHA = 0.125;
}
