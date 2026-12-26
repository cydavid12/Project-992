#[compute]
#version 450
// The far picture smeared up and down as waves smear it, four strengths, so one or two reads per water pixel give an unbroken column instead of five copies of every lamp.
// Runs only after a new mirror picture. pc: 0 copies; 1 to 3 take the level before it. Standard deviations about 1.2, 3.6 and 11 degrees.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D from;
layout(set = 0, binding = 1, rgba16f) uniform restrict writeonly image2D to;
layout(push_constant, std430) uniform PC { int level; int a, b, c; } pc;
void main() {
	ivec2 p = ivec2(gl_GlobalInvocationID.xy), M = imageSize(to); if (any(greaterThanEqual(p, M))) return; vec2 u = (vec2(p) + .5) / vec2(M);
	if (pc.level == 0) { imageStore(to, p, vec4(clamp(textureLod(from, u, 0.0).rgb, 0.0, 6e4), 1)); return; }
	float side = float(M.y) / 304.0, up = float[](0.0, 2.0, 5.0, 15.0)[pc.level] * side; vec3 s = vec3(0); float all = 0.0;
	for (int i = -6; i <= 6; i++) { float w = exp(-.5 * float(i * i) / 7.0); vec2 q = u + vec2(float((i & 1) * 2 - 1) * .18 * float(pc.level), float(i)) * vec2(up * .25, up) / vec2(M); s += w * textureLod(from, q, 0.0).rgb; all += w; }
	imageStore(to, p, vec4(s / all, 1));
}
