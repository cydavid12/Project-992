shader_type canvas_item;
render_mode unshaded;
// Last touch on the finished picture: light lost in the corners and film grain. Values from Effects/CAMERA_LOOK_API.md.
uniform sampler2D screen : hint_screen_texture, filter_nearest;
uniform float vignette = 0.17;
uniform float grain = 0.7;      // rms in 8-bit steps in the dark tones
uniform float seed = 0.0;
uniform float grade = 0.0;       // 0: the picture is unchanged. Set per hour by the rig.
uniform float grade_chroma = 0.94; // a hard curve lifts colour; this holds skin and paint
// Display-linear knots. A noon street sat near 0.62 in the middle; the toe pulls the dark fifth toward 0.05 and that knot toward 0.40.
// Tops of clouds sit just above it and were pulled down to about 0.52, so 0.70 goes to 0.74 and white stops at 0.95. The fall-through is that last segment: leaving it at 0..1 mixed bright pixels back toward black.
float grade_y(float y) {
	y = clamp(y, 0.0, 1.0);
	float a = 0.69207;
	float b = 1.0;
	float c = 0.71057;
	float d = 0.89001;
	if (y < 0.00719) { a = 0.0; b = 0.00719; c = 0.0; d = 0.00116; }
	else if (y < 0.03310) { a = 0.00719; b = 0.03310; c = 0.00116; d = 0.00350; }
	else if (y < 0.13287) { a = 0.03310; b = 0.13287; c = 0.00350; d = 0.02198; }
	else if (y < 0.26327) { a = 0.13287; b = 0.26327; c = 0.02198; d = 0.07324; }
	else if (y < 0.34239) { a = 0.26327; b = 0.34239; c = 0.07324; d = 0.13287; }
	else if (y < 0.44799) { a = 0.34239; b = 0.44799; c = 0.13287; d = 0.50708; }
	else if (y < 0.50708) { a = 0.44799; b = 0.50708; c = 0.50708; d = 0.60383; }
	else if (y < 0.69207) { a = 0.50708; b = 0.69207; c = 0.60383; d = 0.71057; }
	return mix(c, d, (y - a) / (b - a));
}
float h(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
// Far leaves are dithered, and in front of a lit window the temporal filter leaves single dark pixels of them. A pixel darker than all but one of its
// eight neighbours by a clear step takes that second darkest value; lines one pixel wide have two such neighbours and stay.
vec3 no_specks(vec2 uv, vec2 px) {
	vec3 c = textureLod(screen, uv, 0.0).rgb, a = vec3(9.0), b = vec3(9.0);
	for (int i = 0; i < 9; i++) {
		if (i == 4) continue;
		vec3 n = textureLod(screen, uv + (vec2(float(i % 3), float(i / 3)) - 1.0) * px, 0.0).rgb;
		b = min(b, max(a, n)); a = min(a, n);
	}
	return mix(c, max(c, b), smoothstep(0.03, 0.10, dot(b - c, vec3(0.2126, 0.7152, 0.0722))));
}
void fragment() {
	vec3 c = no_specks(SCREEN_UV, SCREEN_PIXEL_SIZE);
	if (grade > 0.001) {
		float Y = max(dot(c, vec3(0.2126, 0.7152, 0.0722)), 0.0);
		float ny = grade_y(min(Y, 1.0));
		if (Y > 1.0) ny = 0.89001 + (Y - 1.0);
		vec3 scaled = c * (ny / max(Y, 1e-5));
		c = mix(c, mix(vec3(ny), scaled, grade_chroma), clamp(grade, 0.0, 1.0));
	}
	vec2 q = (SCREEN_UV - 0.5) * vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0) / length(vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0)) * 2.0;
	c *= 1.0 - vignette * 0.55 * pow(dot(q, q), 1.5);
	float y1 = dot(c, vec3(0.2126, 0.7152, 0.0722)), a = grain / 255.0 * (1.0 - 0.6 * y1);
	vec3 n = vec3(h(vec3(FRAGCOORD.xy, seed)) + h(vec3(FRAGCOORD.yx + 7.0, seed + 3.0)) - 1.0);
	COLOR = vec4(c + n * 2.45 * a, 1.0);
}
