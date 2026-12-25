#include common
render_mode cull_back;
// Printed paper, vinyl and lit panels of Runtime/posters. One atlas read, two noise reads (three on paper); nothing is transparent, torn paper is cut out.
// UV atlas, UV2 metres from the lower left corner, COLOR.a wear 0..1, CUSTOM0: kind + seed (0..1), width, height in metres, light at night in cd/m2.
// Kinds: 0 pasted paper, 1 sign board, 2 paper behind or on glass, 3 panel lit from behind, 4 billboard under floodlights, 5 menu in a lit case, 6 cloth banner.
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
varying flat vec4 k;
void vertex() { k = CUSTOM0; }
void fragment() {
	float kind = floor(k.x), seed = fract(k.x) * 37.0, wear = COLOR.a, night = smoothstep(0.05, 0.6, p992_night); vec2 m = UV2, s = max(k.yz, vec2(0.01));
	vec2 q = m + seed * vec2(3.1, 1.7);
	vec4 n = texture(noise_t, q * 0.62), big = texture(noise_t, vec2(q.x * 1.9, q.y * 0.17));   // blotches; streaks that run down
	vec3 c = texture(a_t, UV).rgb; float r = 0.62, sp = 0.4, em = 0.0, wall = kind < 0.5 ? 1.0 : 0.0; vec3 lit = vec3(0.0);
	vec2 d2 = min(m, s - m); float edge = min(d2.x, d2.y);
	float g = dot(c, vec3(0.3, 0.55, 0.15));
	float sun = clamp((kind > 2.5 && kind < 3.5 || kind > 4.5 && kind < 5.5 ? 0.2 : 1.0) * (0.12 + 0.75 * wear * fract(seed * 5.3)), 0.0, 0.8);
	c = mix(c, vec3(g) * vec3(0.60, 0.68, 0.74) + vec3(0.20, 0.21, 0.21), sun * vec3(0.78, 0.60, 0.42));        // red and yellow go first, blue stays
	if (wall > 0.5) {
		float fine = texture(noise_t, q * 3.7).b, rip = n.r * 0.6 + n.b * 0.25 + fine * 0.3;
		vec2 corner = vec2(fract(seed * 1.7) < 0.5 ? m.x : s.x - m.x, fract(seed * 2.9) < 0.7 ? s.y - m.y : m.y);
		float bite = step(fract(seed * 4.1), wear) * (0.10 + 0.55 * wear * fract(seed * 7.7)) * s.x;     // one corner comes off first
		float lost = max(1.0 - length(corner * vec2(1.0, 0.8)) / max(bite, 0.001), 1.0 - edge / (0.006 + 0.05 * wear * wear)) + (rip - 0.55) * 1.5;
		if (lost > 0.55) discard;
		c = mix(c, vec3(0.62, 0.59, 0.52) * (0.8 + 0.3 * fine), smoothstep(0.24, 0.30, lost));       // the white core of torn paper
		c *= 1.0 - 0.35 * smoothstep(0.012, 0.0, edge) * wear;
		r = 0.78; sp = 0.28;
		vec3 wrinkle = vec3(n.b, fine, 0.0); NORMAL = normalize(NORMAL + (dFdx(wrinkle.x + wrinkle.y * 0.35) * normalize(dFdx(VERTEX)) + dFdy(wrinkle.x + wrinkle.y * 0.35) * normalize(dFdy(VERTEX))) * -0.35 * smoothstep(0.02, 0.004, max(length(dFdx(m)), length(dFdy(m)))));
	} else if (kind < 1.5) { r = mix(0.42, 0.75, wear * n.g); c = mix(c, vec3(0.16, 0.085, 0.045), smoothstep(0.03, 0.0, edge + n.b * 0.035 - 0.012) * wear); }        // rust and chips from the rim
	else if (kind < 2.5) { r = 0.55; c *= 0.86; }
	else if (kind < 3.5) {        // tubes behind the sheet: a little brighter in stripes, darker to the rim; one box in twenty has a bad tube
		float tube = 0.86 + 0.14 * cos((m.y / s.y) * 6.2832 * 4.0), rim = smoothstep(0.0, 0.10, edge); float bad = step(0.95, fract(seed * 11.3)) * step(0.35, hash(vec2(floor(p992_time * 11.0), floor(seed)))) * step(0.3, fract(p992_time * 0.07 + seed));
		lit = c * k.w * tube * (0.55 + 0.45 * rim) * (1.0 - 0.75 * bad); em = 1.0; r = 0.09; sp = 0.5; c *= 0.72;
	} else if (kind < 4.5) {        // four floodlights on arms below, their pools run into each other upwards
		vec2 u = m / s; float f = 0.0; for (int i = 0; i < 4; i++) { float x = (u.x - (0.165 + 0.2233 * float(i))) * s.x; f += exp(-x * x / (0.8 + 5.0 * u.y * s.y)) * mix(1.15, 0.42, u.y); }
		lit = c * vec3(1.0, 0.95, 0.86) * k.w * (0.12 + f); em = 1.0; r = 0.5; sp = 0.35;
		c *= 1.0 - 0.10 * smoothstep(0.02, 0.0, abs(fract(m.x / 3.65) - 0.5) * 3.65) - 0.07 * (big.r - 0.5) * wear;
	} else if (kind < 5.5) { lit = c * vec3(1.0, 0.86, 0.66) * k.w * mix(0.5, 1.25, smoothstep(0.0, 1.0, m.y / s.y)); em = 1.0; r = 0.10; sp = 0.5; }
	else { float fold = sin(m.x * 3.1 + n.r * 4.0) * exp(-edge * 1.2); c *= 1.0 + 0.09 * fold; r = 0.7; }
	float dirt = kind > 1.5 && kind < 2.5 ? 0.0 : wear;
	c *= mix(vec3(1.0), vec3(0.58, 0.54, 0.47), dirt * (0.55 * smoothstep(0.55, 0.95, big.r) * smoothstep(0.0, 0.35, m.y / s.y) + 0.35 * smoothstep(0.5, 0.9, n.g)));
	float wet = kind > 1.5 && kind < 3.5 ? 0.0 : p992_wetness; c *= 1.0 - wet * (wall > 0.5 ? 0.30 : 0.10); r = mix(r, r * 0.45, wet * 0.8);
	ALBEDO = c; ROUGHNESS = clamp(r, 0.05, 1.0); SPECULAR = sp; METALLIC = 0.0; EMISSION = lit * em * night;
}
#include bounce
