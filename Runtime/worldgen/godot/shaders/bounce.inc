// Lambert and GGX, plus the light a sunlit street throws back onto the walls: about a fifth of it, half the street in shade. Without it shade turns blue and black.
// Built-ins are arguments on purpose: the compatibility renderer does not see UV2 or LIGHT inside a helper, and Forward+ shares this file.
// cover scales only the direct beam, so a window recess can block the sun and still take the bounced light.
// spec * 2: Godot's default SPECULAR is 0.5, so a material that never sets it is unchanged. Paint sheen and glass need this or the value is ignored.
void street_terms(float cover, vec3 L, vec3 N, vec3 V, vec3 lc, float atten, float directional, vec3 up, float rough, float spec, out vec3 diff, out vec3 spe) {
	float nl = max(dot(N, L), 0.0);
	diff = nl * cover * atten * lc / PI;
	if (directional > 0.5) diff += lc / PI * vec3(1.0, 0.93, 0.82) * max(dot(L, up), 0.0) * 0.14 * (0.5 - 0.5 * dot(N, up));
	vec3 h = normalize(V + L);
	float a = max(rough * rough, 0.002), nh = max(dot(N, h), 0.0), nv = max(dot(N, V), 0.001), vh = clamp(dot(V, h), 0.0, 1.0);
	float a2 = a * a, q = nh * nh * (a2 - 1.0) + 1.0;
	float vis = 0.5 / max(mix(2.0 * nl * nv, nl + nv, a), 0.0001);
	spe = min(a2 / (PI * q * q), 400.0) * vis * (0.04 + 0.96 * pow(1.0 - vh, 5.0)) * nl * cover * atten * lc * spec * 2.0;
}
// The entry point, not a helper: built-ins are legal here, and every include of this file gets the same street light. A shader with its own light() must not include this.
void light() {
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	vec3 d; vec3 s;
	street_terms(1.0, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, LIGHT_IS_DIRECTIONAL ? 1.0 : 0.0, up, ROUGHNESS, 0.5, d, s);   // SPECULAR is not visible in light() here. 0.5*2 matches the old lobe.
	DIFFUSE_LIGHT += d; SPECULAR_LIGHT += s;
}
