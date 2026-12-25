#[compute]
#version 450
layout(local_size_x = 8, local_size_y = 8) in;
#include "atmo_common.glslinc"
layout(rgba16f, set = 0, binding = 1) uniform restrict writeonly image2D dst;
#include "atmo_march.glslinc"
void main() {
	vec2 size = vec2(imageSize(dst)), u = vec2((float(gl_GlobalInvocationID.x) + 0.5) / size.x, float(gl_GlobalInvocationID.y) / (size.y - 1.0));
	float el = row_to_el(u.y), r0 = RG + max(p.cam.y, 1.0);
	vec3 V = dir_ae(u.x * 2.0 * PI, el), T;
	bool g = hits(r0, V.y);
	vec3 L = march(p.cam.y, V, g ? to_ground(r0, V.y) : exit_top(r0, V.y), 48.0, 2.2, T);
	if (g) {
		vec2 st = vec2(textureSize(t_lut, 0)), sm = vec2(textureSize(m_lut, 0));
		vec3 E = p.deck.rgb * PI;
		for (int k = 0; k < 2; k++) {
			vec4 S = k == 0 ? p.sun : p.moon;
			E += S.w * SUNC * p.deck.w * (max(S.y, 0.0) * textureLod(t_lut, lut_uv(0.0, S.y, st), 0.0).rgb + PI * textureLod(m_lut, lut_uv(0.0, S.y, sm), 0.0).rgb);
		}
		L += T * p.ground.rgb / PI * E;
	}
	imageStore(dst, ivec2(gl_GlobalInvocationID.xy), vec4(L, T.g));
}
