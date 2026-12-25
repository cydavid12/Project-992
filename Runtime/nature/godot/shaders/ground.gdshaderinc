// Layered ground: scanned layers in two texture arrays (colour + height, normal.xy + roughness + occlusion). Include after nature.gdshaderinc.
uniform sampler2DArray ground_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray ground_n : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
struct Lay { vec3 c; float h; vec2 n; float r; float ao; };
// Two turned copies of a scan mixed by soft noise and by height: no visible tiling. The turned copy's slopes are turned back (green counts against v, so by the same matrix)
Lay g_layer(int i, vec2 uv, float seed) {
	float k = n_noise(uv * .37 + seed); vec2 u2 = mat2(vec2(.8, .6), vec2(-.6, .8)) * uv * .83 + vec2(.37, .71) + seed;
	vec4 a = texture(ground_a, vec3(uv, float(i))), b = texture(ground_a, vec3(u2, float(i))), an = texture(ground_n, vec3(uv, float(i))), bn = texture(ground_n, vec3(u2, float(i)));
	float w = smoothstep(.38, .62, k + (b.a - a.a) * .22); vec4 c = mix(a, b, w); vec2 n2 = (bn.rg * 2. - 1.); n2 = vec2(.8 * n2.x - .6 * n2.y, .6 * n2.x + .8 * n2.y); vec4 n = mix(vec4(an.rg * 2. - 1., an.ba), vec4(n2, bn.ba), w); return Lay(c.rgb, c.a, n.rg, n.b, n.a);
}
Lay g_mix(Lay a, Lay b, float w) { float t = smoothstep(.0, 1., clamp((w - .5) * 3.2 + .5 + (b.h - a.h) * .9 * step(.001, w) * step(w, .999), 0., 1.)); t = w <= .001 ? 0. : w >= .999 ? 1. : t; return Lay(mix(a.c, b.c, t), mix(a.h, b.h, t), mix(a.n, b.n, t), mix(a.r, b.r, t), mix(a.ao, b.ao, t)); }
