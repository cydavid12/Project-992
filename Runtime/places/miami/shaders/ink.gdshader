#include common
render_mode blend_mix, depth_draw_never, cull_back;
// Spray paint, marker, stickers and rolled-over patches: soft edges, so blended; small on the picture. One atlas read, one noise read.
// CUSTOM0: kind + seed, width, height. Kinds: 0 paint, 1 sticker, 2 patch of house paint that covers an older tag (COLOR.rgb, no picture).
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
varying flat vec4 k;
void vertex() { k = CUSTOM0; }
void fragment() {
	float kind = floor(k.x), seed = fract(k.x) * 37.0, wear = COLOR.a; vec2 m = UV2; vec4 n = texture(noise_t, m * 0.9 + seed * vec2(3.1, 1.7));
	vec3 c; float a, r;
	if (kind > 1.5) { vec2 d = min(m, k.yz - m); c = COLOR.rgb * (0.94 + 0.12 * n.r); a = smoothstep(0.0, 0.05, min(d.x, d.y) - 0.10 * n.b - 0.02 * n.g) * (0.90 + 0.1 * n.a); r = 0.72; }
	else {
		vec4 t = texture(a_t, UV); c = t.rgb; a = t.a;
		if (kind < 0.5) { a *= 1.0 - 0.55 * wear * smoothstep(0.45, 0.85, n.b); r = 0.55; }        // weathered off where the wall stands proud
		else { c *= 1.0 - 0.35 * wear * smoothstep(0.4, 0.9, n.g); r = 0.42; }
		c = mix(c, vec3(dot(c, vec3(0.3, 0.55, 0.15))) * 0.8 + 0.05, 0.35 * wear);
	}
	ALBEDO = c * (1.0 - 0.18 * p992_wetness); ROUGHNESS = mix(r, 0.2, p992_wetness * 0.6); SPECULAR = 0.35; METALLIC = 0.0; ALPHA = a; EMISSION = vec3(0.0);
}
#include bounce
