shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, shadows_disabled, depth_draw_never;
// Rain that runs off the edge of a bridge: strings of drops that thin out as they fall. UV = metres along the edge and down from it. One noise read per pixel, only while it runs.
global uniform float p992_time;
uniform float flow = 0.0;         // 0 dry .. 1 cloudburst
uniform vec3 light = vec3(0.1);   // brightness of a drop, picture values
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
float h1(float x) { return fract(sin(x * 91.7) * 43758.5); }
void fragment() {
	float px = max(fwidth(UV.x), 1e-4), step_m = 0.17;
	float id = floor(UV.x / step_m), r = h1(id), x = (fract(UV.x / step_m) - 0.5 - 0.5 * (r - 0.5)) * step_m;
	float on = smoothstep(1.02 - flow * 1.1, 1.12 - flow * 1.1, h1(id + 17.3) * 0.75 + 0.35 * texture(noise_t, vec2(UV.x / 9.0, p992_time * 0.02)).r);
	float fall = sqrt(max(UV.y, 0.0) * 2.0 / 9.81);                                        // seconds a drop has been falling here: the string stretches by itself
	float t = (p992_time * (0.8 + 0.5 * r) - fall) * mix(2.0, 9.0, flow) + r * 7.0, len = mix(0.10, 0.75, flow) / (1.0 + fall * 1.5);
	float drop = smoothstep(0.0, 0.12, fract(t)) * (1.0 - smoothstep(len, len + 0.15, fract(t)));
	float w = mix(0.0025, 0.006, flow), a = (1.0 - smoothstep(w, w + px, abs(x))) * min(1.0, 2.0 * w / px);
	float A = clamp(a * on * mix(drop, 1.0, flow * exp(-UV.y * 0.9)) * 0.55, 0.0, 0.55);
	ALBEDO = light; ALPHA = A;
	if (A < 0.004) discard;
}
