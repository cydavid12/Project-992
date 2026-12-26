#include common
#ifndef P992_KIND
#define P992_KIND -1
#endif
render_mode diffuse_burley, specular_schlick_ggx;
// All surfaces of the ground. kind: 0 plain, 1 asphalt with the wear map of its tile, 2 pavement slabs, 3 vegetation, 4 sand
uniform int kind = 0;
uniform vec3 tint : source_color = vec3(0.4);
uniform float size = 3.0;
uniform float bumpiness = 1.0;
uniform float rough = 0.0;
uniform float slab = 1.5;
uniform vec3 tint2 : source_color = vec3(0.4);
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wear_t : filter_linear_mipmap, repeat_disable, hint_default_black;
varying vec3 w;
varying vec3 tl;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; tl = VERTEX; }
void fragment() {
	vec2 uv = UV / size;
	float big = texture(noise_t, w.xz / 61.0).r, mid = texture(noise_t, w.xz / 17.3).g;
#if P992_KIND < 0 || P992_KIND == 1 || P992_KIND == 3
	float fine = texture(noise_t, w.xz / 3.1).g;
#endif
	// a second reading, turned and at another scale, takes over in patches: hides the repeat. Slabs (kind 2) never take it, and only where the patches meet are both needed
#if P992_KIND == 2
	vec4 a = texture(a_t, uv); vec3 nm = texture(n_t, uv).xyz;
#else
	vec2 uv2 = mat2(vec2(0.829, 0.559), vec2(-0.559, 0.829)) * uv * 0.83 + 0.37;
	float q = kind == 2 ? 0.0 : smoothstep(0.42, 0.58, mid);
	bool two = quad_all(p992_once > 0.5 && q >= 1.0), both = !two && kind != 2 && !quad_all(p992_once > 0.5 && q <= 0.0);      // a quad reads together, or the edge of a patch takes its mip level from pixels that never read
	vec4 a = two ? texture(a_t, uv2) : texture(a_t, uv); vec3 nm = two ? texture(n_t, uv2).xyz : texture(n_t, uv).xyz;      // not one read at a chosen place: the jump between the two would spoil the mip level
	if (both) { a = mix(a, texture(a_t, uv2), q); nm = mix(nm, texture(n_t, uv2).xyz, q); }
#endif
	vec3 c = a.rgb / 0.4;
	float r = clamp(a.a + rough, 0.05, 1.0);
	float nk = bumpiness;
	vec3 t = tint;
	float wet = p992_wetness;
#if P992_KIND < 0 || P992_KIND == 1
	if (kind == 1) {
		vec4 m = texture(wear_t, tl.xz / 256.0);                    // r wheel paths, g oil line, b distance to the kerb, a repairs
		c = mix(vec3(1.0), c, 0.85);
		t *= mix(0.88, 1.13, big) * mix(0.93, 1.07, mid);
		t *= 1.0 + 0.10 * m.r - 0.30 * m.g * (0.6 + 0.6 * fine);
		t = mix(t, t * vec3(0.82, 0.79, 0.74), (1.0 - m.b) * (0.35 + 0.5 * fine));
		if (m.a > 0.02) t *= mix(1.0, 0.68 + 0.5 * m.a, smoothstep(0.1, 0.2, m.a));
		// hairline cracks, sealed with dark bitumen
		float k = abs(texture(noise_t, w.xz / 23.0).r - 0.5) + 0.35 * abs(texture(noise_t, w.xz / 5.0).g - 0.5) * 0.12;
		float cw = fwidth(k);
		float crack = (1.0 - smoothstep(0.0025, 0.0025 + max(cw, 0.002), k)) * smoothstep(0.52, 0.75, texture(noise_t, w.xz / 97.0 + 0.3).r) * clamp(0.006 / max(cw, 0.0001), 0.0, 1.0);
		t *= 1.0 - 0.55 * crack;
		r = clamp(r - 0.10 * m.r - 0.22 * m.g + 0.05, 0.3, 1.0);
	}
#endif
#if P992_KIND < 0 || P992_KIND == 2
	if (kind == 2) {
		vec2 g = UV / slab, id = floor(g), f = fract(g);
		vec2 aa = fwidth(g);
		vec2 e = min(f, 1.0 - f) * slab;
		float j = 1.0 - smoothstep(0.004, 0.004 + max(aa.x, aa.y) * slab + 0.004, min(e.x, e.y));
		j *= clamp(0.012 / max(max(aa.x, aa.y) * slab, 1e-5), 0.0, 1.0);
		float h = hash(id + 7.0);
		t *= mix(0.86, 1.08, h) * mix(0.88, 1.08, big);
		t *= 1.0 - 0.5 * j;
		t *= 1.0 - 0.20 * smoothstep(0.62, 0.95, mid) - 0.12 * (1.0 - smoothstep(0.0, 0.10, min(e.x, e.y)));
		float gum = smoothstep(0.965, 0.985, texture(noise_t, w.xz / 1.7).b) ;
		t *= 1.0 - 0.28 * gum * smoothstep(0.4, 0.7, big);
	}
#endif
#if P992_KIND < 0 || P992_KIND == 3
	if (kind == 3) {
		t = mix(tint, tint2, smoothstep(0.35, 0.85, mix(big, mid, 0.5)));
		t *= mix(0.80, 1.15, fine);
		r = 0.92;
	}
#endif
#if P992_KIND < 0 || P992_KIND == 4
	if (kind == 4) {
		t *= mix(0.86, 1.08, mid) * mix(0.9, 1.06, big);
		float low = 1.0 - smoothstep(0.25, 0.75, w.y + 0.25 * (big - 0.5));     // wet band at the water
		t *= mix(1.0, 0.45, low);
		r = mix(r, 0.22, low * 0.8);
	}
#endif
#if P992_KIND < 0 || P992_KIND == 0
	if (kind != 1 && kind != 2 && kind != 3 && kind != 4) {
		t *= mix(0.80, 1.12, big) * mix(0.90, 1.08, mid);
	}
#endif
	vec3 col = clamp(c, 0.0, 2.2) * t;
	float pud = wet * smoothstep(0.62 - 0.35 * wet, 0.72, mix(big, mid, 0.55)) * float(kind == 1 || kind == 2 || kind == 0);
	col *= mix(1.0, 0.52, wet * float(kind != 3) * (1.0 - 0.3 * float(kind == 4)));
	r = mix(r, mix(0.34, 0.04, pud), wet * (kind == 3 ? 0.4 : 1.0));
	nk *= 1.0 - 0.9 * pud;
	ALBEDO = col;
	ROUGHNESS = r;
	SPECULAR = kind == 3 ? 0.25 : 0.5;
	NORMAL = bump(normalize(NORMAL), VERTEX, uv, nm, nk);
}
