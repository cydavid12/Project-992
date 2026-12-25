#[compute]
#version 450
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rgba16f) uniform restrict readonly image2DArray a;
layout(set = 0, binding = 1, rgba16f) uniform restrict writeonly image2DArray b;
void main() { ivec3 p = ivec3(gl_GlobalInvocationID); if (any(greaterThanEqual(p.xy, imageSize(b).xy))) return; ivec2 q = p.xy * 2;
	imageStore(b, p, .25 * (imageLoad(a, ivec3(q, p.z)) + imageLoad(a, ivec3(q + ivec2(1, 0), p.z)) + imageLoad(a, ivec3(q + ivec2(0, 1), p.z)) + imageLoad(a, ivec3(q + ivec2(1, 1), p.z)))); }
