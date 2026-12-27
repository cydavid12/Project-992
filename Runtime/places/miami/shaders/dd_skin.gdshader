#include common
render_mode diffuse_burley;
// Every wall and screen of the Design District (design.py): one material, one draw call, one texture read. Always opaque: a perforated sheet shows a dark hollow behind its holes by day and light at night, nothing is cut out.
// UV metres along and up. UV2 place on the whole screen, 0 to 1. COLOR.rgb paint, linear, COLOR.a roughness.
// CUSTOM0: x kind (whole) + number of the house (fraction), y size of the pattern in metres, z height the washing light starts from (metres of UV.y), w its cd/m2 at night
//   0 stone in large slabs   1 fluted concrete   2 perforated sheet   3 bubbles   4 mirrored glass, panes a little out of line   5 plain metal or plaster
//   6 painted lattice of the parking house   7 letters   8 folded sheet   9 upright fins with shade between them
varying flat vec4 cu;
varying vec3 w;
void vertex() { cu = CUSTOM0; w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; }
float wave(vec2 p, float s) { return 0.5 + 0.25 * (sin(p.x * 7.0 + s * 40.0 + 3.0 * sin(p.y * 2.6 + s * 9.0)) + sin(p.y * 5.0 - p.x * 4.0 + s * 23.0)); }      // slow swells across a whole screen
void fragment() {
	float kind = floor(cu.x + 0.0005), id = fract(cu.x + 0.0005), s = max(cu.y, 0.02), px = max(length(fwidth(UV)) * 0.7, 1e-4);
	vec3 c = COLOR.rgb, n = normalize(NORMAL), glow = vec3(0.0);
	vec4 t = texture(noise_t, UV * 0.21 + id * 7.0);
	float r = COLOR.a, metal = 0.0, near = 1.0 - smoothstep(s * 0.22, s * 0.7, px), spec = 0.5;
	vec2 slope = vec2(0.0);
	float evening = smoothstep(0.05, 0.6, p992_night);
	if (kind < 0.5) {                                              // slabs twice as wide as high, half a joint out of line in every other row
		vec2 q = UV / vec2(s * 2.0, s); q.x += 0.5 * mod(floor(q.y), 2.0);
		vec2 f = abs(fract(q) - 0.5), d = (0.5 - f) * vec2(s * 2.0, s);
		float j = clamp((0.004 + px * 0.5 - min(d.x, d.y)) / px, 0.0, 1.0) * min(1.0, 0.008 / px), h = hash(floor(q) + id * 91.0);
		c *= (0.93 + 0.10 * h) * mix(0.94, 1.05, t.r) * (1.0 - 0.55 * j); r += 0.10 * (t.g - 0.5);
	} else if (kind < 1.5) {                                       // half-round flutes with a sharp arris between them
		float x = fract(UV.x / s) - 0.5, e = abs(x) * 2.0;
		slope.x = x * 1.7 * near; c *= mix(0.86, mix(1.05, 0.50, smoothstep(0.72, 1.0, e)), near) * mix(0.93, 1.05, t.g);
	} else if (kind < 2.5) {                                       // holes on a triangular net, wider and narrower: the picture is in their size
		float g = wave(UV2, id), R = mix(0.16, 0.43, g);
		vec2 a = UV / s, b = a + vec2(0.5, 0.866), k = vec2(1.0, 1.732);
		vec2 p = mod(a, k) - k * 0.5, q = mod(b, k) - k * 0.5; p = dot(p, p) < dot(q, q) ? p : q;
		float d = (length(p) - R) * s, hole = clamp(0.5 - d / px, 0.0, 1.0), open = 3.6 * R * R;
		hole = mix(open, hole, near);
		vec3 v = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz), wn = normalize((INV_VIEW_MATRIX * vec4(n, 0.0)).xyz);
		hole *= mix(1.0, clamp(1.6 * abs(dot(v, wn)), 0.0, 1.0), 0.6);                    // seen from the side the sheet closes
		vec2 jq = abs(fract(UV / vec2(1.25, 2.5)) - 0.5) * vec2(1.25, 2.5); float j = clamp((0.005 + px * 0.5 - min(0.625 - jq.x, 1.25 - jq.y)) / px, 0.0, 1.0) * min(1.0, 0.010 / px);
		c = mix(c * mix(0.95, 1.04, t.r) * (1.0 - 0.6 * j), vec3(0.018, 0.019, 0.021), hole); metal = 0.55 * (1.0 - hole); r = mix(r, 0.9, hole); spec = mix(0.5, 0.1, hole);
		glow = vec3(1.0, 0.56, 0.26) * hole * (0.55 + 0.45 * t.b) * 17.0 * exp(-0.10 * max(UV.y - cu.z, 0.0));
	} else if (kind < 3.5) {                                       // glass bubbles in a white frame
		vec2 q = UV / s; q.x += 0.5 * mod(floor(q.y), 2.0);
		vec2 f = fract(q) - 0.5; float e = length(f) / 0.44, in_ = clamp((1.0 - e) * 0.44 * s / px + 0.5, 0.0, 1.0);
		slope = -f * 2.6 * step(e, 1.0) * near; float h = hash(floor(q) + id * 57.0);
		c = mix(COLOR.rgb, mix(vec3(0.055, 0.085, 0.10), vec3(0.09, 0.13, 0.145), h), in_); r = mix(r, 0.06, in_ * near); metal = 0.35 * in_; spec = mix(0.5, 1.0, in_);
		glow = vec3(1.0, 0.62, 0.34) * in_ * smoothstep(1.0, 0.1, e * near) * step(0.35, h) * 9.0;
	} else if (kind < 4.5) {                                       // each pane hangs a hair differently: the street breaks at every joint
		vec2 q = UV / vec2(s, s * 1.7), i = floor(q), d = (0.5 - abs(fract(q) - 0.5)) * vec2(s, s * 1.7);
		float j = clamp((0.006 + px * 0.5 - min(d.x, d.y)) / px, 0.0, 1.0) * min(1.0, 0.012 / px);
		slope = (vec2(hash(i + id * 31.0), hash(i + 7.0 + id * 31.0)) - 0.5) * 0.045 + (fract(q) - 0.5) * 0.012;
		c = mix(c, vec3(0.03), j); metal = 0.92 * (1.0 - j); r = mix(0.045, 0.5, j);
		glow = vec3(1.0, 0.62, 0.34) * 2.4 * (1.0 - j) * step(0.55, hash(i + 3.0 + id * 11.0));
	} else if (kind < 5.5) { c *= mix(0.95, 1.04, t.r); r += 0.12 * (t.g - 0.5); }
	else if (kind < 6.5) {                                         // two bands of diamonds woven over each other, five tones
		vec2 q = vec2(UV.x + UV.y, UV.x - UV.y) / s, i = floor(q), f = fract(q);
		float over = mod(i.x + i.y, 2.0), a = over > 0.5 ? f.x : f.y, h = hash(vec2(over > 0.5 ? i.y : i.x, over + id * 13.0));
		vec3 k = h < 0.16 ? COLOR.rgb : h < 0.50 ? vec3(0.70, 0.68, 0.62) : h < 0.72 ? vec3(0.47, 0.38, 0.27) : h < 0.90 ? vec3(0.055, 0.115, 0.155) : vec3(0.40, 0.155, 0.085);
		float edge = clamp((min(a, 1.0 - a) * s - 0.03) / max(px, 0.02), 0.0, 1.0);
		float slot = step(0.5, fract(UV.y / 0.62)) * near;
		c = mix(vec3(0.03), k * (0.80 + 0.20 * a), edge) * (1.0 - 0.10 * slot); r = 0.55; slope = vec2((a - 0.5) * 0.25, 0.0) * near;
	} else if (kind < 7.5) { metal = 0.6; glow = vec3(1.0, 0.66, 0.38) * 90.0; }
	else if (kind < 8.5) {                                         // sheet folded into flat pyramids, each lit by its own side of the sky
		vec2 q = UV / s; q.x += 0.5 * mod(floor(q.y), 2.0); vec2 f = fract(q) - 0.5;
		slope = (abs(f.x) > abs(f.y) ? vec2(sign(f.x), 0.0) : vec2(0.0, sign(f.y))) * 0.42 * near;
		float e = min(0.5 - max(abs(f.x), abs(f.y)), abs(abs(f.x) - abs(f.y)) * 0.7) * s; c *= mix(0.97, 1.0, clamp(e / px, 0.0, 1.0)) * mix(0.96, 1.03, t.r); metal = 0.35;
	} else {                                                       // the fins of level 0, from afar
		float x = abs(fract(UV.x / s) - 0.5) * 2.0, gap = mix(0.55, clamp((x - 0.42) * s * 0.5 / px + 0.5, 0.0, 1.0), near); c = mix(c, vec3(0.035, 0.037, 0.04), gap * 0.9); r = mix(r, 0.3, gap);
	}
	// a line of small lamps at the foot of the wall washes it from below and dies away; quiet, never the whole street
	float up = UV.y - cu.z, fan = 0.72 + 0.28 * cos(UV.x * TAU / 1.6);
	if (up > -0.05 && kind != 7.0) glow += c * vec3(1.0, 0.63, 0.35) * cu.w * exp(-max(up, 0.0) * 0.42) * mix(fan, 1.0, clamp(up * 0.6, 0.0, 1.0));
	if (kind < 1.5 || kind > 4.5 && kind < 6.5) c *= 1.0 - 0.10 * smoothstep(0.55, 0.95, t.b) * smoothstep(1.2, 0.0, UV.y);      // splash at the foot
	ALBEDO = clamp(c, vec3(0.0), vec3(0.86)); METALLIC = metal; SPECULAR = spec;
	ROUGHNESS = clamp(mix(r, r * 0.6, p992_wetness * 0.5), 0.04, 1.0);
	NORMAL = lean(n, VERTEX, UV, slope);
	EMISSION = glow * evening;
}
#include bounce
