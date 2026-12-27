// Surface of a house wall. Texture reads of a near pixel: surface 1, dirt 1, waves 1, water marks 1 (only within reach of a ledge), chips 2 (only within a hand's breadth of an edge): 6 at most.
// p_t holds one scan a layer, packed by wg_textures.py: rg slope, b brightness (square root of 0.4 times the mean), a roughness. Same count as one plaster for all: the layer is picked in the vertex.
// 0 fine stucco, 1 rough old stucco, 2 trowelled plaster, 3 scratched stucco, 4 painted block, 5 painted brick, 6 cast concrete, 7 roof tiles; places add their own behind
uniform sampler2DArray p_t : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 p_mean = vec4(0.5, 0.5, 0.632, 0.82);                               // mean of a layer
uniform sampler2D d_t : filter_linear_mipmap, repeat_enable;                   // 11 m wide: r blotches of a real wall, g broad fading, b where algae and peeling begin, a finer clouds
uniform sampler2D run_t : filter_linear_mipmap, repeat_enable;                 // 12 m wide, downwards from a ledge: r where water left dirt, g the few runs that carry rust
uniform sampler2D wave_t : filter_linear_mipmap, repeat_enable;                // rg slope of soft noise, 5.3 m wide
uniform int layer = -1;                                                        // -1: every house its own
uniform float size = 2.0;                                                // metres of that layer; houses use WALL_M
const float WALL_M[6] = float[](2.0, 1.8, 2.0, 2.0, 2.0, 1.8);
varying flat vec4 CUSTOM0_v;
varying flat float wall_span;   // UV2.y, copied in the vertex. A helper cannot read UV2 on the compatibility renderer, and the game's Vulkan path shares this.
varying flat vec4 wall_look;    // x layer, y repeats a metre, z wear 0 to 1, w how badly the house leaks 0 to 1. Worked out once a corner, not once a pixel
// Integer part of the seed. The wall stores seed*97; the facade stores floor(seed)+a fraction. floor() agrees.
float wall_house() { return floor(CUSTOM0_v.x + 1e-4); }
float wall_fresh() { return step(hash(vec2(wall_house(), 2.2)), 0.18); }   // about one house in five was painted this year
float wall_sheen() { return hash(vec2(wall_house(), 8.2)); }
// House walls put their length in UV2.y. A facade puts the window height share there: both sit above 0.04. Barriers, sills and roofs leave 0, so they keep one shared scale.
float wall_vary() { return step(0.04, wall_span); }
// Called in the vertex. house: the integer seed. age: COLOR.a. Low ages are towers (wg_buildings.py: glass and condo stay under 0.57): smooth and clean, never block or brick.
vec4 wall_kind(float house, float seeded, float age) {
	if (layer >= 0) return vec4(float(layer), 1.0 / size, age, 0.45);
	float k = hash(vec2(house, 12.7)), l = 0.0;
	if (seeded > 0.0) {
		if (age < 0.57) l = k < 0.55 ? 0.0 : (k < 0.80 ? 2.0 : 3.0);
		else l = k < 0.33 ? 0.0 : (k < 0.55 ? 1.0 : (k < 0.72 ? 2.0 : (k < 0.82 ? 3.0 : (k < 0.94 ? 4.0 : 5.0))));
	}
	float worn = age * mix(1.0, 0.18, step(hash(vec2(house, 2.2)), 0.18));
	float grain = l < 3.5 ? mix(0.85, 1.25, hash(vec2(house, 5.5))) : 1.0;     // a block is 40 cm wide on every house
	float leak = hash(vec2(house, 17.3)); leak = seeded > 0.0 ? clamp((leak * leak * 1.25 + 0.08) * (0.15 + worn), 0.0, 1.0) : 0.12;
	return vec4(l, 1.0 / (WALL_M[int(l)] * grain), worn, leak);
}
vec4 wall_read(vec2 p) { return texture(p_t, vec3(p * wall_look.y, wall_look.x)); }

// How much of the sky a place on the wall still sees, 0 to 1: under a coping or a sill, in a corner, at the foot. No reading. It dims ambient light and reflections (AO), and a part of the sun's bounce.
// The engine's own ambient occlusion reaches 1.15 m, is off after dark and dims nothing a lamp lights.
float wall_open(float below_top, vec3 edge, float foot, float based) {
	edge = max(edge, vec3(0.0)); float o = 1.0 - 0.46 * exp(-below_top * 4.0) - 0.14 * exp(-below_top * 0.9);
	o *= 1.0 - 0.50 * exp(-edge.y * 7.0);
	o *= 1.0 - 0.30 * exp(-edge.x * 4.0);
	return o * (1.0 - based * (0.42 * exp(-foot * 3.2) + 0.16 * exp(-foot * 0.55)));
}
// Control joints: plaster is laid in fields of about a storey by four to six metres with a groove between them, on most houses. x: how much groove this pixel holds, yz: its slope across. No reading
vec3 wall_joint(vec2 p, float px) {
	float h = hash(vec2(wall_house(), 21.3)); if (wall_vary() < 0.5 || h < 0.35 || wall_look.x > 3.5 || px > 0.10) return vec3(0.0);
	vec2 field = vec2(mix(3.8, 6.4, fract(h * 7.0)), mix(3.05, 3.5, fract(h * 13.0))), q = (fract(p / field + vec2(0.37 * h, 0.06)) - 0.5) * field;
	const float HALF = 0.011; float soft = max(px * 0.75, HALF);
	vec2 k = (1.0 - smoothstep(vec2(HALF), vec2(HALF + soft), abs(q))) * (HALF / soft + 0.15);
	return vec3(clamp(max(k.x, k.y), 0.0, 1.0), clamp(sign(q) * k, -1.0, 1.0) * 0.55) * (1.0 - smoothstep(0.05, 0.10, px));
}
// Colour of a house, called in the vertex: this coast paints white houses cream, sand, peach, aqua or grey as often as white. Every level, wall and window wall, finds the same one. Costs a pixel nothing.
vec3 house_paint(vec3 c, float house) {
	const vec3 PAINT[7] = vec3[](vec3(1.0, 0.94, 0.82), vec3(0.93, 0.86, 0.75), vec3(1.0, 0.86, 0.75), vec3(0.83, 0.90, 0.87), vec3(0.80, 0.80, 0.79), vec3(0.97, 0.86, 0.84), vec3(1.0, 0.92, 0.68));
	float h = hash(vec2(house, 41.7)), lo = min(c.r, min(c.g, c.b)); vec3 t = h < 0.42 ? vec3(mix(0.90, 1.02, h / 0.42)) : PAINT[int((h - 0.42) / 0.58 * 6.99)];
	return c * mix(vec3(1.0), t, smoothstep(0.38, 0.62, lo));
}
// m: the surface at this place (wall_read). px: metres per pixel. edge: metres to the house corner, metres below a sill, free. 1e4 means the mesh did not say.
// What goes into r is read again in the engine's pre-pass (normals and roughness), what goes only into c is not: water marks stay out of r.
void wall_colour(vec2 p, float px, vec4 m, vec3 wn, vec3 wp, float top, float base, vec4 col, vec3 edge, out vec3 c, out float r) {
	float worn = wall_look.z, leak = wall_look.w, vary = wall_vary(), house = wall_house();
	vec2 o = vec2(house * 0.37, house * 0.11);
	vec4 dirt = texture(d_t, p / 11.0 + o);
	float vert = 1.0 - abs(wn.y), foot = max(wp.y - base, 0.0), dtop = max(top - p.y, 0.0);
	vec3 t = col.rgb;
	// paint: sun and salt take the colour out of it, more towards the top, in broad uneven fields; blotches of dust
	float grey = dot(t, vec3(0.3, 0.55, 0.15)), pale = worn * (0.10 + 0.30 * dirt.g) * (base != 0.0 ? mix(0.55, 1.0, smoothstep(0.0, 9.0, foot)) : 0.8);
	t = mix(t, vec3(grey) * 1.03 + 0.012, pale);
	t *= 1.0 + (dirt.g - 0.5) * (0.06 + 0.13 * worn) + (dirt.a - 0.5) * 0.12;
	t *= mix(vec3(1.0), vec3(0.79, 0.765, 0.71), clamp((dirt.r - 0.45) * 2.4, 0.0, 1.0) * (0.12 + 0.85 * worn));
	// water: only where a ledge sheds it. Below a sill the marks are short, below the coping (0.3 m of it are mouldings) long
	float drop = edge.y < 2.2 ? edge.y / 2.2 : (top > 0.01 ? max(dtop - 0.30, 0.0) / (2.2 + 7.0 * dirt.b) : 1.0), wet = 0.0;
	if (drop < 1.0 && leak > 0.02 && vert > 0.5) {
		vec2 run = textureLod(run_t, vec2(p.x / 12.0 + house * 0.173, 0.002 + drop * 0.99), log2(max(px * 170.0, 1.0))).rg;
		wet = clamp(run.r * (0.35 + 1.9 * leak) * (0.10 + 1.25 * smoothstep(0.42, 0.62, dirt.g)), 0.0, 0.80);      // in places, not a comb along the whole edge
		t *= mix(vec3(1.0), vec3(0.36, 0.345, 0.30), wet);
		t *= mix(vec3(1.0), vec3(0.72, 0.43, 0.24), clamp(run.g * leak * 1.5, 0.0, 0.7));
	}
	float sp = 0.0;
	if (base != 0.0 && foot < 4.0) {                                                // splash, dust and algae at the foot, shade where wall and pavement meet
		sp = exp(-foot * mix(4.5, 1.5, dirt.b)) * vert;
		t *= mix(vec3(1.0), mix(vec3(0.52, 0.48, 0.41), vec3(0.42, 0.45, 0.36), dirt.b * worn), clamp(sp * (0.25 + 0.75 * worn) * (0.45 + 0.75 * dirt.r), 0.0, 0.85));
		t *= 1.0 - 0.28 * exp(-foot * 9.0) * vert;
	}
	t *= 1.0 - 0.45 * worn * max(wn.y, 0.0) * smoothstep(0.25, 0.8, dirt.a);
	if (edge.x < 2.0) t *= 1.0 - clamp(exp(-edge.x * 5.0) * vert * worn * (0.1 + 0.5 * dirt.b), 0.0, 0.4);
	float grain = m.b * m.b * 2.5; c = (grain + (grain - 1.0) * 0.15) * t;
	c *= mix(1.0, 0.90, smoothstep(0.50, 0.95, max(col.r, max(col.g, col.b))));      // white paint is 0.75 to 0.8, not 1: the tone curve needs room for the grain
	// gloss is never even: rubbed, washed and dusty fields of a hand's breadth to metres
	r = clamp(m.a + 0.34 * (dirt.a - 0.5) + 0.22 * (dirt.g - 0.5) + 0.10 * sp * worn + vary * ((hash(vec2(house, 3.1)) - 0.5) * 0.20 - wall_sheen() * 0.16), 0.30, 1.0);
}
// Plaster is never flat: waves of a few millimetres, which only raking light shows. The slope adds to that of the grain, so both need one tangent frame. Grain scale is per house; the tangent stays in metres.
vec2 wall_slope(vec2 p, float px, float age, vec4 m, float grain) {
	vec2 e = (m.xy * 2.0 - 1.0) * vec2(-grain, grain);      // lean() turns with the sign of the picture: across, the scans were lit from the wrong side
	 float k = (1.0 - smoothstep(0.08, 0.30, px)) * (1.0 + 0.9 * age);
	if (k > 0.01) e += clamp((textureLod(wave_t, p / 5.3 + wall_house() * 0.29, log2(max(px * 48.3, 1.0))).rg - 0.5) * k * 0.15, -0.16, 0.16);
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
	float worn = wall_look.z;
	vec2 pg = p / vec2(3.6, 2.4);
	vec2 id = floor(pg), f = fract(pg);
	float ph = hash(id + wall_house() + 4.0);
	if (ph > (id.y < 0.5 ? 1.0 - 0.30 * worn : 0.965)) {      // mostly low on the wall, where something was painted over
		float ew = max(px / 2.6, 0.025);
		float rect = smoothstep(0.0, ew, min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y)) - 0.16);
		vec3 paint = c * (0.88 + 0.20 * hash(id + 1.2)) * vec3(1.0, 0.985 + 0.02 * hash(id + 2.4), 0.96 + 0.05 * hash(id + 3.6));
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
