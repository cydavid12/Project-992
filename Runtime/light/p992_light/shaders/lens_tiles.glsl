#[compute]
#version 450
// Longest screen movement in every 16 x 16 tile, for motion blur.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D vel_t;
layout(set = 0, binding = 1) uniform sampler2D depth_t;
layout(rg16f, set = 0, binding = 2) uniform restrict writeonly image2D dst;
layout(push_constant, std430) uniform C { mat4 reproject; vec4 size; vec4 look; vec4 look2; } c;
vec2 velocity(ivec2 p) {
	vec2 v = texelFetch(vel_t, p, 0).xy;
	if (v.x > -0.99 || v.y > -0.99) return v;
	vec2 uv = (vec2(p) + 0.5) / c.size.xy;
	vec4 q = c.reproject * vec4(uv * 2.0 - 1.0, max(texelFetch(depth_t, p, 0).r, 1e-7), 1.0);
	return uv - (q.xy / q.w * 0.5 + 0.5);
}
void main() {
	ivec2 t = ivec2(gl_GlobalInvocationID.xy) * 16;
	if (t.x >= int(c.size.x) || t.y >= int(c.size.y)) return;
	vec2 best = vec2(0.0);
	for (int i = 0; i < 16; i++) {
		vec2 v = velocity(min(t + ivec2(i % 4, i / 4) * 4 + 2, ivec2(c.size.xy) - 1)) * c.size.xy;
		if (dot(v, v) > dot(best, best)) best = v;
	}
	imageStore(dst, t / 16, vec4(best, 0.0, 0.0));
}
