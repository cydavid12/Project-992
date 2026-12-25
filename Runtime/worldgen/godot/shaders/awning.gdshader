#include common
render_mode diffuse_burley, cull_disabled;
void fragment() {
	float s = step(0.5, fract(UV.x / 0.42)); float f = clamp(fwidth(UV.x / 0.42), 0.0, 1.0); s = mix(s, 0.5, f);
	float n = texture(noise_t, UV * vec2(0.9, 0.35)).a;
	vec3 c = mix(COLOR.rgb, vec3(0.74, 0.72, 0.66), COLOR.a > 0.5 ? s : 0.0) * mix(0.72, 1.0, n);
	float r = 0.9, t = wet_cloth(c, r, n); ALBEDO = c; ROUGHNESS = r; BACKLIGHT = c * 0.35 * t;
	if (!FRONT_FACING) NORMAL = -NORMAL;
}
#include bounce
