#include common
varying vec3 w;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, max(-dot(v, n), 0.03));
	float ty = (d.y > 0.0 ? UV2.y - UV.y : UV.y + 1.0) / max(abs(d.y), 0.01);
	vec3 h = vec3(UV, 0.0) + d * ty;
	float k = exp(-h.z * 0.16);
	vec3 c = (d.y > 0.0 ? vec3(0.30) : vec3(0.20)) * k * 0.6 + 0.012;
	if (d.y <= 0.0 && h.z > 1.5 && h.z < 6.5) { float id = floor(h.x / 2.6); if (fract(h.x / 2.6) > 0.16 && hash(vec2(id, floor(w.x))) > 0.3) c = mix(vec3(0.05), vec3(0.35), hash(vec2(id, 3.0))) * k; }
	// rows of tubes under the ceiling with dark between them, some groups out of order
	float far = smoothstep(0.3, 1.2, fwidth(UV.x)), dz = abs(fract(h.z / 5.7 + 0.2) - 0.5) * 5.7, dead = step(0.22, hash(vec2(floor(h.x / 8.1), floor(w.y / 2.0)))), tube = d.y > 0.0 ? step(dz, 0.09) * step(fract(h.x / 2.4), 0.55) * dead : 0.0;
	float pool = mix((0.10 + 1.7 * exp(-dz * dz * 0.6)) * mix(0.2, 1.0, dead) + tube * 14.0 * k, 0.75, far);
	ALBEDO = c; ROUGHNESS = 1.0; SPECULAR = 0.0;
	EMISSION = vec3(1.0, 0.95, 0.85) * c * pool * 160.0 * smoothstep(0.05, 0.6, p992_night);
}
