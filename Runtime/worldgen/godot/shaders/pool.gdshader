#include common
varying vec3 w;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; }
void fragment() {
	vec2 q = w.xz; float t = p992_time * 0.05;
	float a = texture(noise_t, q / 3.1 + t).g, b = texture(noise_t, q / 2.3 - t * 1.2).g;
	float c = pow(1.0 - abs(a + b - 1.0), 7.0);
	ALBEDO = vec3(0.10, 0.46, 0.52) * (0.75 + 0.6 * c); ROUGHNESS = 0.03; SPECULAR = 0.5;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(a - 0.5, 0.0, b - 0.5, 0.0)).xyz * 0.10);
}
