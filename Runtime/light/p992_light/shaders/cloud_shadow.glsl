#[compute]
#version 450
// Share of direct sun that passes the clouds, on a square of ground around the camera (sea level plane along the sun).
layout(local_size_x = 8, local_size_y = 8) in;
#include "atmo_common.glslinc"
layout(r16f, set = 0, binding = 1) uniform restrict writeonly image2D dst;
#include "cloud_common.glslinc"
layout(set = 0, binding = 6, std430) restrict buffer B { float at_cam[4]; } b;
float through(vec2 g, vec3 S) {
	float od = 0.0;
	const float N = 14.0;
	S.y = max(S.y, 0.06);
	float thick = (p.cl0.y - p.cl0.x) * p.cyc.w;   // ordinary heaps only: towers stand far outside this square
	for (float i = 0.0; i < N; i++) {
		float h = p.cl0.x + thick * (i + 0.5) / N;
		od += cloud(g + S.xz / S.y * (h - p.cam.y) - p.cl1.zw, h, i < 0.5 ? 0.0 : 1.0);
	}
	od *= thick / N / S.y;
	od += cirrus(g + S.xz / S.y * (p.ci.w - p.cam.y) - p.ci2.xy) / S.y * 0.5;
	return exp(-od);
}
void main() {
	vec3 S = p.sun.y > -0.02 ? p.sun.xyz : p.moon.xyz;
	vec2 u = (vec2(gl_GlobalInvocationID.xy) + 0.5) / vec2(imageSize(dst));
	imageStore(dst, ivec2(gl_GlobalInvocationID.xy), vec4(through(p.cam.xz + (u * 2.0 - 1.0) * p.dim.w, S)));
	if (gl_GlobalInvocationID.xy == uvec2(0)) {
		float t = 0.0;
		for (int i = 0; i < 9; i++) t += through(p.cam.xz + vec2(i % 3 - 1, i / 3 - 1) * 12.0, S);
		b.at_cam[0] = t / 9.0;
	}
}
