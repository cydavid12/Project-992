#[compute]
#version 450
// Tiling 3D noise, made once: r = billowed gradient noise, g,b,a = cells at rising frequency.
layout(local_size_x = 4, local_size_y = 4, local_size_z = 4) in;
layout(rgba8, set = 0, binding = 0) uniform restrict writeonly image3D dst;
layout(push_constant, std430) uniform C { float kind, z0, a, b; } pc;
uvec3 h3(uvec3 v) { v = v * 1664525u + 1013904223u; v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; v ^= v >> 16u; v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; return v; }
vec3 rnd(ivec3 c, int n, uint s) { return vec3(h3(uvec3((c % n + n) % n) + s * 7919u)) / 4294967295.0; }
float cells(vec3 x, int n, uint s) {
	x *= float(n);
	ivec3 i = ivec3(floor(x));
	vec3 f = fract(x);
	float d = 1.0;
	for (int k = 0; k < 27; k++) { ivec3 o = ivec3(k % 3, (k / 3) % 3, k / 9) - 1; vec3 q = vec3(o) + rnd(i + o, n, s) - f; d = min(d, dot(q, q)); }
	return 1.0 - sqrt(d);
}
float grad(vec3 x, int n, uint s) {
	x *= float(n);
	ivec3 i = ivec3(floor(x));
	vec3 f = fract(x), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	float v[8];
	for (int k = 0; k < 8; k++) { ivec3 o = ivec3(k & 1, (k >> 1) & 1, k >> 2); v[k] = dot(normalize(rnd(i + o, n, s) * 2.0 - 1.0), f - vec3(o)); }
	return mix(mix(mix(v[0], v[1], u.x), mix(v[2], v[3], u.x), u.y), mix(mix(v[4], v[5], u.x), mix(v[6], v[7], u.x), u.y), u.z);
}
void main() {
	ivec3 g = ivec3(gl_GlobalInvocationID) + ivec3(0, 0, int(pc.z0));
	if (g.z >= imageSize(dst).z) return;
	vec3 x = (vec3(g) + 0.5) / vec3(imageSize(dst));
	vec4 o;
	if (pc.kind < 0.5) {
		float f = 0.0, a = 1.0, t = 0.0;
		for (int k = 0; k < 5; k++) { f += a * grad(x, 4 << k, uint(k)); t += a; a *= 0.55; }
		f = clamp(f / t * 1.6 + 0.5, 0.0, 1.0);
		float w0 = cells(x, 4, 11u), w1 = cells(x, 8, 12u), w2 = cells(x, 16, 13u), w3 = cells(x, 32, 14u);
		float bil = w0 * 0.625 + w1 * 0.25 + w2 * 0.125;
		o = vec4(clamp((f - (bil - 1.0)) / (2.0 - bil), 0.0, 1.0), w1 * 0.625 + w2 * 0.25 + w3 * 0.125, f, w0);
		o.r = clamp(mix(f, bil, 0.45) * 1.25 - 0.1, 0.0, 1.0);
	} else {
		float w0 = cells(x, 3, 21u), w1 = cells(x, 6, 22u), w2 = cells(x, 12, 23u);
		o = vec4(w0 * 0.55 + w1 * 0.3 + w2 * 0.15, clamp(grad(x, 4, 31u) + 0.5 * grad(x, 8, 32u) + 0.5, 0.0, 1.0), w1, w2);
	}
	imageStore(dst, g, o);
}
