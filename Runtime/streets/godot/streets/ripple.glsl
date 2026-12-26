#[compute]
#version 450
// Shallow water in puddles, linear waves at 0.6 m/s (gravity over some 3 cm). r: height in metres, g: height one step ago. Tyres are swept from their last place to this one, so a fast
// wheel leaves a line and not dots: water is driven out under the tread and piled up beside and before it.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rg16f) uniform restrict readonly image2D A; layout(set = 0, binding = 1, rg16f) uniform restrict writeonly image2D B;
struct Tyre { vec4 way; vec4 speed; }; layout(set = 0, binding = 2, std430) restrict readonly buffer W { Tyre tyre[]; };
layout(push_constant, std430) uniform PC { vec2 corner; ivec2 shift; float dx, dt; int n; int pad; } pc;
vec2 at(ivec2 p) { p += pc.shift; return any(lessThan(p, ivec2(0))) || any(greaterThanEqual(p, imageSize(A))) ? vec2(0) : imageLoad(A, p).rg; }
void main() {
	ivec2 p = ivec2(gl_GlobalInvocationID.xy), M = imageSize(B); vec2 s = at(p); float lap = .5 * (at(p + ivec2(1, 0)).r + at(p - ivec2(1, 0)).r + at(p + ivec2(0, 1)).r + at(p - ivec2(0, 1)).r) + .25 * (at(p + ivec2(1, 1)).r + at(p + ivec2(-1, 1)).r + at(p + ivec2(1, -1)).r + at(p - ivec2(1, 1)).r) - 3.0 * s.r;
	float c = min(.6 * pc.dt / pc.dx, .6), h = s.r + (s.r - s.g) * exp(-1.8 * pc.dt) + c * c * lap; vec2 w = pc.corner + (vec2(p) + .5) * pc.dx;
	for (int i = 0; i < pc.n; i++) {
		vec4 q = tyre[i].way; vec2 d = q.zw - q.xy; float len = max(length(d), .001), run = smoothstep(.5, 6.0, tyre[i].speed.x); vec2 f = d / len, r = w - q.zw; float x = dot(r, f), y = abs(dot(r, vec2(-f.y, f.x))), on = smoothstep(-len - .12, -len, x) * smoothstep(.16, .04, x);
		h = mix(h, -.016 * run, on * smoothstep(.20, .12, y)); h = mix(h, .010 * run, .8 * on * smoothstep(.12, .24, y) * smoothstep(.46, .30, y)); h += .006 * run * smoothstep(.14, .0, abs(x - .26)) * smoothstep(.24, .1, y);
	}
	vec2 e = min(vec2(p), vec2(M - 1 - p)); h = clamp(h * smoothstep(0.0, 10.0, min(e.x, e.y)), -.03, .03); imageStore(B, p, vec4(h, s.r, 0, 0));
}
