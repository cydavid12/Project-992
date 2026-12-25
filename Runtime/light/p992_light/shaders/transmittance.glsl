#[compute]
#version 450
layout(local_size_x = 8, local_size_y = 8) in;
#include "atmo_common.glslinc"
layout(rgba16f, set = 0, binding = 1) uniform restrict writeonly image2D dst;
void main() {
	vec2 size = vec2(imageSize(dst)), u = vec2(gl_GlobalInvocationID.xy) / (size - 1.0);
	float x = u.x * 2.0 - 1.0, mu = sign(x) * x * x, r = RG + 1.0 + u.y * u.y * (RT - RG - 2.0);
	vec3 od = vec3(0.0);
	float D = exit_top(r, mu);
	const float N = 64.0;
	for (float i = 0.0; i < N; i++) {
		float a = i / N, b = (i + 1.0) / N, m = (i + 0.5) / N, s = m * m * D;
		vec3 sr, sm, e;
		air(sqrt(r * r + s * s + 2.0 * r * mu * s) - RG, sr, sm, e);
		od += e * (b * b - a * a) * D;
	}
	// The disc is half a degree wide: it fades across the horizon.
	float mh = -sqrt(max(0.0, 1.0 - RG * RG / (r * r)));
	float vis = smoothstep(-0.0046, 0.0046, mu - mh);
	imageStore(dst, ivec2(gl_GlobalInvocationID.xy), vec4(exp(-od) * vis, 1.0));
}
