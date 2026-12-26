#[compute]
#version 450
// Tiles of 16 x 16 pixels for the lens, in two steps. Step 1 (size.w = 0): longest movement of the tile (xy, pixels a frame), slowest speed (z), and whether the
// far road that heat haze bends may lie in it (w). Step 2 (size.w = 1, binding 0 is the result of step 1): the same over the 3 x 3 tiles around, so that the
// lens reads ONE texel a pixel instead of nine. z then says how the blur may be made: 0 nothing moves, 1 everything moves alike (road, sky), 2 mixed (edge of a car).
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D vel_t;
layout(set = 0, binding = 1) uniform sampler2D depth_t;
layout(rgba16f, set = 0, binding = 2) uniform restrict writeonly image2D dst;
layout(push_constant, std430) uniform C { mat4 reproject; vec4 size; vec4 look; vec4 look2; } c;
vec2 velocity(ivec2 p) {
	vec2 v = texelFetch(vel_t, p, 0).xy;
	if (v.x > -0.99 || v.y > -0.99) return v;
	vec2 uv = (vec2(p) + 0.5) / c.size.xy;
	vec4 q = c.reproject * vec4(uv * 2.0 - 1.0, max(texelFetch(depth_t, p, 0).r, 1e-7), 1.0);
	return uv - (q.xy / q.w * 0.5 + 0.5);
}
void gather(ivec2 at) {
	ivec2 last = textureSize(vel_t, 0) - 1;
	vec4 near[9];
	vec2 m = vec2(0.0);
	float slow = 1e9, far = 0.0;
	for (int i = 0; i < 9; i++) {
		near[i] = texelFetch(vel_t, clamp(at + ivec2(i % 3, i / 3) - 1, ivec2(0), last), 0);
		if (dot(near[i].xy, near[i].xy) > dot(m, m)) m = near[i].xy;
		slow = min(slow, near[i].z);
		far = max(far, near[i].w);
	}
	float len = length(m) * c.size.z, kind = len > 0.75 ? (slow > 0.6 * length(m) ? 1.0 : 2.0) : 0.0;
	if (kind == 1.0) for (int i = 0; i < 9; i++) if (dot(near[i].xy, m) < 0.94 * length(near[i].xy) * length(m)) kind = 2.0;   // other directions by more than 20 degrees
	imageStore(dst, at, vec4(m, kind, far));
}
void main() {
	ivec2 at = ivec2(gl_GlobalInvocationID.xy), t = at * 16;
	if (t.x >= int(c.size.x) || t.y >= int(c.size.y)) return;
	if (c.size.w > 0.5) { gather(at); return; }
	vec2 best = vec2(0.0);
	float slow = 1e9, far = 0.0;
	for (int i = 0; i < 16; i++) {
		ivec2 p = min(t + ivec2(i % 4, i / 4) * 4 + 2, ivec2(c.size.xy) - 1);
		vec2 v = velocity(p) * c.size.xy;
		float l = dot(v, v);
		if (l > dot(best, best)) best = v;
		slow = min(slow, l);
		if (c.look2.w > 0.0) { float z = texelFetch(depth_t, p, 0).r; if (z > 1e-7 && z < c.look2.w) far = 1.0; }   // look2.w: depth 60 m away; 0 when there is no haze
	}
	imageStore(dst, at, vec4(best, sqrt(slow), far));
}
