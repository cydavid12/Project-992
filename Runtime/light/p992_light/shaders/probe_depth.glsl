#[compute]
#version 450
// How far away are the houses? 512 depths of one face of a probe picture, counted in 16 steps of distance. The rest is arithmetic on the processor.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D depth_t;
layout(set = 0, binding = 1, std430) restrict buffer B { uint n[16]; } b;
layout(push_constant, std430) uniform C { vec4 part; vec4 lens; } c;      // corner and size of the part looked at (0..1); near, far
void main() {
	vec2 uv = c.part.xy + c.part.zw * (vec2(gl_GlobalInvocationID.xy) + 0.5) / vec2(32.0, 16.0);
	float d = textureLod(depth_t, uv, 0.0).r, m = c.lens.x * c.lens.y / (c.lens.x + d * (c.lens.y - c.lens.x));
	atomicAdd(b.n[int(clamp(log2(max(m, 1.0) * 0.5) * 2.3, 0.0, 15.0))], 1u);
}
