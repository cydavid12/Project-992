// Rooms behind window glass without geometry (interior mapping). Include in a facade shader:
//   vec3 inside = p992_room(uv_m, view_t, room_m, seed, lit_share, night, tint_out);   // nits
// uv_m: metres along the wall and up; view_t: view ray in wall space (x along the wall, y up, z into the building).
float p992_h(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
vec3 p992_room(vec2 uv_m, vec3 v, vec3 room, float seed, float lit_share, float night, out float is_lit) {
	vec2 cell = floor(uv_m / room.xy), f = fract(uv_m / room.xy);
	float h0 = p992_h(cell + seed), h1 = p992_h(cell * 1.7 + seed + 3.1), h2 = p992_h(cell * 2.3 + seed + 7.7), fl = p992_h(vec2(cell.y, seed));
	// Whole floors tend to be on or off together.
	is_lit = step(1.0 - lit_share, h0 * 0.65 + fl * 0.35);
	vec3 p = vec3(f * room.xy, 0.0), d = v / max(abs(v.z), 1e-3) * abs(v.z);
	d.z = max(d.z, 1e-3);
	vec3 t = (mix(vec3(0.0), room, step(vec3(0.0), d)) - p) / ((step(vec3(0.0), d) * 2.0 - 1.0) * max(abs(d), vec3(1e-4)));
	float k = min(min(t.x, t.y), t.z);
	vec3 q = p + d * k;
	vec3 wall = mix(vec3(0.62, 0.55, 0.46), vec3(0.55, 0.6, 0.66), h1) * mix(0.75, 1.1, h2);
	vec3 c = wall;
	if (k == t.y) c = d.y > 0.0 ? vec3(0.78) : vec3(0.24, 0.17, 0.12) * mix(0.7, 1.6, h1);
	else if (k == t.z) c = wall * mix(1.0, 0.45, step(0.42, fract(q.x / room.x + h2)) * step(q.y, room.y * 0.62) * step(0.3, h1));   // furniture against the back wall
	// One ceiling lamp: falls off across the room, the lower half stays darker.
	vec3 lamp = vec3(room.x * mix(0.3, 0.7, h2), room.y * 0.94, room.z * 0.45);
	vec3 l = lamp - q;
	float e = 1.0 / (0.6 + dot(l, l)) * (0.55 + 0.45 * smoothstep(0.0, room.y, q.y));
	vec3 glow = mix(vec3(1.0, 0.66, 0.36), vec3(0.9, 0.95, 1.0), step(0.72, h1)) * mix(0.35, 1.0, h2 * h2) * 420.0;
	vec3 inside = c * e * glow * is_lit * night;
	inside += glow * 6.0 * is_lit * night * (1.0 - smoothstep(0.05, 0.16, length(l.xz))) * float(k == t.y && d.y > 0.0);
	// Curtains and blinds: some drawn, some half.
	float drop = h1 < 0.35 ? mix(0.15, 1.0, h2) : 0.0, side = h2 > 0.6 ? 0.16 : 0.0;
	float cur = max(step(1.0 - drop, f.y), max(step(f.x, side), step(1.0 - side, f.x)));
	inside = mix(inside, vec3(0.8, 0.72, 0.6) * glow * 0.045 * is_lit * night, cur * 0.92);
	return inside;
}
