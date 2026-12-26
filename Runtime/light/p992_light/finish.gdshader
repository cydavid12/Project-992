shader_type canvas_item;
render_mode unshaded;
// Last touch on the finished picture: light lost in the corners and film grain. Values from Effects/CAMERA_LOOK_API.md.
uniform sampler2D screen : hint_screen_texture, filter_nearest;
uniform float vignette = 0.17;
uniform float grain = 0.7;      // rms in 8-bit steps in the dark tones
uniform float seed = 0.0;
float h(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
// Far leaves are dithered, and in front of a lit window the temporal filter leaves single dark pixels of them. A pixel darker than all but one of its
// eight neighbours by a clear step takes that second darkest value; lines one pixel wide have two such neighbours and stay.
vec3 no_specks(vec2 uv, vec2 px) {
	vec3 c = textureLod(screen, uv, 0.0).rgb, a = vec3(9.0), b = vec3(9.0);
	// Two gathers bring the four direct neighbours. Unless three of them are brighter there can be no speck, and the other eight reads are saved.
	vec4 u = textureGather(screen, uv - 0.5 * px, 1), v = textureGather(screen, uv + 0.5 * px, 1);
	if (dot(step(vec4(c.g + 0.004), vec4(u.x, u.z, v.x, v.z)), vec4(1.0)) < 2.5) return c;
	for (int i = 0; i < 9; i++) {
		if (i == 4) continue;
		vec3 n = textureLod(screen, uv + (vec2(float(i % 3), float(i / 3)) - 1.0) * px, 0.0).rgb;
		b = min(b, max(a, n)); a = min(a, n);
	}
	return mix(c, max(c, b), smoothstep(0.03, 0.10, dot(b - c, vec3(0.2126, 0.7152, 0.0722))));
}
void fragment() {
	vec3 c = no_specks(SCREEN_UV, SCREEN_PIXEL_SIZE);
	vec2 q = (SCREEN_UV - 0.5) * vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0) / length(vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0)) * 2.0;
	c *= 1.0 - vignette * 0.55 * pow(dot(q, q), 1.5);
	float Y = dot(c, vec3(0.2126, 0.7152, 0.0722)), a = grain / 255.0 * (1.0 - 0.6 * Y);
	vec3 n = vec3(h(vec3(FRAGCOORD.xy, seed)) + h(vec3(FRAGCOORD.yx + 7.0, seed + 3.0)) - 1.0);
	COLOR = vec4(c + n * 2.45 * a, 1.0);
}
