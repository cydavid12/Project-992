#include common
// Ribbed metal: corrugated cladding (kind 0) and roller doors (kind 1)
uniform int kind = 0;
void fragment() {
	float x = kind == 0 ? UV.x / 0.25 : UV.y / 0.11; float f = clamp(fwidth(x) * 1.5, 0.0, 1.0);
	float h = sin(x * TAU);
	float n = texture(noise_t, UV / vec2(6.0, 18.0)).a, b = texture(noise_t, UV / 9.0).r;
	vec3 c = COLOR.rgb * mix(0.72, 1.02, b) * mix(vec3(1.0), vec3(0.66, 0.52, 0.42), smoothstep(0.8, 1.0, n) * 0.5) * mix(0.85 + 0.15 * h, 0.85, f);
	float r = 0.5, sp = 0.5; wet_wall(c, r, sp, (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz, UV.x, 1.0, 9.0, 1.4, 1.0);
	ALBEDO = c; ROUGHNESS = r; SPECULAR = sp; METALLIC = 0.15;
	vec3 a = kind == 0 ? dFdx(VERTEX) * dFdx(x) + dFdy(VERTEX) * dFdy(x) : (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	NORMAL = normalize(NORMAL + normalize(a + 1e-6) * cos(x * TAU) * 0.45 * (1.0 - f));
}
