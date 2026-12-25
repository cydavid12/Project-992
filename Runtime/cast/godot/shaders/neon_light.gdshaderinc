// What signs, tubes, floodlit fronts and lit ground floors throw on ground and cars: one small picture of the district from above (neon_city.gd), no lamps.
// p992_neon_at = (x and z of the picture's corner on the map, 1 / its side in metres, strength; 0 = off, nothing is read). w = place on the map (world + p992_origin).
#define P992_NEON
global uniform sampler2D p992_neon_map : filter_linear, repeat_disable;
global uniform vec4 p992_neon_at;
vec3 p992_neon_from(vec2 at, out vec2 q) {      // nits on a white sheet lying at `at`; q = place in the left half of the picture
	vec2 u = (at - p992_neon_at.xy) * p992_neon_at.z; vec2 e = smoothstep(vec2(0.0), vec2(0.08), u) * smoothstep(vec2(1.0), vec2(0.92), u); q = vec2(clamp(u.x, 0.002, 0.998) * 0.5, u.y);
	vec3 c = textureLod(p992_neon_map, q, 0.0).rgb; return c * c * (8.0 * p992_neon_at.w * e.x * e.y);
}
// ground: 1 read, wet ground 2 (a smear of colour towards the signs). view = from the eye to the ground
vec3 p992_neon_ground(vec3 w, vec3 view, vec3 albedo, float rough, float wet) {
	if (p992_neon_at.w < 0.004) return vec3(0.0);
	vec2 q; vec3 c = p992_neon_from(w.xz, q) * albedo;
	if (wet > 0.05) { vec3 far_ = p992_neon_from(w.xz + view.xz / max(-view.y, 0.12) * 2.2, q); c += far_ * wet * (0.05 + 0.75 * pow(1.0 - clamp(-view.y, 0.0, 1.0), 5.0)) * (1.0 - 0.5 * rough); }
	return c;
}
// upright and curved things (cars): 2 reads. n = normal and view = direction on the map, coat = gloss
vec3 p992_neon_body(vec3 w, vec3 n, vec3 view, vec3 albedo, float coat) {
	if (p992_neon_at.w < 0.004) return vec3(0.0);
	vec2 q; vec3 c = p992_neon_from(w.xz, q); vec3 d = textureLod(p992_neon_map, q + vec2(0.5, 0.0), 0.0).rgb; vec2 h = d.xy * 2.0 - 1.0; float side = d.z * 8.0;
	vec3 r = reflect(view, n); float shine = pow(max(dot(normalize(r.xz + 1e-4), h) * sqrt(max(1.0 - r.y * r.y, 0.0)), 0.0), 6.0) * smoothstep(-0.05, 0.2, r.y) * smoothstep(0.95, 0.5, r.y);
	return c * (albedo * (max(n.y, 0.0) + side * max(dot(n.xz, h) * 0.85 + 0.15 * length(h), 0.0)) + coat * shine * side * (0.05 + 0.6 * pow(1.0 - clamp(-dot(view, n), 0.0, 1.0), 5.0)));
}
