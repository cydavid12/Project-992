varying vec4 CUSTOM0_v;
void wall_colour(vec2 p, vec3 wn, vec3 wp, float top, float base, vec4 col, out vec3 c, out float r) {
	float age = col.a;
	vec4 a = texture(a_t, p / size);
	vec2 o = vec2(CUSTOM0_v.x * 0.37, CUSTOM0_v.x * 0.11);
	float big = texture(noise_t, p / 19.0 + o).r, mid = texture(noise_t, p / 6.1 + o).g;
	float st = texture(noise_t, vec2(p.x / 7.0, p.y / 23.0) + o).a;
	vec3 g = texture(g_t, p / 5.0 + o).rgb / 0.4;
	vec3 t = col.rgb * mix(0.93, 1.03, big);
	t *= mix(vec3(1.0), clamp(g, 0.55, 1.15), 0.45 * age);
	float vert = 1.0 - abs(wn.y);
	// rain streaks from the top, splash at the foot, soot under the coping
	float dtop = max(top - p.y, 0.0), foot = max(wp.y - base, 0.0);
	float s = smoothstep(0.62, 0.95, st) * exp(-dtop * 0.22) * float(top > 0.01) + 0.35 * smoothstep(0.7, 1.0, st);
	t *= mix(vec3(1.0), vec3(0.62, 0.60, 0.55), clamp(s * age * vert, 0.0, 0.8));
	float sp = exp(-foot * 2.2) * (0.35 + 0.65 * mid) * vert * float(base != 0.0);
	t *= mix(vec3(1.0), vec3(0.55, 0.51, 0.44), clamp(sp * (0.35 + 0.65 * age), 0.0, 0.8));
	t *= 1.0 - 0.45 * age * max(wn.y, 0.0) * smoothstep(0.25, 0.8, mid);
	c = mix(vec3(1.0), a.rgb / 0.4, 0.55) * t;
	r = clamp(0.56 + 0.3 * a.a + 0.16 * (mid - 0.5) + 0.14 * clamp(s + sp, 0.0, 1.0) * age, 0.4, 1.0);      // dirt is dull, clean paint has a faint sheen
}
// Plaster is never flat: waves of a few millimetres over half a metre to three metres, which only raking light shows. Without them a wall looks like clay. px: metres per pixel
vec3 wall_waves(vec3 n, vec3 vtx, vec2 p, float px, float age) {
	float k = (1.0 - smoothstep(0.04, 0.16, px)) * (0.6 + 0.8 * age);
	if (k < 0.01) return n;
	const float D = 0.16;      // read blurred: only the slow waves, the fine grain comes from the scan
	vec2 a = texture(noise_t, p / 5.3, 4.0).rg, b = texture(noise_t, (p + vec2(D, 0.0)) / 5.3, 4.0).rg, c = texture(noise_t, (p + vec2(0.0, D)) / 5.3, 4.0).rg;
	vec2 e = vec2(dot(b - a, vec2(1.0, 0.5)), dot(c - a, vec2(1.0, 0.5))) * k * 0.11;
	return bump(n, vtx, p, vec3(clamp(e, -0.12, 0.12) * 0.5 + 0.5, 1.0), 1.0);
}
// Edges take the knocks and the weather: paint chipped down to pale render, dirt in the chips. d: metres to the edge
void wall_wear(float d, vec2 p, float age, float px, inout vec3 c, inout float r) {
	float n = texture(noise_t, p / 0.9).g * 0.6 + texture(noise_t, p / 0.23).r * 0.4;
	float reach = 0.02 + 0.09 * age, chip = smoothstep(0.0, 0.12 + px, n - 0.63 - 0.30 * d / reach) * step(d, reach * 1.2) * (1.0 - smoothstep(0.03, 0.12, px));
	c = mix(c, mix(vec3(0.50, 0.47, 0.42), vec3(0.36, 0.33, 0.29), smoothstep(0.62, 0.8, n)), chip * (0.35 + 0.5 * age)); r = mix(r, 0.95, chip);
}
