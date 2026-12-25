varying vec4 CUSTOM0_v;
varying float wall_span;   // UV2.y, copied in the vertex. A helper cannot read UV2 on the compatibility renderer, and the game's Vulkan path shares this.
// Integer part of the seed. The wall stores seed*97; the facade stores floor(seed)+a fraction. floor() agrees.
float wall_house() { return floor(CUSTOM0_v.x + 1e-4); }
float wall_fresh() { return step(hash(vec2(wall_house(), 2.2)), 0.18); }   // about one house in five was painted this year
float wall_sheen() { return hash(vec2(wall_house(), 8.2)); }
// House walls put their length in UV2.y. A facade puts the window height share there: both sit above 0.04. Barriers, sills and roofs leave 0, so they keep one shared scale.
float wall_vary() { return step(0.04, wall_span); }
float wall_grain() { return mix(1.0, mix(0.55, 1.90, hash(vec2(wall_house(), 5.5))), wall_vary()); }

// edge: metres to the house corner, metres below a sill or head, metres to a downpipe. 1e4 means the mesh did not say.
void wall_colour(vec2 p, vec3 wn, vec3 wp, float top, float base, vec4 col, vec3 edge, out vec3 c, out float r) {
	float age = col.a, vary = wall_vary(), fresh = wall_fresh() * vary, worn = mix(age, age * 0.18, fresh);
	vec4 a = texture(a_t, p / (size * wall_grain()));
	vec2 o = vec2(CUSTOM0_v.x * 0.37, CUSTOM0_v.x * 0.11);
	float big = texture(noise_t, p / 19.0 + o).r, mid = texture(noise_t, p / 6.1 + o).g;
	float st = smoothstep(0.35, 0.85, big * 0.45 + mid * 0.55);   // no streaks here: the same comb of runs on every wall read as wood. Real runs are decals (wg_grime.py)
	vec3 g = texture(g_t, p / 5.0 + o).rgb / 0.4;
	vec3 t = col.rgb * mix(0.93, 1.03, big);
	t *= mix(vec3(1.0), clamp(g, 0.55, 1.15), 0.45 * worn);
	float vert = 1.0 - abs(wn.y);
	float dtop = max(top - p.y, 0.0), foot = max(wp.y - base, 0.0);
	float s = st * exp(-dtop * 1.1) * float(top > 0.01) * 0.7;
	t *= mix(vec3(1.0), vec3(0.62, 0.60, 0.55), clamp(s * worn * vert, 0.0, 0.8));
	float sp = exp(-foot * 2.2) * (0.35 + 0.65 * mid) * vert * float(base != 0.0);
	t *= mix(vec3(1.0), vec3(0.55, 0.51, 0.44), clamp(sp * (0.35 + 0.65 * worn), 0.0, 0.8));
	float damp = exp(-foot * 1.35) * vert * worn * vary * smoothstep(0.4, 0.82, mid) * float(base != 0.0);
	t = mix(t, t * vec3(0.68, 0.75, 0.64), clamp(damp * 0.5, 0.0, 0.28));          // algae in the splash line, not a blotch up the wall
	t *= 1.0 - 0.45 * worn * max(wn.y, 0.0) * smoothstep(0.25, 0.8, mid);
	if (edge.x < 20.0) t *= mix(vec3(1.0), vec3(0.60, 0.56, 0.48), clamp(exp(-edge.x * 2.6) * vert * worn * (0.4 + 0.6 * mid), 0.0, 0.55));
	if (edge.y < 20.0) t *= mix(vec3(1.0), vec3(0.52, 0.49, 0.43), clamp(exp(-edge.y * 3.4) * vert * worn * (0.35 + 0.65 * st), 0.0, 0.6));
	float pxw = max(length(fwidth(p)), 1e-4);   // outside the branch: a pipe is a few centimetres, and a divergent fwidth shimmers
	if (edge.z < 0.28) {
		float band = exp(-edge.z * edge.z / 0.0022) * vert * worn * (1.0 - smoothstep(0.035, 0.10, pxw));
		t *= mix(vec3(1.0), vec3(0.46, 0.43, 0.38), clamp(band * 0.8, 0.0, 0.5));   // the drip under a downpipe; gone once it is thinner than a pixel
	}
	c = mix(vec3(1.0), a.rgb / 0.4, 0.55) * t;
	float nse = hash(vec2(wall_house(), 3.1));
	r = clamp(0.56 + 0.3 * a.a + 0.16 * (mid - 0.5) + 0.14 * clamp(s + sp + damp, 0.0, 1.0) * worn + vary * ((nse - 0.5) * 0.22 - wall_sheen() * 0.10 - fresh * 0.06), 0.32, 1.0);
}
// Plaster is never flat: waves of a few millimetres, which only raking light shows. px: metres per pixel. Grain scale is per house; the tangent stays in metres.
vec3 wall_waves(vec3 n, vec3 vtx, vec2 p, float px, float age) {
	float k = (1.0 - smoothstep(0.04, 0.16, px)) * (0.6 + 0.8 * age);
	if (k < 0.01) return n;
	const float D = 0.16;
	vec2 q = p / wall_grain();
	vec2 a = texture(noise_t, q / 5.3, 4.0).rg, b = texture(noise_t, (q + vec2(D, 0.0)) / 5.3, 4.0).rg, c = texture(noise_t, (q + vec2(0.0, D)) / 5.3, 4.0).rg;
	vec2 e = vec2(dot(b - a, vec2(1.0, 0.5)), dot(c - a, vec2(1.0, 0.5))) * k * 0.11;
	return bump(n, vtx, p, vec3(clamp(e, -0.12, 0.12) * 0.5 + 0.5, 1.0), 1.0);
}
// Edges take the knocks: paint chipped to pale render. d: metres to the nearest edge that wears (coping, corner, sill).
void wall_wear(float d, vec2 p, float age, float px, inout vec3 c, inout float r) {
	float n = texture(noise_t, p / 0.9).g * 0.6 + texture(noise_t, p / 0.23).r * 0.4;
	float hs = wall_house(); n -= 0.16 * smoothstep(-0.35, 0.25, sin(p.x * 0.83 + hs * 1.7) * sin(p.y * 1.21 + hs * 2.9) + 0.35 * sin(p.x * 2.3 + p.y * 1.7));   // most edges are whole, some stretches are chipped
	float reach = 0.02 + 0.09 * age, chip = smoothstep(0.0, 0.12 + px, n - 0.63 - 0.30 * d / reach) * step(d, reach * 1.2) * (1.0 - smoothstep(0.03, 0.12, px));
	c = mix(c, mix(vec3(0.50, 0.47, 0.42), vec3(0.36, 0.33, 0.29), smoothstep(0.62, 0.8, n)), chip * (0.35 + 0.5 * age)); r = mix(r, 0.95, chip);
}
// A few hairline cracks and, rarely, a patch of newer paint. No texture read: a read here would still run on a far pixel. Fades with the pixel so it cannot shimmer.
void wall_marks(vec2 p, float age, float px, inout vec3 c) {
	if (wall_span <= 0.04) return;
	float worn = mix(age, age * 0.18, wall_fresh());
	vec2 pg = p / vec2(3.6, 2.4);
	vec2 id = floor(pg), f = fract(pg);
	float ph = hash(id + wall_house() + 4.0);
	float ew = max(px / 2.6, 0.025);
	float rect = step(0.962, ph) * smoothstep(0.0, ew, min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y)) - 0.16);
	vec3 paint = c * vec3(0.95 + 0.08 * hash(id + 1.2), 0.97 + 0.05 * hash(id + 2.4), 0.94 + 0.06 * hash(id + 3.6));
	c = mix(c, paint, rect * worn * (1.0 - smoothstep(0.07, 0.18, px)));
	if (worn < 0.32 || px > 0.07) return;
	vec2 g = p / vec2(1.25, 0.95);
	vec2 cid = floor(g); vec2 cf = fract(g);
	if (hash(cid + wall_house()) < 0.91) return;
	float ang = hash(cid + 3.7), b = 0.22 + 0.56 * hash(cid + 8.1);
	float dist = ang < 0.33 ? abs(cf.x - b) * 1.25 : (ang < 0.66 ? abs(cf.y - b) * 0.95 : abs(cf.y - cf.x * 0.55 - (b - 0.3)) * 0.9);
	float along = ang < 0.33 ? cf.y : cf.x;
	float seg = smoothstep(0.06, 0.18, along) * smoothstep(0.94, 0.72, along);
	float thick = max(px * 1.15, 0.0035);   // not named w: that varying is the world position, and this compiler will not shadow it
	c *= 1.0 - smoothstep(thick * 1.5, thick * 0.35, dist) * (0.0032 / thick) * seg * (0.45 + 0.4 * worn);
}
