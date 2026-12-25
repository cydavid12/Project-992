#[compute]
#version 450
// The camera in scene light, before anti-aliasing and tone mapping: shutter blur per object, white balance, response of real film.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D vel_t;
layout(set = 0, binding = 1) uniform sampler2D depth_t;
layout(set = 0, binding = 2) uniform sampler2D tile_t;
layout(set = 0, binding = 3) uniform sampler2D src;
layout(rgba16f, set = 0, binding = 4) uniform restrict writeonly image2D dst;
layout(push_constant, std430) uniform C { mat4 reproject; vec4 size; vec4 look; vec4 look2; } c;
// size: picture, shutter as a share of the frame gap, near plane.  look: white balance rgb, film amount.  look2: film exposure stops, frame seed, samples, colour strength (negative: copy back)
vec2 velocity(ivec2 p) {
	vec2 v = texelFetch(vel_t, p, 0).xy;
	if (v.x > -0.99 || v.y > -0.99) return v;
	vec2 uv = (vec2(p) + 0.5) / c.size.xy;
	vec4 q = c.reproject * vec4(uv * 2.0 - 1.0, max(texelFetch(depth_t, p, 0).r, 1e-7), 1.0);
	return uv - (q.xy / q.w * 0.5 + 0.5);
}
float table(float e, vec3 a, vec3 b) {   // values at -4 -2 0 | 1.5 3 5 stops from middle grey
	if (e < -2.0) return mix(a.x, a.y, clamp((e + 4.0) * 0.5, 0.0, 1.0));
	if (e < 0.0) return mix(a.y, a.z, (e + 2.0) * 0.5);
	if (e < 1.5) return mix(a.z, b.x, e / 1.5);
	if (e < 3.0) return mix(b.x, b.y, (e - 1.5) / 1.5);
	return mix(b.y, b.z, clamp((e - 3.0) * 0.5, 0.0, 1.0));
}
// Same numbers as Effects/camera_look.py film(): what AgX loses in colour and light against 13 raw photographs.
vec3 film(vec3 x, float k) {
	float Y = max(dot(x, vec3(0.2126, 0.7152, 0.0722)), 1e-7), hi = max(x.r, max(x.g, x.b)), lo = min(x.r, min(x.g, x.b)), s = clamp((hi - lo) / max(hi, 1e-7), 0.0, 1.0);
	float e = log2(Y / 0.18), col = 1.0 + k * table(e, vec3(-0.3, 0.2, 0.15), vec3(0.7, 1.3, 1.0)) * pow(1.0 - s, 0.55);
	return max(Y + (x - Y) * col, vec3(0.0)) * exp2(k * table(e, vec3(0.0), vec3(0.1, 0.65, 0.6)));
}
// One broken pixel would spread through the blur, the temporal filter's memory and the glow. Infinite light stays bright, NaN goes dark. By the bits: Metal's fast math removes isnan.
vec3 sane(vec3 c) {
	if ((floatBitsToUint(c.r + c.g + c.b) & 0x7f800000u) != 0x7f800000u) return c;
	uvec3 u = floatBitsToUint(c);
	for (int i = 0; i < 3; i++) c[i] = u[i] == 0x7f800000u ? 65000.0 : (u[i] & 0x7f800000u) == 0x7f800000u ? 0.0 : c[i];
	return c;
}
void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy), N = ivec2(c.size.xy);
	if (px.x >= N.x || px.y >= N.y) return;
	vec4 was = texelFetch(src, px, 0);   // alpha is the engine's mask for FSR 2 and MetalFX: 1 means "ignore the past here". Writing 1 switched their anti-aliasing off everywhere.
	vec3 col = sane(was.rgb);
	if (c.look2.w < 0.0) { imageStore(dst, px, was); return; }
	if (c.size.z > 0.0) {
		vec2 m = vec2(0.0);
		ivec2 t = px / 16, tn = textureSize(tile_t, 0) - 1;
		for (int i = 0; i < 9; i++) { vec2 v = texelFetch(tile_t, clamp(t + ivec2(i % 3, i / 3) - 1, ivec2(0), tn), 0).xy; if (dot(v, v) > dot(m, m)) m = v; }
		m *= c.size.z;
		float ml = length(m);
		if (ml > 0.75) {
			m *= min(1.0, 48.0 * c.size.y / 1080.0 / ml);
			float z0 = max(texelFetch(depth_t, px, 0).r, 1e-7), v0 = max(length(velocity(px) * c.size.xy) * c.size.z, 0.5);
			float j = fract(52.9829189 * fract(dot(vec2(px) + c.look2.y * 5.588238, vec2(0.06711056, 0.00583715)))) - 0.5;
			vec3 sum = col / v0;
			float w = 1.0 / v0;
			int n = int(c.look2.z);
			for (int i = 0; i < n; i++) {
				float k = (float(i) + 0.5 + j) / float(n) - 0.5;
				ivec2 q = clamp(ivec2(vec2(px) + 0.5 + m * k), ivec2(0), N - 1);
				float z = max(texelFetch(depth_t, q, 0).r, 1e-7), v = max(length(velocity(q) * c.size.xy) * c.size.z, 0.5), d = abs(k) * length(m);
				// Depth is reversed: larger is nearer. A nearer sample smears over us if it moves far enough; one behind shows only if we move.
				float rel = (z - z0) / max(z, z0), front = clamp(0.5 + rel * 20.0, 0.0, 1.0), a = front * clamp(1.0 + (v * 0.5 - d), 0.0, 1.0) / v + (1.0 - front) * clamp(1.0 + (v0 * 0.5 - d), 0.0, 1.0) / v0;
				sum += sane(texelFetch(src, q, 0).rgb) * a;
				w += a;
			}
			col = sum / w;
		}
	}
	col *= c.look.rgb;
	col = film(col * exp2(c.look2.x), c.look.w);
	float Y = dot(col, vec3(0.2126, 0.7152, 0.0722));
	// Cameras render open sky deeper than it is; the pictures we are judged by all do. Only clear blues get the extra.
	float blue = clamp((col.b - max(col.r, col.g)) / max(col.b, 1e-6) * 2.5, 0.0, 1.0);
	col = max(Y + (col - Y) * mix(c.look2.w, c.look2.w * 1.35, blue), vec3(0.0));
	// Shoulder far above display white: lamps a thousand times brighter than their surroundings leave the anti-aliasing nothing to average, and
	// their outline comes out as stairs. 12 still clips to white and still feeds the glare.
	float hi = max(col.r, max(col.g, col.b));
	if (hi > 3.0) col *= (3.0 + 9.0 * (1.0 - exp((3.0 - hi) / 9.0))) / hi;
	imageStore(dst, px, vec4(col, was.a));
}
