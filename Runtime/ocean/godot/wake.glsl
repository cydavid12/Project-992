#[compute]
#version 450
// Waves made by boats: linear deep-water waves on a window around the viewer (Tessendorf's iWave: the vertical derivative as a convolution), so bow
// waves, the V of the wake and its transverse waves follow from the boat's own motion. x: height, y: height one step ago, z: churned foam
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rgba16f) uniform restrict readonly image2D A; layout(set = 0, binding = 1, rgba16f) uniform restrict writeonly image2D B;
layout(set = 0, binding = 2, std430) restrict readonly buffer K { float kern[]; }; struct Boat { vec4 a; vec4 b; };              // x, z, heading x, z; half length, half beam, draught, speed
layout(set = 0, binding = 3, std430) restrict readonly buffer Q { Boat boat[]; };
layout(push_constant, std430) uniform PC { vec2 corner; ivec2 shift; float dt, dx; int boats; float pad; } pc;
vec4 at(ivec2 p) { p += pc.shift; return any(lessThan(p, ivec2(0))) || any(greaterThanEqual(p, imageSize(A))) ? vec4(0) : imageLoad(A, p); }
void main() {
	ivec2 p = ivec2(gl_GlobalInvocationID.xy); int M = imageSize(B).x; if (any(greaterThanEqual(p, ivec2(M)))) return; vec4 s = at(p); float v = 0.0;
	for (int j = -6; j <= 6; j++) for (int i = -6; i <= 6; i++) v += kern[(j + 6) * 13 + i + 6] * at(p + ivec2(i, j)).x;
	float al = .12, d = 1.0 / (1.0 + al * pc.dt), h = (s.x * (2.0 - al * pc.dt) - s.y) * d - 9.81 / pc.dx * pc.dt * pc.dt * d * v, foam = s.z * exp(-pc.dt / 9.0); vec2 w = pc.corner + (vec2(p) + .5) * pc.dx;
	for (int i = 0; i < pc.boats; i++) { Boat b = boat[i]; vec2 r = w - b.a.xy, f = b.a.zw; float x = dot(r, f) / b.b.x, y = dot(r, vec2(-f.y, f.x)) / b.b.y; if (abs(x) > 1.6 || abs(y) > 2.5) continue;
		float hull = smoothstep(1.0, .75, abs(x)) * smoothstep(1.0, .5, abs(y) / (1.0 - .6 * smoothstep(0.0, 1.0, x))), run = smoothstep(.5, 6.0, b.b.w); h = mix(h, -b.b.z * run, hull * .35); foam = max(foam, run * smoothstep(-.7, -1.0, x) * smoothstep(-1.5, -1.1, x) * smoothstep(1.0, .4, abs(y))); foam = max(foam, .7 * run * smoothstep(.15, .0, abs(abs(y) - 1.05)) * smoothstep(1.0, .6, abs(x))); }
	vec2 e = min(vec2(p), vec2(M - 1 - p)); h *= smoothstep(0.0, 24.0, min(e.x, e.y)); imageStore(B, p, vec4(h, s.x, foam, 0));
}
