shader_type canvas_item;
render_mode unshaded, blend_premul_alpha;
// Vignette and grain of light/finish.gdshader without reading the screen: the picture is multiplied by 1 - alpha and the grain is added. Same names and values,
// so the light rig sets both alike. Left out: no_specks (dark leaf dots before lit windows, a thing of the night). Grain cannot darken when it is added,
// so the multiplication takes its mean off again; it is as strong as the full pass has it in the darks (there 1 - 0.6 x brightness).
uniform float vignette = 0.17;
uniform float grain = 0.7;
uniform float seed = 0.0;
float h(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
void fragment() {
	vec2 a = vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0), q = (SCREEN_UV - 0.5) * a / length(a) * 2.0;
	float n = h(vec3(FRAGCOORD.xy, seed)) + h(vec3(FRAGCOORD.yx + 7.0, seed + 3.0)), g = 2.45 * grain * 0.7 / 255.0;      // n: 0 to 2, mean 1
	COLOR = vec4(vec3(n * g), clamp(vignette * 0.55 * pow(dot(q, q), 1.5) + 2.0 * g, 0.0, 1.0));      // at middle brightness the mean is gone
}
