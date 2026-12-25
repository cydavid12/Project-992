#include common
render_mode diffuse_burley;
// Cast concrete of bridges as seen from the road below: undersides, beams, caps, columns, abutments. UV metres. Data by wg_under.py (without it every c0 is 0 and this is plain concrete):
// CUSTOM0 = (undersides: width of the deck, columns: metres round it, else 0; height of the ground; undersides: sky lost in the middle, columns: height of the top; sky lost here, 0 = not told)
// COLOR.a < 0.5: marked. COLOR.r * 255 = painting 0..7 (COLOR.g * 16 = metres round the column) or 254 = steel pipe.
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D art_t : source_color, filter_linear_mipmap_anisotropic;
uniform vec3 tint : source_color = vec3(0.655, 0.638, 0.600);
uniform float size = 2.6;
uniform float age = 0.75;
varying vec3 w;
varying vec4 c0;
varying vec3 wn;
varying float open_k;                                              // 1 beside the road, 0 deep under a deck; written per pixel, read by light()
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; c0 = CUSTOM0; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
float line_at(float d, float half_m, float px) { return (1.0 - smoothstep(half_m, half_m + px * 1.2, d)) * min(1.0, 2.0 * half_m / px + 0.05); }   // a joint thinner than a pixel fades instead of shimmering
void fragment() {
	vec3 n = normalize(wn);
	float side = 1.0 - smoothstep(0.55, 0.8, abs(n.y)), below = smoothstep(0.6, 0.9, -n.y), told = step(0.01, c0.w);
	bool column = c0.x > 0.0005 && side > 0.5 && told > 0.5;
	bool marked = COLOR.a < 0.5 && told > 0.5;
	bool steel = marked && COLOR.r > 0.95;
	vec2 p = column ? vec2(c0.x, w.y - c0.y) : UV;                  // columns: round and up; the rest as the builder laid it
	if (!column && side > 0.5) p = vec2(dot(w.xz, normalize(vec2(-n.z, n.x) + 1e-5)), w.y);   // walls and sides: along and up, so that stains run down
	vec2 px2 = max(fwidth(p), vec2(1e-4)); float px = max(px2.x, px2.y);
	float up = max(w.y - c0.y, 0.0), top = column ? max(c0.z - w.y, 0.0) : 9.0;
	vec4 a = texture(a_t, p / size), big = texture(noise_t, w.xz / 17.0 + w.y / 23.0), mid = texture(noise_t, p / 3.7 + 0.31);
	vec3 dirt = texture(g_t, p / 4.3).rgb / 0.4;
	vec3 c = tint * mix(vec3(1.0), a.rgb / 0.4, 0.8) * mix(0.86, 1.10, big.r) * mix(vec3(1.0), clamp(dirt, 0.6, 1.12), 0.4 * age);
	float r = 0.74 + 0.22 * a.a;
	// Formwork: panels cast one by one, each a little different, with a fine seam and four tie holes.
	vec2 pn = below > 0.5 ? vec2(4.8, 1.22) : vec2(1.22, 2.44); vec2 id = floor(p / pn), l = abs(fract(p / pn + 0.5) - 0.5) * pn;
	float seam = max(line_at(l.x, 0.004, px2.x), line_at(l.y, 0.004, px2.y)) * (1.0 - smoothstep(0.03, 0.12, px));
	c *= 0.93 + 0.14 * hash(id + 3.0);
	vec2 tie = abs(fract(p / vec2(1.22, 1.22)) - vec2(0.25, 0.5)) * 1.22; tie.x = min(tie.x, abs(tie.x - 0.61));
	seam = max(seam, side * (1.0 - smoothstep(0.012, 0.012 + px, length(tie))) * (1.0 - smoothstep(0.012, 0.04, px)));
	// Water: from above it comes through joints and over edges, runs down in tongues, leaves black film and in places white lime.
	float tongue = texture(noise_t, vec2(p.x / 2.3 + 0.17 * c0.y, p.y / 31.0)).a, tongue2 = texture(noise_t, vec2(p.x / 0.71, p.y / 19.0)).g;
	float reach = column ? exp(-top * 0.55) : 0.75;
	float run = smoothstep(0.52, 0.86, tongue * 0.75 + tongue2 * 0.35) * reach * side;
	float film = clamp(run * 1.15, 0.0, 0.85) * age;
	c = mix(c, c * vec3(0.36, 0.345, 0.315), film);
	float lime = smoothstep(0.80, 0.97, tongue2) * smoothstep(0.45, 0.7, tongue) * reach * side * age;
	c = mix(c, vec3(0.60, 0.585, 0.54), lime * 0.45);
	if (below > 0.0) {                                              // undersides: soot, damp rings round leaks, rust where the cover is thin
		float ring = abs(mid.r - 0.62), patch_ = smoothstep(0.60, 0.72, mid.r);
		c = mix(c, c * vec3(0.74, 0.70, 0.63), below * age * (0.35 + 0.65 * smoothstep(0.35, 0.7, big.g)));
		c = mix(c, c * vec3(0.72, 0.68, 0.60), below * patch_ * age * 0.6);
		c = mix(c, vec3(0.58, 0.56, 0.51), below * (1.0 - smoothstep(0.012, 0.035, ring)) * 0.28 * age);
		float rust = smoothstep(0.79, 0.90, texture(noise_t, p / 1.9 + 0.7).b) * smoothstep(0.55, 0.75, big.b);
		c = mix(c, vec3(0.20, 0.095, 0.045), below * rust * 0.55);
	}
	// Foot: splash and exhaust, darkest at knee height and below, uneven.
	float foot = told * side * (exp(-up * 1.5) * (0.45 + 0.55 * mid.g) + 0.35 * exp(-up * 0.45));
	c *= mix(vec3(1.0), vec3(0.42, 0.395, 0.355), clamp(foot * age * 1.1, 0.0, 0.85));
	float paint = 0.0;
	if (column && !marked) {                                        // old writing rolled over by the county: squares of nearly the right grey
		for (int i = 0; i < 2; i++) {
			vec2 h = vec2(hash(vec2(COLOR.g * 91.0, float(i) + 0.5)), hash(vec2(COLOR.g * 37.0, float(i) + 7.5)));
			vec2 q = vec2(p.x - h.x * 3.2 - 0.2 + 0.05 * (mid.b - 0.5), up - 0.55 - h.y * 0.7), s = vec2(0.5 + 0.7 * h.y, 0.45 + 0.55 * h.x);
			vec2 e = s - abs(q - s * 0.5) - s * 0.5 + 0.05 * (tongue2 - 0.5);
			float k = smoothstep(0.0, 0.02 + px, min(e.x, e.y)) * step(0.35, h.x + h.y * 0.5);
			vec3 grey = mix(vec3(0.44, 0.425, 0.39), vec3(0.34, 0.345, 0.335), h.y) * (0.93 + 0.14 * tongue2);
			c = mix(c, grey * mix(1.0, 0.75, clamp(foot, 0.0, 1.0)), k * 0.88); r = mix(r, 0.62, k); paint = max(paint, k);
		}
	}
	if (marked && !steel) {
		float no = floor(COLOR.r * 255.0 + 0.5), round_m = max(COLOR.g * 16.0, 1.0);
		vec2 cell = vec2(mod(no, 2.0), floor(no / 2.0)), uv = vec2(fract(c0.x / round_m), 1.0 - clamp(up / 3.6, 0.0, 1.0));
		vec2 gx = dFdx(vec2(c0.x / round_m, -up / 3.6)) * vec2(0.5, 0.25), gy = dFdy(vec2(c0.x / round_m, -up / 3.6)) * vec2(0.5, 0.25);
		vec4 t = textureGrad(art_t, (cell + clamp(uv, vec2(0.004, 0.008), vec2(0.996, 0.992))) * vec2(0.5, 0.25), gx, gy);
		float k = t.a * step(up, 3.6);
		vec3 pc = t.rgb * mix(1.0, dot(a.rgb, vec3(0.333)) / 0.4, 0.45) * mix(vec3(1.0), vec3(0.62, 0.59, 0.53), clamp(foot * 0.7 + film * 0.5, 0.0, 0.8));
		c = mix(c, pc, k); r = mix(r, 0.52 + 0.2 * a.a, k); paint = k;
	}
	if (steel) { c = vec3(0.27, 0.275, 0.27) * (0.85 + 0.3 * mid.r); c = mix(c, vec3(0.19, 0.09, 0.045), smoothstep(0.55, 0.8, mid.g) * 0.7); r = 0.55; seam = 0.0; }
	c *= 1.0 - 0.45 * seam * (1.0 - 0.7 * paint);
	// Little sky reaches this place. Middle of an underside: farther from both edges than it is high.
	float lost = c0.w;
	if (below > 0.5 && c0.x > 0.05 && !column) { float e = min(UV.y, c0.x - UV.y); lost = max(lost, mix(lost, c0.z, 1.0 - exp(-max(e, 0.0) * 0.55))); }
	lost = told > 0.5 ? lost : 0.7 * below + 0.12 * side;           // far copies carry no data: about right on average, or the deck would brighten at the change
	AO = clamp(1.0 - 0.86 * lost, 0.08, 1.0) * mix(1.0, 0.75, told * side * exp(-up * 3.0)); AO_LIGHT_AFFECT = 0.0;
	open_k = 1.0 - lost;
	ALBEDO = c;
	ROUGHNESS = mix(r, 0.42, p992_wetness * 0.55 * (1.0 - lost)); SPECULAR = mix(0.42, 0.3, below);
	if (!steel) NORMAL = bump(normalize(NORMAL), VERTEX, p / size, texture(n_t, p / size).xyz, 0.75 * (1.0 - 0.45 * paint));
}
// As bounce.inc, but the light thrown back by the sunlit road reaches in only as far as the sky does.
void light() {
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	float nl = max(dot(NORMAL, LIGHT), 0.0);
	DIFFUSE_LIGHT += nl * ATTENUATION * LIGHT_COLOR / PI;
	if (LIGHT_IS_DIRECTIONAL) DIFFUSE_LIGHT += LIGHT_COLOR / PI * vec3(1.0, 0.93, 0.82) * max(dot(LIGHT, up), 0.0) * 0.14 * (0.5 - 0.5 * dot(NORMAL, up)) * (0.06 + 0.94 * open_k);
	vec3 h = normalize(VIEW + LIGHT); float a = max(ROUGHNESS * ROUGHNESS, 0.01), nh = max(dot(NORMAL, h), 0.0), q = nh * nh * (a * a - 1.0) + 1.0;
	SPECULAR_LIGHT += min(a * a / (PI * q * q), 50.0) * 0.25 * 0.04 * nl * ATTENUATION * LIGHT_COLOR;
}
