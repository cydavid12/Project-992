shader_type spatial;
// Sparks of torn metal: short bright strokes along their flight, bouncing once, gone within a second. Instance data as in crash_bits; COLOR.r is the life in seconds.
render_mode world_vertex_coords, unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform float now = 0.0;
varying vec4 c;
vec3 place(vec3 v, float h, float t) { float g = 9.81, t1 = (v.y + sqrt(max(v.y * v.y + 2.0 * g * h, 0.0))) / g; float y = t < t1 ? h + v.y * t - 0.5 * g * t * t : max(0.45 * (g * t1 - v.y) * (t - t1) - 0.5 * g * (t - t1) * (t - t1), 0.0); return vec3(v.x * (t - 0.5 * t * t * 0.5), y - h, v.z * (t - 0.25 * t * t)); }
void vertex() {
	vec3 at = MODEL_MATRIX[3].xyz, v = INSTANCE_CUSTOM.xyz; float t = now - INSTANCE_CUSTOM.w, life = max(COLOR.r, 0.01), h = COLOR.a * 2.0; vec3 p = at + place(v, h, max(t, 0.0)), q = at + place(v, h, max(t - 0.022, 0.0)), eye = CAMERA_POSITION_WORLD;
	vec3 side = cross(p - q + 1e-5, eye - p); side /= max(length(side), 1e-6); float far = distance(eye, p), least = far * 1.6 / (VIEWPORT_SIZE.x * PROJECTION_MATRIX[0][0]), wide = max(0.004, least); float u = clamp(t / life, 0.0, 1.0);
	VERTEX = t < 0.0 || t > life ? vec3(0.0, -9000.0, 0.0) : mix(q, p, UV.y) + side * (UV.x - 0.5) * 2.0 * wide; c = vec4(mix(vec3(14.0, 8.5, 3.6), vec3(6.0, 1.3, 0.12), u) * (1.0 - u * u) * (0.004 / wide), 1.0);
}
void fragment() { float a = 1.0 - abs(UV.x - 0.5) * 2.0; ALBEDO = c.rgb; ALPHA = a * smoothstep(0.0, 0.5, UV.y); }
