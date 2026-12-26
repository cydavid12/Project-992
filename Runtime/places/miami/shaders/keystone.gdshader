#include common
render_mode diffuse_burley, cull_back;
// South Florida coral stone (scan "Coral Stone Wall", Poly Haven, CC0). COLOR.rgb tint, COLOR.a: 0 = cut slabs with joints (portals, bases of the thirties), 1 = rough field stones.
// UV metres along and up the wall. CUSTOM0: (seed*97, world height of the pavement, 0, 0)
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform float size = 2.0;
varying vec3 w;
varying vec4 cu;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; cu = CUSTOM0; }
void fragment() {
	vec2 p = UV; float px = max(length(fwidth(p)), 1e-4), rough = step(0.5, COLOR.a);
	vec2 slab = vec2(0.92, 0.46), q = p / slab; q.x += 0.5 * mod(floor(q.y), 2.0);
	vec2 id = floor(q), f = fract(q); float one = hash(id + floor(cu.x));
	vec2 uv = rough > 0.5 ? p / size : (p + vec2(one, hash(id + 3.1)) * 5.0) / (size * 0.42);
	vec3 a = texture(a_t, uv).rgb / 0.4; vec3 t = COLOR.rgb;
	float g = dot(a, vec3(0.3, 0.5, 0.2));
	t *= rough > 0.5 ? a : mix(vec3(1.0), mix(vec3(g), a, 0.45), 0.6) * (0.9 + 0.2 * one);      // cut and rubbed stone: the pattern of the coral, not the shadows between field stones
	vec2 e = min(f, 1.0 - f) * slab; float jw = 0.004, d = min(e.x, e.y);
	float joint = (1.0 - rough) * clamp((jw + px * 0.5 - d) / px, 0.0, 1.0) * min(1.0, 2.0 * jw / px);
	t *= 1.0 - 0.5 * joint;
	float mid = texture(noise_t, p / 6.1 + cu.x * 0.37).g, foot = max(w.y - cu.y, 0.0);
	t *= mix(vec3(1.0), vec3(0.50, 0.49, 0.42), clamp(exp(-foot * 3.0) * (0.35 + 0.65 * mid), 0.0, 0.7));
	t *= mix(vec3(1.0), clamp(texture(g_t, p / 5.0).rgb / 0.4, 0.6, 1.15), 0.4);
	ALBEDO = t; ROUGHNESS = mix(0.82, 0.4, p992_wetness * 0.6); SPECULAR = 0.4;
	NORMAL = bump(normalize(NORMAL), VERTEX, uv, texture(n_t, uv).xyz, rough > 0.5 ? 1.0 : 0.35);
}
#include bounce
