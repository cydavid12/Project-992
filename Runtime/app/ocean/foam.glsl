#[compute]
#version 450
// Foam and its pattern carried by the surface flow. foam: fresh, lace, seconds since the sand was last covered; drift: two pattern clocks (metres moved since renewal)
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D state; layout(set = 0, binding = 1) uniform sampler2D foam0; layout(set = 0, binding = 2) uniform sampler2D drift0;
layout(set = 0, binding = 3, rgba16f) uniform restrict writeonly image2D foam1; layout(set = 0, binding = 4, rgba16f) uniform restrict writeonly image2D drift1;
layout(push_constant, std430) uniform PC { float dt, dx, t, period; vec2 corner; vec2 shift; float reset; float a, b, c; } pc;
float h21(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
vec2 flow(vec2 u) { vec4 s = textureLod(state, u, 0.0); return s.x > .003 ? s.yz / max(s.x, .02) * (1.0 + .35 * s.w) : vec2(0); }
void main() {
	ivec2 p = ivec2(gl_GlobalInvocationID.xy); int M = imageSize(foam1).x; if (any(greaterThanEqual(p, ivec2(M)))) return; vec2 u = (vec2(p) + .5) / float(M); float W = pc.dx * float(textureSize(state, 0).x);
	if (pc.reset > .5) { vec4 s = textureLod(state, u, 0.0); imageStore(foam1, p, vec4(0, 0, s.x > .003 ? 0.0 : 400.0, 0)); imageStore(drift1, p, vec4(0)); return; }
	vec2 v = flow(u), m = flow(u - .5 * pc.dt * v / W), q = u - pc.dt * m / W + pc.shift; vec4 s = textureLod(state, u, 0.0); vec4 f = textureLod(foam0, q, 0.0), d = textureLod(drift0, q, 0.0); float dry = textureLod(foam0, u + pc.shift, 0.0).z;
	vec2 qq = u + pc.shift; if (any(lessThan(qq, vec2(0))) || any(greaterThan(qq, vec2(1)))) { f = vec4(0); d = vec4(0); dry = 400.0; }
	vec2 w = pc.corner + u * W; float air = max(1.15 + .9 * (vn(w * 1.7 + pc.t * .4) + vn(w * .45 - pc.t * .2) - 1.0), .15), src = clamp(max(s.w - .12, 0.0) * air, 0.0, 1.3); bool wet = s.x > .004; float k = exp(-pc.dt / (wet ? 2.4 : 5.0));
	float fresh = min(f.x * k + src * pc.dt * 3.0, 1.0), lace = min(f.y * exp(-pc.dt / (wet ? 20.0 : 5.0)) + f.x * (1.0 - k) * .34 + src * pc.dt * .22, .85); imageStore(foam1, p, vec4(fresh, lace, wet ? 0.0 : min(dry + pc.dt, 400.0), 0));
	d += vec4(m, m) * pc.dt; for (int c = 0; c < 2; c++) { float a = (pc.t + float(c) * pc.period * .5) / pc.period, b = (pc.t - pc.dt + float(c) * pc.period * .5) / pc.period; if (floor(a) != floor(b)) { if (c == 0) d.xy = vec2(0); else d.zw = vec2(0); } } imageStore(drift1, p, d);
}
