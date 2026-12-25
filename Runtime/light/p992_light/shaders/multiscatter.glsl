#[compute]
#version 450
layout(local_size_x = 8, local_size_y = 8) in;
#include "atmo_common.glslinc"
layout(rgba16f, set = 0, binding = 1) uniform restrict writeonly image2D dst;
layout(set = 0, binding = 2) uniform sampler2D t_lut;
void main() {
	vec2 size = vec2(imageSize(dst)), u = vec2(gl_GlobalInvocationID.xy) / (size - 1.0);
	float x = u.x * 2.0 - 1.0, mus = sign(x) * x * x, r0 = RG + 1.0 + u.y * u.y * (RT - RG - 2.0);
	vec3 S = vec3(sqrt(max(0.0, 1.0 - mus * mus)), mus, 0.0), Ls = vec3(0.0), Fs = vec3(0.0);
	const int K = 64;
	for (int k = 0; k < K; k++) {
		float i = float(k) + 0.5, th = acos(1.0 - 2.0 * i / float(K)), ph = PI * (1.0 + sqrt(5.0)) * i;
		vec3 V = vec3(sin(th) * cos(ph), cos(th), sin(th) * sin(ph)), T = vec3(1.0);
		bool g = hits(r0, V.y);
		float D = g ? to_ground(r0, V.y) : exit_top(r0, V.y);
		for (float q = 0.0; q < 24.0; q++) {
			float a = q / 24.0, b = (q + 1.0) / 24.0, m = (q + 0.5) / 24.0, dt = (b * b - a * a) * D;
			vec3 P = vec3(0.0, r0, 0.0) + V * m * m * D, sr, sm, e;
			float rr = length(P);
			air(rr - RG, sr, sm, e);
			vec3 st = exp(-e * dt), w = T * (1.0 - st) / max(e, vec3(1e-12)) * (sr + sm);
			Ls += w * textureLod(t_lut, lut_uv(rr - RG, dot(P, S) / rr, vec2(textureSize(t_lut, 0))), 0.0).rgb / (4.0 * PI);
			Fs += w;
			T *= st;
		}
		if (g) Ls += T * max(0.0, S.y) * p.ground.rgb / PI * textureLod(t_lut, lut_uv(0.0, mus, vec2(textureSize(t_lut, 0))), 0.0).rgb;
	}
	imageStore(dst, ivec2(gl_GlobalInvocationID.xy), vec4(Ls / float(K) / (1.0 - min(Fs / float(K), vec3(0.97))), 1.0));
}
