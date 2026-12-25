#[compute]
#version 450
// Light added by the air up to a distance, for every direction around the camera. World-fixed, so it need not follow the view.
layout(local_size_x = 4, local_size_y = 4, local_size_z = 4) in;
#include "atmo_common.glslinc"
layout(rgba16f, set = 0, binding = 1) uniform restrict writeonly image3D dst;
#include "atmo_march.glslinc"
void main() {
	vec3 size = vec3(imageSize(dst)), g = vec3(gl_GlobalInvocationID);
	float w = g.z / (size.z - 1.0), D = max(w * w * AP_FAR, 0.5), v = g.y / (size.y - 1.0) * 2.0 - 1.0;
	vec3 V = dir_ae((g.x + 0.5) / size.x * 2.0 * PI, sign(v) * v * v * PI * 0.5), T;
	imageStore(dst, ivec3(gl_GlobalInvocationID), vec4(march(p.cam.y, V, D, 4.0 + 20.0 * w, 1.5, T), T.g));
}
