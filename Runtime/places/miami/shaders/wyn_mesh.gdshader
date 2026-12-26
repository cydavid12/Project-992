#include common
render_mode cull_disabled, blend_mix, depth_draw_never;
// Chain link: 50 mm diamonds of 3 mm wire. Once a wire is thinner than a pixel its share of the pixel becomes its opacity: a steady grey veil instead of sparkling dots.
void fragment() {
	vec2 q = vec2(UV.x + UV.y, UV.x - UV.y) / 0.0707;
	vec2 f = fwidth(q), e = abs(fract(q) - 0.5);
	const float W = 0.026;
	vec2 near = 1.0 - smoothstep(vec2(W) - f * 0.5, vec2(W) + f * 0.5, 0.5 - e);
	float a = mix(max(near.x, near.y), 2.0 * W * 2.0, smoothstep(0.25, 0.8, max(f.x, f.y)));
	ALBEDO = COLOR.rgb * 0.75;
	ROUGHNESS = 0.55; METALLIC = 0.35; SPECULAR = 0.4;
	ALPHA = clamp(a, 0.0, 1.0);
}
