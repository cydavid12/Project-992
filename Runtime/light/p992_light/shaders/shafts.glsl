#[compute]
#version 450
// Half-resolution sun shafts. Samples step toward the sun through sky brightness only, so a tree or a house blocks the ray.
// The sun's shadow cascade is not readable here; depth already carries that occlusion.
// The solar disc is tens of thousands in this buffer: it is capped, or the shaft would be a white smear. Near surfaces are stored as 0
// so the upsample cannot lay a flat veil on the car. Jitter is a function of the pixel only: a still camera must not flicker; the temporal pass does the rest.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D depth_t;
layout(set = 0, binding = 1) uniform sampler2D color_t;
layout(rgba16f, set = 0, binding = 2) uniform restrict writeonly image2D dst;
layout(set = 0, binding = 3, std140) uniform Air {
	mat4 to_world;
	vec4 sun_uv;    // xy in picture 0..1 (may fall outside), z = sun in front, w = samples
	vec4 shaft;     // a = strength, 0 = this pass is not run
	vec4 haze;
	vec4 plume_a;
	vec4 plume_b;
	vec4 cam;
	vec4 size;      // full width, height, half width, height
} air;
void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy);
	ivec2 H = ivec2(air.size.zw);
	if (px.x >= H.x || px.y >= H.y || air.shaft.a <= 0.0 || air.sun_uv.z < 0.5) return;
	vec2 uv = (vec2(px) + 0.5) / air.size.zw;
	vec2 to = air.sun_uv.xy - uv;
	float dist = length(to);
	vec2 dir = to / max(dist, 1e-4);
	int n = clamp(int(air.sun_uv.w + 0.5), 1, 24);
	float reach = min(dist, 0.72);
	// One jitter per pixel, not per frame: a still camera must not flicker. The step is what the temporal pass is asked to hide.
	float j = fract(52.9829189 * fract(dot(vec2(px), vec2(0.06711056, 0.00583715))));
	vec2 stepv = dir * reach / float(n);
	vec3 acc = vec3(0.0);
	ivec2 full = ivec2(air.size.xy);
	for (int i = 0; i < 24; i++) {
		if (i >= n) break;
		float along = (float(i) + j) / float(n);
		vec2 q = uv + stepv * (float(i) + j);
		if (q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0) continue;
		ivec2 sp = clamp(ivec2(q * air.size.xy), ivec2(0), full - 1);
		float z = texelFetch(depth_t, sp, 0).r;
		if (z > 1e-4) continue;   // only the sky sends a shaft; the street, the car and the trees do not
		vec3 col = texelFetch(color_t, sp, 0).rgb;
		float lum = max(dot(col, vec3(0.2126, 0.7152, 0.0722)), 0.0);
		// Ordinary sky is about one. Without this gate a long march turns the whole frame cream.
		float energy = min(log2(1.0 + max(lum - 1.5, 0.0)), 2.6) * smoothstep(0.6, 2.4, lum);
		acc += (col / max(lum, 1e-3)) * energy * (0.35 + 0.65 * along);
	}
	ivec2 here = clamp(ivec2(uv * air.size.xy), ivec2(0), full - 1);
	float z0 = texelFetch(depth_t, here, 0).r;
	float kill = 1.0;
	if (z0 > 1e-4) {
		vec4 w = air.to_world * vec4(uv * 2.0 - 1.0, z0, 1.0);
		float d = length(w.xyz / max(w.w, 1e-6));
		kill = smoothstep(16.0, 55.0, d);   // the Porsche and the road under it stay as drawn
	}
	vec3 colh = texelFetch(color_t, here, 0).rgb;
	float room = 1.0 - smoothstep(14.0, 48.0, dot(colh, vec3(0.2126, 0.7152, 0.0722)));   // the disc is already clipped white; the air around it is where the ray shows
	imageStore(dst, px, vec4(acc / float(n) * air.shaft.a * kill * room, 0.0));
}
