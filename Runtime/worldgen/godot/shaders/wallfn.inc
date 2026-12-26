// Plaster of a house wall. Texture reads of a near pixel: plaster 1, dirt 1, streaks 1, waves 1, and 2 more only within a hand's breadth of an edge. Before the maps were packed it was 11.
uniform sampler2D p_t : filter_linear_mipmap_anisotropic, repeat_enable;     // rg slope, b brightness (square root of 0.4 times the mean), a roughness: packed by pack.gd from <set>_a and <set>_n
uniform vec4 p_mean = vec4(0.5, 0.5, 0.632, 0.6);                                // mean of p_t
uniform sampler2D d_t : source_color, filter_linear_mipmap, repeat_enable;     // rgb grime, a cloudy noise, both 5 m wide
uniform sampler2D wave_t : filter_linear_mipmap, repeat_enable;                // rg slope of soft noise, 5.3 m wide
varying flat vec4 CUSTOM0_v;
varying flat float wall_span;   // UV2.y, copied in the vertex. A helper cannot read UV2 on the compatibility renderer, and the game's Vulkan path shares this.
// Integer part of the seed. The wall stores seed*97; the facade stores floor(seed)+a fraction. floor() agrees.
float wall_house() { return floor(CUSTOM0_v.x + 1e-4); }
float wall_fresh() { return step(hash(vec2(wall_house(), 2.2)), 0.18); }   // about one house in five was painted this year
float wall_sheen() { return hash(vec2(wall_house(), 8.2)); }
// House walls put their length in UV2.y. A facade puts the window height share there: both sit above 0.04. Barriers, sills and roofs leave 0, so they keep one shared scale.
float wall_vary() { return step(0.04, wall_span); }
float wall_grain() { return mix(1.0, mix(0.55, 1.90, hash(vec2(wall_house(), 5.5))), wall_vary()); }

// m: the plaster at this place (p_t). px: metres per pixel. edge: metres to the house corner, metres below a sill or head, metres to a downpipe. 1e4 means the mesh did not say.
// What goes into r is read again in the engine's pre-pass (normals and roughness), what goes only into c is not: streaks stay out of r.
void wall_colour(vec2 p, float px, vec4 m, vec3 wn, vec3 wp, float top, float base, vec4 col, vec3 edge, out vec3 c, out float r) {
	float age = col.a, vary = wall_vary(), fresh = wall_fresh() * vary, worn = mix(age, age * 0.18, fresh);
	vec2 o = vec2(CUSTOM0_v.x * 0.37, CUSTOM0_v.x * 0.11);
	vec4 dirt = texture(d_t, p / 5.0 + o); float mid = dirt.a;
	vec2 run = texture(noise_t, vec2(p.x / 7.0, p.y / 23.0) + o).ra; float st = run.y;
	vec3 t = col.rgb * mix(0.93, 1.03, run.x);
	t *= mix(vec3(1.0), clamp(dirt.rgb / 0.4, 0.55, 1.15), 0.45 * worn);
	float vert = 1.0 - abs(wn.y);
	float dtop = max(top - p.y, 0.0), foot = max(wp.y - base, 0.0);
	float s = smoothstep(0.62, 0.95, st) * exp(-dtop * 0.22) * float(top > 0.01) + 0.35 * smoothstep(0.7, 1.0, st);
	t *= mix(vec3(1.0), vec3(0.62, 0.60, 0.55), clamp(s * worn * vert, 0.0, 0.8));
	float sp = 0.0, damp = 0.0;
	if (base != 0.0 && foot < 6.0) {                                                // splash and algae: nothing of them is left above 6 m
		float e = exp(-foot * 1.35) * vert; sp = exp(-foot * 2.2) * (0.35 + 0.65 * mid) * vert;
		t *= mix(vec3(1.0), vec3(0.55, 0.51, 0.44), clamp(sp * (0.35 + 0.65 * worn), 0.0, 0.8));
		damp = e * worn * vary * smoothstep(0.4, 0.82, mid);
		t = mix(t, t * vec3(0.68, 0.75, 0.64), clamp(damp * 0.5, 0.0, 0.28));          // algae in the splash line, not a blotch up the wall
	}
	t *= 1.0 - 0.45 * worn * max(wn.y, 0.0) * smoothstep(0.25, 0.8, mid);
	if (edge.x < 4.0) t *= mix(vec3(1.0), vec3(0.60, 0.56, 0.48), clamp(exp(-edge.x * 2.6) * vert * worn * (0.4 + 0.6 * mid), 0.0, 0.55));
	if (edge.y < 4.0) t *= mix(vec3(1.0), vec3(0.52, 0.49, 0.43), clamp(exp(-edge.y * 3.4) * vert * worn * (0.35 + 0.65 * st), 0.0, 0.6));
	if (edge.z < 0.28) {
		float band = exp(-edge.z * edge.z / 0.0022) * vert * worn * (1.0 - smoothstep(0.035, 0.10, px));
		t *= mix(vec3(1.0), vec3(0.46, 0.43, 0.38), clamp(band * 0.8, 0.0, 0.5));   // the drip under a downpipe; gone once it is thinner than a pixel
	}
	c = mix(1.0, m.b * m.b * 2.5, 0.55) * t;
	float nse = hash(vec2(wall_house(), 3.1));
	r = clamp(0.56 + 0.3 * m.a + 0.16 * (mid - 0.5) + 0.14 * clamp(sp + damp, 0.0, 1.0) * worn + vary * ((nse - 0.5) * 0.22 - wall_sheen() * 0.10 - fresh * 0.06), 0.32, 1.0);
}
// Plaster is never flat: waves of a few millimetres, which only raking light shows. The slope adds to that of the grain, so both need one tangent frame. Grain scale is per house; the tangent stays in metres.
vec2 wall_slope(vec2 p, float px, float age, vec4 m, float grain) {
	vec2 e = (m.xy * 2.0 - 1.0) * grain; float k = (1.0 - smoothstep(0.04, 0.16, px)) * (0.6 + 0.8 * age);
	if (k > 0.01) e += clamp((textureLod(wave_t, p / (wall_grain() * 5.3), log2(max(px * 48.3, 1.0))).rg - 0.5) * k * 0.066, -0.12, 0.12);
	return e;
}
// Edges take the knocks: paint chipped to pale render. d: metres to the nearest edge that wears (coping, corner, sill). Everywhere else nothing is read.
void wall_wear(float d, vec2 p, float age, float px, inout vec3 c, inout float r) {
	float reach = 0.02 + 0.09 * age;
	if (d > reach * 1.2 || px > 0.12) return;
	float n = textureLod(noise_t, p / 0.9, log2(max(px * 569.0, 1.0))).g * 0.6 + textureLod(noise_t, p / 0.23, log2(max(px * 2226.0, 1.0))).r * 0.4;      // the level is worked out: neighbours outside the reach do not read, so the engine could not
	float chip = smoothstep(0.0, 0.12 + px, n - 0.63 - 0.30 * d / reach) * (1.0 - smoothstep(0.03, 0.12, px));
	c = mix(c, mix(vec3(0.50, 0.47, 0.42), vec3(0.36, 0.33, 0.29), smoothstep(0.62, 0.8, n)), chip * (0.35 + 0.5 * age)); r = mix(r, 0.95, chip);
}
// A few hairline cracks and, rarely, a patch of newer paint. No texture read. Fades with the pixel so it cannot shimmer.
void wall_marks(vec2 p, float age, float px, inout vec3 c) {
	if (wall_span <= 0.04 || px > 0.18) return;
	float worn = mix(age, age * 0.18, wall_fresh());
	vec2 pg = p / vec2(3.6, 2.4);
	vec2 id = floor(pg), f = fract(pg);
	float ph = hash(id + wall_house() + 4.0);
	if (ph > 0.962) {
		float ew = max(px / 2.6, 0.025);
		float rect = smoothstep(0.0, ew, min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y)) - 0.16);
		vec3 paint = c * vec3(0.95 + 0.08 * hash(id + 1.2), 0.97 + 0.05 * hash(id + 2.4), 0.94 + 0.06 * hash(id + 3.6));
		c = mix(c, paint, rect * worn * (1.0 - smoothstep(0.07, 0.18, px)));
	}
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
