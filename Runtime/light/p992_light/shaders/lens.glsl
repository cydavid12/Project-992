#[compute]
#version 450
// The camera in scene light, before anti-aliasing and tone mapping: white balance, response of real film, light lost in the corners. In place: a pixel
// that nothing moved is read once and written once; where lens_blur.glsl worked, its result is taken instead.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D vel_t;
layout(set = 0, binding = 2) uniform sampler2D tile_t;
layout(set = 0, binding = 3) uniform sampler2D blur_t;
layout(rgba16f, set = 0, binding = 4) uniform restrict image2D img;
layout(set = 0, binding = 5, std140) uniform Air {
	mat4 to_world;
	vec4 corner;    // x = light lost in the corners
	vec4 haze;
	vec4 size;
} air;
layout(push_constant, std430) uniform C { mat4 reproject; vec4 size; vec4 look; vec4 look2; } c;
// size: picture, shutter, 1 = paint the velocity (test).  look: white balance rgb, film amount.  look2: film exposure stops, frame seed, samples, colour strength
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
// One broken pixel would live on in the memory of the upscaler and spread. Infinite light stays bright, NaN goes dark. By the bits: Metal's fast math removes isnan().
vec3 sane(vec3 c) {
	if ((floatBitsToUint(c.r + c.g + c.b) & 0x7f800000u) != 0x7f800000u) return c;
	uvec3 u = floatBitsToUint(c);
	return vec3(u.r == 0x7f800000u ? 65000.0 : (u.r & 0x7f800000u) == 0x7f800000u ? 0.0 : c.r, u.g == 0x7f800000u ? 65000.0 : (u.g & 0x7f800000u) == 0x7f800000u ? 0.0 : c.g, u.b == 0x7f800000u ? 65000.0 : (u.b & 0x7f800000u) == 0x7f800000u ? 0.0 : c.b);
}
void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy), N = ivec2(c.size.xy);
	if (px.x >= N.x || px.y >= N.y) return;
	vec4 was = imageLoad(img, px);   // alpha is the engine's mask for FSR 2 and MetalFX: 1 means "ignore the past here". Writing 1 switched their anti-aliasing off everywhere.
	if (c.size.w > 0.5) { vec2 v = texelFetch(vel_t, px, 0).xy * c.size.xy; imageStore(img, px, vec4(abs(v) / 40.0, length(v) / 80.0, was.a)); return; }
	vec4 tile = texelFetch(tile_t, px / 16, 0);
	vec3 col = tile.z > 0.5 || tile.w > 0.5 ? texelFetch(blur_t, px, 0).rgb : was.rgb; col = sane(col);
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
	if (air.corner.x > 0.0) {
		vec2 a = vec2(c.size.x / c.size.y, 1.0), q = ((vec2(px) + 0.5) / c.size.xy - 0.5) * a / length(a) * 2.0;
		col *= pow(1.0 - air.corner.x * 0.55 * pow(dot(q, q), 1.5), 2.2);      // the formula of finish.gdshader is for the finished picture, 2.2 brings it into scene light
	}
	imageStore(img, px, vec4(col, was.a));
}
