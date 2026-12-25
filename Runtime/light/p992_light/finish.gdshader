shader_type canvas_item;
render_mode unshaded;
// Last touch on the finished picture: light lost in the corners and film grain. Values from Effects/CAMERA_LOOK_API.md.
uniform sampler2D screen : hint_screen_texture, filter_nearest;
uniform float vignette = 0.17;
uniform float grain = 0.7;      // rms in 8-bit steps in the dark tones
uniform float seed = 0.0;
float h(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
void fragment() {
	vec3 c = textureLod(screen, SCREEN_UV, 0.0).rgb;
	vec2 q = (SCREEN_UV - 0.5) * vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0) / length(vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0)) * 2.0;
	c *= 1.0 - vignette * 0.55 * pow(dot(q, q), 1.5);
	float Y = dot(c, vec3(0.2126, 0.7152, 0.0722)), a = grain / 255.0 * (1.0 - 0.6 * Y);
	vec3 n = vec3(h(vec3(FRAGCOORD.xy, seed)) + h(vec3(FRAGCOORD.yx + 7.0, seed + 3.0)) - 1.0);
	COLOR = vec4(c + n * 2.45 * a, 1.0);
}
