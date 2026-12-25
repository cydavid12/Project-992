// Short stand-in for bounce.inc. The sun on a house (burley <= 0.5, metal 0) is the same Lambert, street bounce and GGX.
// A point lamp on rough plaster skips GGX: at roughness 0.7 that lobe is under one percent of the diffuse, and night runs it once per lamp.
// burley > 0.5 is the engine Disney diffuse the facade kit and furniture used to get. No street bounce there: they never had it, so adding it would show.
void cheap_terms(float cover, vec3 L, vec3 N, vec3 V, vec3 lc, float atten, float directional, vec3 up, float rough, float spec, float metal, vec3 alb, float burley, out vec3 diff, out vec3 spe) {
	float nl = max(dot(N, L), 0.0);
	diff = vec3(0.0); spe = vec3(0.0);
	// Back-facing point lamps end here. The sun on a house does not: the street bounce lights the shaded side.
	if (nl * atten < 0.0001 && (burley > 0.5 || directional < 0.5)) return;
	vec3 h = normalize(V + L);
	float vh = max(dot(V, h), 0.0), nv = max(dot(N, V), 0.001);
	float fc = 1.0 - vh; fc = fc * fc; fc = fc * fc * (1.0 - vh);   // (1-vh)^5, same value as pow, no exp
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
