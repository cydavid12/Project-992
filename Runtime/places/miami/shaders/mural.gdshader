#include common
render_mode diffuse_burley;
// Every wall of the houses of Wynwood and Midtown (wynwood.py), painted or bare: one material, one draw call. A mural is the wall itself, not a layer in front of it.
// UV2 metres along and up the wall. COLOR.rgb wall colour, COLOR.a age. CUSTOM0: x seed*97 (whole) + kind of masonry (.0 plaster, .3 concrete block, .6 brick, .8 concrete panels), y pavement height, z top of this wall, w:
//   -8 and below: bare wall, -8 - w = height of the sill above this piece (0: none), UV.x = length of the wall / 128
//   -1 to 0: cut out along the picture's alpha (tag, bill, door). UV: atlas, v = 0 at the top of the picture
//   0 to 99: painted wall, cd/m2 of the lamps at its head at night. 100: painted steel slats of a roller door, 101: bare ones in the wall colour
// Reads of a near pixel: those of wall.gdshader (plaster, dirt, streaks, waves), and the picture where there is one. Joints of block and brick are worked out, not read.
uniform sampler2D mural_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
<<<<<<< HEAD
uniform float bumpiness = 0.55;
varying vec3 w;
#include wallfn
void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin;
	CUSTOM0_v = CUSTOM0; wall_span = 0.0; wall_look = wall_kind(floor(CUSTOM0.x + 1e-4), CUSTOM0.x, COLOR.a);
}
void fragment() {
	vec2 m = UV2;
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 c = vec3(0.0);
	float r = 1.0;
	float px = max(length(fwidth(m)), 1e-4); vec4 pm = wall_read(m);
	wall_colour(m, px, pm, wn, w, CUSTOM0_v.z, CUSTOM0_v.y, COLOR, vec3(1e4), c, r);
	float topd = CUSTOM0_v.z - m.y;
	if (CUSTOM0_v.z > 0.01 && topd > 0.0) wall_wear(topd, m, COLOR.a, px, c, r);
	vec4 paint = texture(mural_t, UV);
	if (CUSTOM0_v.w < 0.0 && paint.a < 0.45) discard;
	float cover = smoothstep(0.02, 0.55, paint.a);
	// plaster grain and the dirt already in c show through the paint; the foot scuff is not painted over
	vec3 grain = clamp(c / max(COLOR.rgb, vec3(0.05)), vec3(0.45), vec3(1.25));
	vec3 alb = mix(c, paint.rgb * grain, cover);
	ALBEDO = alb;
	ROUGHNESS = mix(mix(r, 0.72, cover), 0.35, p992_wetness * 0.6);
	NORMAL = lean(normalize(NORMAL), VERTEX, m, wall_slope(m, px, COLOR.a, pm, bumpiness));
	EMISSION = alb * abs(CUSTOM0_v.w) * smoothstep(0.05, 0.6, p992_night);
=======
uniform float size = 2.4;
uniform float bumpiness = 0.6;
varying vec3 w;
#include wallfn
void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; CUSTOM0_v = CUSTOM0; wall_span = CUSTOM0.w < -7.0 ? 1.0 : 0.0;
}
// x share of the pixel that is joint, yz slope towards the joint, w number of the stone
vec4 bond(vec2 p, vec2 s, float jw, float px) {
	vec2 q = p / s; q.x += 0.5 * mod(floor(q.y), 2.0);
	vec2 id = floor(q), f = fract(q) - 0.5, d = (0.5 - abs(f)) * s;                    // metres to the middle of the nearest joint
	vec2 k = clamp((vec2(jw * 0.5 + px * 0.5) - d) / px, 0.0, 1.0) * min(1.0, jw / px);
	vec2 e = (1.0 - smoothstep(vec2(jw * 0.4), vec2(jw * 1.3 + px), d)) * sign(f) * (1.0 - smoothstep(0.012, 0.05, px));
	return vec4(max(k.x, k.y), e, hash(id + 3.7));
}
void fragment() {
	vec2 m = UV2;
	float kind = CUSTOM0_v.w, px = max(length(fwidth(m)), 1e-4), top = CUSTOM0_v.z;
	bool bare = kind < -7.0, ribs = kind > 99.0, blank = bare || kind > 100.5;
	vec4 paint = vec4(0.0);
	if (!blank) paint = texture(mural_t, UV);
	if (!blank && kind < 0.0 && paint.a < 0.45) discard;
	float cover = blank ? 0.0 : kind < 0.0 ? 1.0 : smoothstep(0.02, 0.55, paint.a);
	vec3 base = COLOR.rgb, wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	// what the wall is made of
	float stone = ribs ? 0.0 : fract(CUSTOM0_v.x + 0.02);
	vec4 b = vec4(0.0, 0.0, 0.0, 0.5);
	if (stone > 0.75) {                                                               // cast panels, 6 m wide, with a sealed joint, and the four holes of the lifting eyes
		float d = abs(fract(m.x / 6.0 + 0.23) - 0.5) * 6.0;
		b.x = clamp((0.011 + px * 0.5 - d) / px, 0.0, 1.0) * min(1.0, 0.022 / px);
		b.w = hash(vec2(floor(m.x / 6.0 + 0.73), 4.0));
		base *= mix(1.0 + 0.10 * (b.w - 0.5), 0.45, b.x);
	} else if (stone > 0.55) {
		b = bond(m, vec2(0.203, 0.0677), 0.010, px);
		float one = 1.0 - smoothstep(0.05, 0.25, px);
		base *= mix(1.0, 0.72 + 0.56 * b.w, one); base = mix(base, vec3(0.40, 0.375, 0.335), b.x * (1.0 - 0.75 * COLOR.b / max(COLOR.r, 0.01)));     // light mortar between red bricks; painted brick hides it
	} else if (stone > 0.25) {
		b = bond(m, vec2(0.406, 0.203), 0.010, px);
		base *= (1.0 - 0.20 * b.x) * (0.97 + 0.06 * b.w);
	}
	if (bare) {                                                                        // tags that were painted over by the owner, never in quite the same colour
		vec2 cell = vec2(floor(m.x / 4.7), wall_house()); float h1 = hash(cell + 11.0), h2 = hash(cell + 17.0);
		if (h1 < 0.30 * COLOR.a + 0.10 && m.y < 3.0 && top > 2.5) {
			vec2 o = vec2((fract(m.x / 4.7) - 0.5) * 4.7 - (h2 - 0.5) * 0.8, m.y - 1.25 - 0.3 * h2), hs = vec2(0.7 + 1.2 * h2, 0.45 + 0.5 * hash(cell + 5.0));
			vec2 g = hs - abs(o) + (texture(noise_t, m / vec2(2.3, 1.1)).g - 0.5) * 0.16;
			base = mix(base, base * mix(vec3(0.86, 0.87, 0.88), vec3(1.10, 1.08, 1.04), step(0.5, h2)) + (h2 - 0.4) * 0.03, 0.9 * clamp(min(g.x, g.y) / max(px, 0.03), 0.0, 1.0));
		}
	}
	vec3 edge = vec3(1e4);
	if (bare) { float L = UV.x * 128.0, sill = -8.0 - kind; edge.x = L > 0.5 ? min(m.x, max(L - m.x, 0.0)) : 1e4; if (sill > 0.05 && m.y <= sill) edge.y = sill - m.y; }
	float r = 1.0; vec3 c = vec3(0.0);
	vec4 pm = texture(p_t, m / size);
	wall_colour(m, px, pm, wn, w, top, CUSTOM0_v.y, vec4(vec3(0.5), COLOR.a), edge, c, r);     // dirt, streaks and grain of a mid-grey wall; the paint takes them over
	vec3 grime = clamp(c / 0.5, vec3(0.30), vec3(1.2));
	// a picture bleaches toward the top, where the sun stands longest; what it is painted on shows through it
	float up = clamp(m.y / max(top, 0.5), 0.0, 1.0);
	vec3 pic = mix(paint.rgb, vec3(dot(paint.rgb, vec3(0.3, 0.55, 0.15))) * 0.8 + 0.10, COLOR.a * (0.06 + 0.14 * up)) * (1.0 - 0.12 * b.x);
	vec3 alb = mix(base, pic, cover) * mix(vec3(1.0), grime, bare ? 1.0 : 0.85);
	float topd = top - m.y;
	if (topd > 0.0 && !ribs) wall_wear(min(min(topd, edge.x), min(edge.y, m.y + 0.02)), m, COLOR.a * 0.8, px, alb, r);
	if (bare && stone < 0.25) wall_marks(m, COLOR.a, px, alb);
	vec3 n = lean(normalize(NORMAL), VERTEX, m, wall_slope(m, px, COLOR.a, pm, ribs ? 0.1 : bumpiness) + b.yz * vec2(stone > 0.55 ? 0.30 : 0.20));
	r = mix(r, 0.70, cover * 0.8);
	if (ribs) {
		float x = m.y / 0.075, f = clamp(fwidth(x) * 1.5, 0.0, 1.0);
		n = normalize(n + (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz * cos(x * TAU) * 0.55 * (1.0 - f));
		alb *= mix(0.80 + 0.20 * smoothstep(-0.9, 0.1, sin(x * TAU)), 0.92, f);
		r *= 0.8;
	}
	if (kind > 100.5) r *= 0.8;
	ALBEDO = clamp(alb, vec3(0.0), vec3(0.88));
	ROUGHNESS = mix(r, 0.35, p992_wetness * 0.6);
	NORMAL = n;
	// lamps every 4.6 m under the coping throw overlapping fans down the picture; the rest of it stays as dark as the street
	float lamp = kind >= 0.0 && !ribs ? kind : 0.0;
	if (lamp > 0.0) {
		float x = (fract(m.x / 4.6 + 0.5) - 0.5) * 4.6, y = max(min(top - 0.3, 5.0) - m.y, 0.0), s = 0.45 + 0.62 * y;
		lamp *= exp(-x * x / (s * s)) * 1.5 / (0.6 + y * 0.8) * step(m.y, 5.0);
	}
	EMISSION = ALBEDO * vec3(1.0, 0.84, 0.62) * lamp * smoothstep(0.05, 0.6, p992_night);
>>>>>>> origin/main
}
#include bounce
