// The light of every wall: Lambert and GGX, plus what a sunlit street throws back onto the walls: about a fifth of it, half the street in shade. Without it shade turns blue and black.
// Half of the first value (0.14): since the street probes carry the lit street into the ambient light it was counted twice, and shade on a wall was nearly as light as the sun beside it.
// It runs once per lamp and pixel, 20 to 28 times at night, so a lamp takes the shortest way: Lambert alone on anything rougher than 0.5 (its highlight there is under one percent of the diffuse light).
// LIGHT_IS_DIRECTIONAL is a constant at each of the engine's calls: the compiler keeps only the half that belongs to it.
// cover scales only the direct beam, so a window recess can block the sun and still take the bounced light. Built-ins are arguments on purpose: a helper does not see them.
void street_light(float cover, vec3 L, vec3 N, vec3 V, vec3 lc, float atten, bool sun, mat4 view, float rough, inout vec3 diff, inout vec3 spe) {
	float nl = max(dot(N, L), 0.0); vec3 beam = lc * (nl * cover * atten);
	diff += beam * (1.0 / PI);
	if (sun) { vec3 up = view[1].xyz; diff += lc * vec3(1.0, 0.93, 0.82) * (max(dot(L, up), 0.0) * 0.07 / PI * (0.5 - 0.5 * dot(N, up))); }
	if (nl > 0.0 && (sun || rough < 0.5)) {
		vec3 h = normalize(V + L);
		float a = max(rough * rough, 0.002), nh = max(dot(N, h), 0.0), nv = max(dot(N, V), 0.001), vh = clamp(dot(V, h), 0.0, 1.0);
		float a2 = a * a, q = nh * nh * (a2 - 1.0) + 1.0, f = 1.0 - vh, f2 = f * f;
		spe += beam * (min(a2 / (PI * q * q), 400.0) * 0.5 / max(mix(2.0 * nl * nv, nl + nv, a), 0.0001) * (0.04 + 0.96 * f2 * f2 * f));
	}
}
#ifndef P992_OWN_LIGHT
void light() { street_light(1.0, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, LIGHT_IS_DIRECTIONAL, VIEW_MATRIX, ROUGHNESS, DIFFUSE_LIGHT, SPECULAR_LIGHT); }
#endif
