#[compute]
#version 450
// Shutter blur per object and the bending of heat haze. Writes only pixels of tiles that move or lie in the haze; lens.glsl takes all others from the picture itself.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D vel_t;
layout(set = 0, binding = 1) uniform sampler2D depth_t;
layout(set = 0, binding = 2) uniform sampler2D tile_t;
layout(set = 0, binding = 3) uniform sampler2D src;       // linear
layout(rgba16f, set = 0, binding = 4) uniform restrict writeonly image2D dst;
layout(set = 0, binding = 5, std140) uniform Air {
	mat4 to_world;
	vec4 sun_uv;
	vec4 shaft;
	vec4 haze;      // x = far-road pixels at 1440p, y = seconds
	vec4 size;
} air;
layout(push_constant, std430) uniform C { mat4 reproject; vec4 size; vec4 look; vec4 look2; } c;
// size: picture, shutter as a share of the frame gap.  look2: -, frame seed, most samples
vec2 velocity(ivec2 p) {
	vec2 v = texelFetch(vel_t, p, 0).xy;
	if (v.x > -0.99 || v.y > -0.99) return v;
	vec2 uv = (vec2(p) + 0.5) / c.size.xy;
	vec4 q = c.reproject * vec4(uv * 2.0 - 1.0, max(texelFetch(depth_t, p, 0).r, 1e-7), 1.0);
	return uv - (q.xy / q.w * 0.5 + 0.5);
}
float hash(vec2 p) { vec3 q = fract(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
// Hot air over sunlit asphalt beyond about 60 m, close to the horizon. Anchored on the ground, so that the jitter of the anti-aliasing does not swim the paint;
// the waves walk away from the camera, which is up the picture. The car, the near road and the high sky stay on their own pixels.
vec2 haze(ivec2 p) {
	float z = texelFetch(depth_t, p, 0).r;
	if (z <= 1e-7) return vec2(0.0);
	vec4 w = air.to_world * vec4((vec2(p) + 0.5) / c.size.xy * 2.0 - 1.0, z, 1.0);
	vec3 rel = w.xyz / max(w.w, 1e-9);
	float d = length(rel), up = rel.y / d;
	float amp = air.haze.x * smoothstep(60.0, 110.0, d) * smoothstep(-0.055, -0.035, up) * (1.0 - smoothstep(0.006, 0.014, up));
	if (amp <= 0.02) return vec2(0.0);
	vec2 f = normalize(rel.xz), q = vec2(rel.x * f.y - rel.z * f.x, dot(rel.xz, f) - air.haze.y * 1.6) * 0.12;
	return vec2((noise(q) - 0.5) * 0.9, (noise(q + vec2(5.2, 1.7)) - 0.5) * 2.0) * amp * c.size.y / 1440.0;
}
void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy), N = ivec2(c.size.xy);
	if (px.x >= N.x || px.y >= N.y) return;
	vec4 tile = texelFetch(tile_t, px / 16, 0);
	if (tile.z < 0.5 && tile.w < 0.5) return;
	vec2 at = vec2(px) + 0.5, one = 1.0 / c.size.xy;
	if (tile.w > 0.5) {
		vec2 o = haze(px);
		// A nearer thing (the car, a trunk) must not be pulled into the road.
		if (texelFetch(depth_t, clamp(ivec2(at + o), ivec2(0), N - 1), 0).r < texelFetch(depth_t, px, 0).r * 1.5 + 1e-6) at += o;
	}
	float most = 48.0 * c.size.y / 1080.0, j = fract(52.9829189 * fract(dot(vec2(px) + c.look2.y * 5.588238, vec2(0.06711056, 0.00583715)))) - 0.5;
	vec3 col;
	if (tile.z < 0.5) col = textureLod(src, at * one, 0.0).rgb;
	else if (tile.z < 1.5) {
		// Everything around moves alike: along the pixel's own path, no depth and no other velocity needed. Each read is linear and covers two pixels.
		vec2 m = velocity(px) * c.size.xy * c.size.z;
		float l = length(m);
		m *= min(1.0, most / max(l, 1e-3)); l = min(l, most);
		int n = clamp(int(ceil(l / 3.0)), 1, int(c.look2.z));
		col = vec3(0.0);
		for (int i = 0; i < n; i++) col += textureLod(src, clamp((at + m * ((float(i) + 0.5 + j) / float(n) - 0.5)) * one, 0.5 * one, 1.0 - 0.5 * one), 0.0).rgb;
		col /= float(n);
	} else {
		vec2 m = tile.xy * c.size.z;
		float l = length(m);
		m *= min(1.0, most / l); l = min(l, most);
		float z0 = max(texelFetch(depth_t, px, 0).r, 1e-7), v0 = max(length(velocity(px) * c.size.xy) * c.size.z, 0.5), w = 1.0 / v0;
		vec3 sum = textureLod(src, at * one, 0.0).rgb * w;
		int n = clamp(int(ceil(l * 0.5)), 4, int(c.look2.z));
		for (int i = 0; i < n; i++) {
			float k = (float(i) + 0.5 + j) / float(n) - 0.5, d = abs(k) * l;
			ivec2 q = clamp(ivec2(vec2(px) + 0.5 + m * k), ivec2(0), N - 1);
			float z = max(texelFetch(depth_t, q, 0).r, 1e-7), v = max(length(velocity(q) * c.size.xy) * c.size.z, 0.5);
			// Depth is reversed: larger is nearer. A nearer sample smears over us if it moves far enough; one behind shows only if we move.
			float rel = (z - z0) / max(z, z0), front = clamp(0.5 + rel * 20.0, 0.0, 1.0), a = front * clamp(1.0 + (v * 0.5 - d), 0.0, 1.0) / v + (1.0 - front) * clamp(1.0 + (v0 * 0.5 - d), 0.0, 1.0) / v0;
			sum += texelFetch(src, q, 0).rgb * a;
			w += a;
		}
		col = sum / w;
	}
	imageStore(dst, px, vec4(col, 1.0));
}
