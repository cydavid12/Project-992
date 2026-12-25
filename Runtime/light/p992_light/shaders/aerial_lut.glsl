#[compute]
#version 450
// Brightness of the air itself, up to a distance, for every direction around the camera. World-fixed, so it need not follow the view.
// Stored is the added light divided by the light taken away (1 - T): a colour that hardly changes with distance. aerial.glsl multiplies by its own exact 1 - T.
// The light itself, as stored before, grows like the distance, but was read in steps of its square root: a thing 2 m away got eight times its haze, a grey veil over the car.
layout(local_size_x = 4, local_size_y = 4, local_size_z = 4) in;
#include "atmo_common.glslinc"
layout(rgba16f, set = 0, binding = 1) uniform restrict writeonly image3D dst;
#include "atmo_march.glslinc"
void main() {
	vec3 size = vec3(imageSize(dst)), g = vec3(gl_GlobalInvocationID);
	float w = g.z / (size.z - 1.0), D = max(w * w * AP_FAR, 20.0), v = g.y / (size.y - 1.0) * 2.0 - 1.0;
	vec3 V = dir_ae((g.x + 0.5) / size.x * 2.0 * PI, sign(v) * v * v * PI * 0.5), T;
	vec3 L = march(p.cam.y, V, D, 4.0 + 20.0 * w, 1.5, T);
	L /= max(1.0 - T, vec3(1e-6));
	// After dark the same lamps that light the sky over the city light the air before it: a far tower sinks into the glow instead of standing black against it.
	float az = (g.x + 0.5) / size.x * 2.0 * PI;
	for (int i = 0; i < 4; i++) {
		float a = az - p.city[i].x;
		a -= 2.0 * PI * floor(a / (2.0 * PI) + 0.5);
		if (p.city[i].z > 0.0) L += p.cityc[i].rgb * p.city[i].z * exp(-a * a / (p.city[i].y * p.city[i].y));
	}
	imageStore(dst, ivec3(gl_GlobalInvocationID), vec4(L, T.g));
}
