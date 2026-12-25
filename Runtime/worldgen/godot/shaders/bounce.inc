// Lambert and GGX, plus the light that a sunlit street throws back on the walls: about a fifth of it, half of the street in shade. Without it shade turns blue and black.
void light() {
	float nl = max(dot(NORMAL, LIGHT), 0.0);
	DIFFUSE_LIGHT += nl * ATTENUATION * LIGHT_COLOR / PI;
	if (LIGHT_IS_DIRECTIONAL) {
		vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
		DIFFUSE_LIGHT += LIGHT_COLOR / PI * vec3(1.0, 0.93, 0.82) * max(dot(LIGHT, up), 0.0) * 0.14 * (0.5 - 0.5 * dot(NORMAL, up));
	}
	vec3 h = normalize(VIEW + LIGHT);
	float a = max(ROUGHNESS * ROUGHNESS, 0.002), nh = max(dot(NORMAL, h), 0.0), nv = max(dot(NORMAL, VIEW), 0.001), vh = max(dot(VIEW, h), 0.0);
	float a2 = a * a, q = nh * nh * (a2 - 1.0) + 1.0;
	float vis = 0.5 / max(mix(2.0 * nl * nv, nl + nv, a), 0.0001);
	SPECULAR_LIGHT += min(a2 / (PI * q * q), 400.0) * vis * (0.04 + 0.96 * pow(1.0 - vh, 5.0)) * nl * ATTENUATION * LIGHT_COLOR;
}
