#include common
render_mode diffuse_burley;
// Open steel grid of a bascule leaf. UV metres (across, along). One texture read. Bars are drawn, not cut out: below lies only dark steel. Both grids turn into their average before they get smaller than two pixels.
varying vec3 w;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; }
float bars(float x, float period, float width, float px) {
	float d = abs(fract(x / period) - 0.5) * period, k = 1.0 - smoothstep(width * 0.5 - px * 0.5, width * 0.5 + px * 0.5 + 1e-4, abs(d - period * 0.5));
	return mix(k, width / period, smoothstep(period * 0.25, period * 0.6, px));
}
void fragment() {
	vec2 px = fwidth(UV);
	float main_bar = bars(UV.x, 0.095, 0.022, px.x), cross_bar = bars(UV.y, 0.19, 0.016, px.y), thin = bars(UV.x + 0.047, 0.095, 0.008, px.x) * 0.7;
	float seam = max(bars(UV.y, 2.44, 0.05, px.y), bars(UV.x, 1.83, 0.04, px.x));
	float steel = clamp(main_bar + cross_bar * (1.0 - main_bar) + thin, 0.0, 1.0); steel = max(steel, seam);
	vec2 n = texture(noise_t, w.xz / 7.3).rg;
	vec3 bar = mix(vec3(0.155, 0.150, 0.142), vec3(0.125, 0.082, 0.055), smoothstep(0.58, 0.9, n.g) * 0.7) * mix(0.8, 1.15, n.r);
	ALBEDO = mix(vec3(0.012, 0.014, 0.016), bar, steel) * mix(1.0, 0.7, p992_wetness);
	METALLIC = 0.55 * steel;
	ROUGHNESS = mix(0.95, mix(0.52, 0.30, p992_wetness), steel);
	SPECULAR = mix(0.1, 0.5, steel);
}
