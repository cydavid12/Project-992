#[compute]
#version 450
// The camera in scene light, before anti-aliasing and tone mapping: shutter blur per object, white balance, response of real film.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D vel_t;
layout(set = 0, binding = 1) uniform sampler2D depth_t;
layout(set = 0, binding = 2) uniform sampler2D tile_t;
layout(set = 0, binding = 3) uniform sampler2D src;
layout(rgba16f, set = 0, binding = 4) uniform restrict writeonly image2D dst;
layout(set = 0, binding = 5, std140) uniform Air {
	mat4 to_world;
	vec4 sun_uv;
	vec4 shaft;     // a = strength; 0 skips the shaft read
	vec4 haze;      // x = far-road pixels at 1440p, y = seconds, z = exhaust pixels at 1440p
	vec4 plume_a;   // world start, radius
	vec4 plume_b;   // world end, radius
	vec4 cam;
	vec4 size;
} air;
layout(set = 0, binding = 6) uniform sampler2D shaft_t;
layout(set = 0, binding = 7) uniform sampler2D src_lin;   // linear, so a one-pixel bend is not a hard step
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
vec3 rgb_at(ivec2 p);
vec3 shaft_up(ivec2 px);
void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy), N = ivec2(c.size.xy);
	if (px.x >= N.x || px.y >= N.y) return;
	vec4 was = texelFetch(src, px, 0);   // alpha is the engine's mask for FSR 2 and MetalFX: 1 means "ignore the past here". Writing 1 switched their anti-aliasing off everywhere.
	if (c.look2.w < 0.0) { imageStore(dst, px, was); return; }
	vec3 col = rgb_at(px);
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
				sum += rgb_at(q) * a;
				w += a;
			}
			col = sum / w;
		}
	}
	if (air.shaft.a > 0.0) col += shaft_up(px);   // scene light, before the film curve, so the temporal pass sees the same rays the eye does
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
float hnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = fract(sin(dot(i, vec2(127.1, 311.7))) * 43758.5453);
	float b = fract(sin(dot(i + vec2(1.0, 0.0), vec2(127.1, 311.7))) * 43758.5453);
	float c2 = fract(sin(dot(i + vec2(0.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
	float d = fract(sin(dot(i + vec2(1.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
	return mix(mix(a, b, f.x), mix(c2, d, f.x), f.y);
}
float ray_seg(vec3 ro, vec3 rd, vec3 a, vec3 b, out float s, out float t) {
	vec3 ab = b - a, r = ro - a;
	float e = dot(rd, ab), f = dot(ab, ab), det = f - e * e;
	s = 0.0; t = 0.0;
	if (det > 1e-5) { s = clamp((e * dot(r, ab) - f * dot(r, rd)) / det, 0.0, 1e6); t = clamp((dot(r, ab) - e * dot(r, rd)) / det, 0.0, 1.0); }
	return length(ro + rd * s - (a + ab * t));
}
// Bend only where hot air sits: sunlit asphalt beyond about 60 m, close to the horizon, and the column behind an idling exhaust.
// The car, the near road and the high sky stay on their own pixels. Offset is in picture pixels; 0 means the original fetch.
vec2 haze_ofs(ivec2 p, float z) {
	if (air.haze.x <= 0.0 && air.haze.z <= 0.0) return vec2(0.0);
	vec2 uv = (vec2(p) + 0.5) / c.size.xy;
	vec4 w = air.to_world * vec4(uv * 2.0 - 1.0, max(z, 1e-4), 1.0);
	vec3 rel = w.xyz / max(w.w, 1e-6);
	float d = z <= 1e-4 ? 1e6 : length(rel);
	vec3 V = rel / max(length(rel), 1e-4);
	if (d < 20.0) return vec2(0.0);                 // the Porsche, from the chase camera
	if (V.y > 0.09) return vec2(0.0);               // sky well above the horizon
	float amp = 0.0;
	if (z > 1e-4 && d > 60.0 && V.y < 0.012 && V.y > -0.055) amp = air.haze.x;
	if (air.haze.z > 0.0 && air.plume_a.w > 0.0 && (d > 60.0 || (z <= 1e-4 && V.y < 0.09))) {
		float s, t;
		float dist = ray_seg(air.cam.xyz, V, air.plume_a.xyz, air.plume_b.xyz, s, t);
		float rad = mix(air.plume_a.w, air.plume_b.w, t);
		if (dist < rad && s > 0.15 && s < d - 0.3) amp = max(amp, air.haze.z);
	}
	if (amp <= 0.0) return vec2(0.0);
	// Anchored on the ground, so temporal jitter does not swim the paint. The phase walks away from the camera: that is upward in the picture.
	vec3 pos = z <= 1e-4 ? V * 180.0 : rel;
	vec2 fwd = V.xz;
	float fl = length(fwd);
	fwd = fl > 1e-4 ? fwd / fl : vec2(0.0, 1.0);
	vec2 q = vec2(pos.x * fwd.y - pos.z * fwd.x, dot(pos.xz, fwd) - air.haze.y * 1.6) * 0.12;
	float n1 = hnoise(q) * 0.7 + hnoise(q * 2.05 + 3.0) * 0.3;
	float n2 = hnoise(q + vec2(5.2, 1.7));
	vec2 ofs = vec2((n1 - 0.5) * 0.9, (n2 - 0.5) * 2.0) * amp * (c.size.y / 1440.0);
	float lim = 2.15 * c.size.y / 1440.0;
	return clamp(ofs, vec2(-lim), vec2(lim));
}
vec3 rgb_at(ivec2 p) {
	if (air.haze.x <= 0.0 && air.haze.z <= 0.0) return texelFetch(src, p, 0).rgb;   // off: the original fetch, nothing else
	vec4 raw = texelFetch(src, p, 0);
	float z = texelFetch(depth_t, p, 0).r;
	vec2 o = haze_ofs(p, z);
	if (o.x == 0.0 && o.y == 0.0) return raw.rgb;
	ivec2 q = clamp(p + ivec2(round(o)), ivec2(0), ivec2(c.size.xy) - 1);
	float zs = texelFetch(depth_t, q, 0).r;
	if (zs > z + 0.05) return raw.rgb;   // a nearer surface (the car) must not be pulled into the road
	return textureLod(src_lin, (vec2(p) + 0.5 + o) / c.size.xy, 0.0).rgb;
}
vec3 shaft_up(ivec2 px) {
	vec2 hs = vec2(textureSize(shaft_t, 0));
	if (hs.x < 2.0) return vec3(0.0);
	vec2 uv = (vec2(px) + 0.5) / c.size.xy;
	float z0 = texelFetch(depth_t, px, 0).r;
	vec2 base = uv * hs - 0.5;
	ivec2 o = ivec2(floor(base));
	vec2 f = fract(base);
	vec3 acc = vec3(0.0);
	float w = 0.0;
	for (int i = 0; i < 4; i++) {
		ivec2 q = clamp(o + ivec2(i % 2, i / 2), ivec2(0), ivec2(hs) - 1);
		ivec2 sp = clamp(ivec2((vec2(q) + 0.5) / hs * c.size.xy), ivec2(0), ivec2(c.size.xy) - 1);
		float wd = exp(-abs(texelFetch(depth_t, sp, 0).r - z0) * 48.0);   // do not bleed a sky shaft onto the car
		float wb = ((i % 2) == 0 ? 1.0 - f.x : f.x) * ((i / 2) == 0 ? 1.0 - f.y : f.y);
		acc += texelFetch(shaft_t, q, 0).rgb * wb * wd;
		w += wb * wd;
	}
	return w < 0.04 ? vec3(0.0) : acc / w;
}
