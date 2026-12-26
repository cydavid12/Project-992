#[compute]
#version 450
// The light meter: how bright are the things around and ahead of the car, as a share of what an open field would show? One group, 768 points, no picture written.
// Sky and our own car are left out, so neither a bright gap between towers nor silver paint decides. Read back by air_effect.gd, used by P992Light.eye_stops().
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D src;
layout(set = 0, binding = 1) uniform sampler2D depth_t;
layout(set = 0, binding = 2, std430) restrict writeonly buffer Out { vec4 o; };   // sum of weight x log2(kcd/m2), sum of weights, points used, 1
layout(push_constant, std430) uniform C { mat4 to_world; vec4 size; } c;          // clip to view rays; picture size, kcd/m2 to picture value
shared vec3 part[64];
void main() {
	vec3 a = vec3(0.0);
	for (int i = 0; i < 12; i++) {
		// a grid of 32 x 24 points, every second row moved by half a step
		vec2 g = vec2(gl_LocalInvocationID.xy) * vec2(4.0, 3.0) + vec2(float(i % 4), float(i / 4));
		vec2 uv = vec2((g.x + 0.25 + 0.5 * mod(g.y, 2.0)) / 32.0, mix(0.12, 0.98, (g.y + 0.5) / 24.0));
		ivec2 px = clamp(ivec2(uv * c.size.xy), ivec2(0), ivec2(c.size.xy) - 1);
		float z = texelFetch(depth_t, px, 0).r;
		if (z <= 0.0) continue;
		vec4 w = c.to_world * vec4(uv * 2.0 - 1.0, z, 1.0);
		float d = length(w.xyz / w.w);
		if (d < 12.0 && abs(uv.x - 0.5) < 0.24 && uv.y > 0.42) continue;   // the Porsche
		float Y = dot(texelFetch(src, px, 0).rgb, vec3(0.2126, 0.7152, 0.0722)) / max(c.size.z, 1e-9);
		if (!(Y >= 0.0) || Y > 1e9) continue;
		float k = min(1.0, 35.0 / d);   // what is near counts most, a far lit crossing little
		a += vec3(k * log2(max(Y, 1e-7)), k, 1.0);
	}
	part[gl_LocalInvocationIndex] = a;
	barrier();
	if (gl_LocalInvocationIndex != 0u) return;
	vec3 s = vec3(0.0);
	for (int i = 0; i < 64; i++) s += part[i];
	o = vec4(s, 1.0);
}
