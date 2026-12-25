// Painted metal, wood, plastic, chrome, roofing: COLOR is the colour; roughness and metal per material, UV2.x under 1 overrides roughness.
shader_type spatial;
#define P992_CHEAP 1
global uniform float p992_night;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
uniform float rough = 0.5; uniform float metal = 0.0; uniform float dirt = 0.35;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);
instance uniform vec4 flood_geo : instance_index(1) = vec4(3.6, 3.2, 5.0, 0.0);
instance uniform vec4 cover : instance_index(2) = vec4(0.0);          // porch roof height, porch depth, its two ends along the front: what lies under it gets less sky
float cover_ao(vec3 p, vec4 cv) {
	if (cv.x <= 0.0) return 1.0;
	float inx = smoothstep(cv.z - 0.3, cv.z + 0.3, p.x) * smoothstep(cv.w + 0.3, cv.w - 0.3, p.x);
	float porch = smoothstep(cv.x + 0.05, cv.x - 0.25, p.y) * smoothstep(cv.y + 0.6, cv.y - 2.0, p.z) * step(-0.3, p.z) * inx;
	float awn = smoothstep(cv.x - 0.7, cv.x - 1.1, p.y) * smoothstep(cv.y + 3.0, cv.y + 1.5, p.z) * step(cv.y, p.z) * inx * 0.35;
	return 1.0 - 0.8 * porch - awn;
}
varying vec3 lp; varying vec3 ln;
#if P992_CHEAP
varying vec3 lit_a;   // fragment to light, not a vertex interpolator: chrome needs its own colour in the highlight
#endif
void vertex() { lp = VERTEX; ln = NORMAL; }
void fragment() {
	float n = texture(noise_t, lp.xy * 0.9 + lp.zz * 0.7).r; float n2 = texture(noise_t, lp.xz * 0.23 + lp.yy * 0.31).g;
	vec3 c = COLOR.rgb * (1.0 - dirt * 0.5 * smoothstep(0.4, 0.75, n2)) * (0.94 + 0.12 * n);
	c = mix(c, c * vec3(0.5, 0.47, 0.4), dirt * smoothstep(0.4, 0.95, ln.y) * 0.7);
	ALBEDO = c; AO = cover_ao(lp, cover); AO_LIGHT_AFFECT = 0.3; ROUGHNESS = clamp((UV2.x < 1.0 ? UV2.x : rough) + (n - 0.5) * 0.2, 0.04, 1.0); METALLIC = metal;
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);      // above the porch: the flood colour; below: warm cafe light
	EMISSION = c * mix(vec3(1.0, 0.74, 0.46) * 0.55 * step(0.01, flood.a), flood.rgb * flood.a, low) * p992_night * 3.0;
#if P992_CHEAP
	lit_a = c;
#endif
}
#if P992_CHEAP
void cheap_terms(float cover, vec3 L, vec3 N, vec3 V, vec3 lc, float atten, float directional, vec3 up, float rough, float spec, float metal, vec3 alb, float burley, out vec3 diff, out vec3 spe) {
	float nl = max(dot(N, L), 0.0);
	diff = vec3(0.0); spe = vec3(0.0);
	if (nl * atten < 0.0001 && (burley > 0.5 || directional < 0.5)) return;
	vec3 h = normalize(V + L);
	float vh = max(dot(V, h), 0.0), nv = max(dot(N, V), 0.001);
	float fc = 1.0 - vh; fc = fc * fc; fc = fc * fc * (1.0 - vh);
	if (burley > 0.5) {
		float fd = 0.5 + 2.0 * rough * vh * vh;
		float f5v = 1.0 - nv; f5v = f5v * f5v; f5v = f5v * f5v * (1.0 - nv);
		float f5l = 1.0 - nl; f5l = f5l * f5l; f5l = f5l * f5l * (1.0 - nl);
		diff = nl * cover * atten * lc / PI * (1.0 + (fd - 1.0) * f5v) * (1.0 + (fd - 1.0) * f5l) * (1.0 - metal);
	} else {
		diff = nl * cover * atten * lc / PI;
		if (directional > 0.5) diff += lc / PI * vec3(1.0, 0.93, 0.82) * max(dot(L, up), 0.0) * 0.14 * (0.5 - 0.5 * dot(N, up));
	}
	if (directional < 0.5 && rough >= 0.50 && metal <= 0.25) return;
	float nh = max(dot(N, h), 0.0);
	float a = max(rough * rough, 0.002), a2 = a * a, q = nh * nh * (a2 - 1.0) + 1.0;
	float vis = 0.5 / max(mix(2.0 * nl * nv, nl + nv, a), 0.0001);
	vec3 f0 = mix(vec3(0.04), alb, metal);
	spe = min(a2 / (PI * q * q), 400.0) * vis * (f0 + (1.0 - f0) * fc) * nl * cover * atten * lc * spec * 2.0;
}
void light() {
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz; vec3 d; vec3 s;
	cheap_terms(1.0, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, LIGHT_IS_DIRECTIONAL ? 1.0 : 0.0, up, ROUGHNESS, 0.5, metal, lit_a, 1.0, d, s);
	DIFFUSE_LIGHT += d; SPECULAR_LIGHT += s;
}
#endif
