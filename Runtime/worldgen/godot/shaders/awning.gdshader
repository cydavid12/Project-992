#include common
render_mode diffuse_burley, cull_disabled;
global uniform float p992_flap;      // 0..TAU, grows with the wind (main.gd): only whole multiples of it
// The loose lower edge (UV.y 0 on a panel that hangs) swings: a breath of air stirs it, a storm beats it out to a hand's width.
void vertex() {
	if (UV.y < 0.01 && abs(NORMAL.y) < 0.25) {
		float v = min(length(p992_wind), 14.0), x = VERTEX.x * 1.7 + VERTEX.z * 1.3; vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; float gust = 0.55 + 0.45 * sin(w.x * 0.05 + w.z * 0.07 + p992_time * 0.6);
		VERTEX += NORMAL * (0.008 * v * gust * (0.5 + 0.35 * sin(p992_flap * 2.0 + x) + 0.25 * sin(p992_flap * 5.0 + x * 2.3))); }
}
void fragment() {
	float s = step(0.5, fract(UV.x / 0.42)); float f = clamp(fwidth(UV.x / 0.42), 0.0, 1.0); s = mix(s, 0.5, f);
	float n = texture(noise_t, UV * vec2(0.9, 0.35)).a;
	ALBEDO = mix(COLOR.rgb, vec3(0.74, 0.72, 0.66), COLOR.a > 0.5 ? s : 0.0) * mix(0.72, 1.0, n);
	ALBEDO *= 1.0 - 0.28 * p992_wetness; ROUGHNESS = mix(0.9, 0.55, p992_wetness); BACKLIGHT = ALBEDO * 0.35;
	if (!FRONT_FACING) NORMAL = -NORMAL;
}
#include bounce
