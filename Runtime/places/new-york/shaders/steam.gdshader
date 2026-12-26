#include common
render_mode depth_draw_never, cull_disabled, shadows_disabled, diffuse_lambert_wrap, specular_disabled;
// Thin steam over manholes and stacks: an upright sheet that turns to the camera. UV 0..1, UV2 width and height in metres, CUSTOM0 (seed, density)
varying vec4 cu;
void vertex() {
	cu = CUSTOM0;
	vec3 c = normalize((INV_VIEW_MATRIX * vec4(1.0, 0.0, 0.0, 0.0)).xyz); c = normalize(vec3(c.x, 0.0, c.z));
	float lean = UV.y * UV.y;
	vec3 off = c * (UV.x - 0.5) * UV2.x * (0.35 + 0.9 * UV.y) + vec3(p992_wind.x, 0.0, p992_wind.y) * lean * 0.35;
	VERTEX += off; NORMAL = vec3(0.0, 1.0, 0.0);
}
void fragment() {
	float t = p992_time; vec2 p = vec2((UV.x - 0.5) * UV2.x * 0.16, UV.y * UV2.y * 0.10);
	vec2 bend = (texture(noise_t, p * 0.7 + vec2(cu.x * 0.13, -t * 0.045)).rg - 0.5) * 0.22;
	float a = texture(noise_t, p + bend + vec2(cu.x * 0.31, -t * 0.085)).r, b = texture(noise_t, p * 2.3 + bend * 1.6 + vec2(cu.x, -t * 0.16)).g;
	float puff = 0.65 + 0.35 * sin(t * 0.8 + cu.x) * sin(t * 0.31 + cu.x * 2.0);
	float edge = smoothstep(0.5, 0.08, abs(UV.x - 0.5)) * smoothstep(0.0, 0.05, UV.y) * pow(max(1.0 - UV.y, 0.0), 1.3);
	ALPHA = clamp(smoothstep(0.32, 0.95, a * 0.65 + b * 0.35 + 0.25 * (1.0 - UV.y)) * edge * cu.y * puff * 1.5, 0.0, 0.7);
	ALBEDO = vec3(0.86, 0.87, 0.88); ROUGHNESS = 1.0; BACKLIGHT = vec3(0.5);
}
