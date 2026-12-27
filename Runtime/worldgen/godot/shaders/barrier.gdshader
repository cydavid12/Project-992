#include common
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley;
// Cast concrete of parapets, barriers, piers and caps. COLOR.rgb its colour, COLOR.a age, UV metres along and up, UV2.x height of a parapet, CUSTOM0.y the ground it stands on.
// A road barrier (UV2.x 0.6 to 1.35) is cast in pieces of 5 m, where wg_bridge.cuts() once put its joints: every piece has its own age, and wears as real ones do: rubber and scrapes where wheels
// reach, rust below the lamp and rail fixings, a damp foot with grit. Texture reads of a near pixel: 4 (wall.gdshader: 4 to 6), far off 1.
uniform sampler2DArray p_t : filter_linear_mipmap_anisotropic, repeat_enable;   // see wallfn.inc
uniform vec4 p_mean = vec4(0.5, 0.5, 0.632, 0.82);
uniform sampler2D d_t : filter_linear_mipmap, repeat_enable;
uniform sampler2D run_t : filter_linear_mipmap, repeat_enable;
uniform sampler2D wave_t : filter_linear_mipmap, repeat_enable;                 // not read; pack.gd sets it for all walls
uniform int layer = 6;
uniform float size = 2.71;
varying vec3 w;
varying flat float base;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; base = CUSTOM0.y; }
float peak(float x, float half_) { return 1.0 - smoothstep(0.0, half_, abs(x)); }
void fragment() {
	vec2 p = UV; vec3 c = COLOR.rgb; float r = 0.86; vec2 slope = vec2(0.0); float open = 1.0;
#if P992_LOD >= 2
	c *= 0.92;
#else
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float px = max(length(fwidth(p)), 1e-4), up = p.y, dark = 1.0 - smoothstep(0.10, 0.22, dot(COLOR.rgb, vec3(0.333)));      // dark: oysters, iron, the strips of wg_bridge.cuts()
	float road = step(0.6, UV2.x) * step(UV2.x, 1.35) * (1.0 - dark), face = 1.0 - smoothstep(0.75, 0.95, abs(wn.y));
	float id = floor(p.x / 5.0), x = p.x - id * 5.0, h1 = hash(vec2(id, 3.1)), h2 = hash(vec2(id, 7.7)), h3 = hash(vec2(id, 11.3)), fresh = road * step(0.90, h1);
	vec4 m = texture(p_t, vec3(p / size + h2 * road * 7.3, float(layer))), broad = texture(d_t, p / 11.0 + h3 * road);
	c *= clamp(m.b * m.b / 0.4, 0.45, 1.5) * mix(1.0, mix(0.80, 1.07, h2), road) * mix(0.84, 1.08, broad.g);
	c = mix(c, c * vec3(1.10, 1.09, 1.07) + 0.03, fresh * 0.8);                 // a piece replaced after a crash
	float old = COLOR.a * (1.0 - 0.75 * fresh); r = mix(m.a, 0.9, 0.3); slope = (m.xy * 2.0 - 1.0) * 0.9;
#if P992_LOD == 0
	float below = max(UV2.x - up, 0.0), run = texture(run_t, vec2(p.x / 9.0 + h3 * road * 3.0, below / 5.0)).r * face * (1.0 - dark);
	c *= 1.0 - 0.50 * old * run * smoothstep(1.4, 0.15, below);                   // rain has carried dirt down from the top edge
	c *= 1.0 - 0.22 * old * exp(-below * 14.0) * road;                            // the edge itself, black with algae
	vec4 drawn = texture(d_t, vec2(p.x / 6.3 + h1 * 5.0, up * 0.9 + h1));      // the same picture drawn out along the road: rubs and scrapes run lengthwise
	if (road > 0.5) {
		float reach = smoothstep(0.03, 0.10, up) * smoothstep(0.52, 0.22, up) * face, hit = 0.35 + 0.65 * step(0.45, h3);
		float line = hash(vec2(floor(up * 70.0 + drawn.g * 9.0), id)), rub = smoothstep(0.42, 0.70, drawn.r + 0.22 * line - 0.05) * reach * hit * (1.0 - 0.7 * fresh);
		c = mix(c, vec3(0.055, 0.053, 0.052), 0.62 * rub);                       // rubber
		float cut = smoothstep(0.80, 0.97, line) * smoothstep(0.50, 0.66, drawn.b) * smoothstep(0.10, 0.2, up) * smoothstep(0.72, 0.5, up) * clamp(0.010 / px, 0.0, 1.0);
		c = mix(c, vec3(0.70, 0.68, 0.63), 0.55 * cut * face); slope.y += 0.35 * cut;      // fresh scrapes show pale stone
		// the form: faint steps of its boards, holes of trapped air
		float near = clamp(0.004 / px, 0.0, 1.0); vec2 g = p / 0.055, gi = floor(g), gf = fract(g) - 0.5; float hh = hash(gi + id * 3.0);
		float hole = near * step(0.80, hh) * face * (1.0 - smoothstep(0.03 + 0.10 * fract(hh * 37.0), 0.07 + 0.13 * fract(hh * 37.0), length(gf + 0.5 * (vec2(fract(hh * 91.0), fract(hh * 53.0)) - 0.5)))); c *= 1.0 - 0.62 * hole;
		float seam = abs(fract(up / 0.27) - 0.5) * 0.27; c *= 1.0 - 0.10 * peak(0.135 - seam, max(0.006, px)) * clamp(0.02 / px, 0.0, 1.0) * face;
		// rust below two fixings of some pieces
		float fix = floor(x / 2.5), hx = hash(vec2(id * 2.0 + fix, 5.9)), at = (fix + 0.5) * 2.5 + (hx - 0.5) * 1.3, len = 0.22 + 0.5 * hx, wob = 0.012 * (drawn.g - 0.5);
		float rust = step(0.66, hx) * peak(x - at + wob, 0.018 + 0.05 * hx + px) * smoothstep(len, 0.0, below - 0.05) * step(0.05, below) * face * old; c = mix(c, vec3(0.26, 0.105, 0.035), 0.72 * rust);
		// joint: an open gap, dark, its edges chipped and its flanks stained
		float jx = min(x, 5.0 - x), chip = 0.010 + 0.022 * smoothstep(0.55, 0.8, m.b) * h1, gap = 1.0 - smoothstep(chip, chip + max(px, 0.004), jx); c *= 1.0 - 0.88 * gap * clamp(0.03 / px, 0.35, 1.0); c *= 1.0 - 0.28 * exp(-jx * 9.0) * old * (0.4 + 0.8 * broad.r);
		slope.x += (x < 2.5 ? 1.0 : -1.0) * 0.5 * exp(-jx * 60.0) * clamp(0.01 / px, 0.0, 1.0);
		// a reflector on every fourth piece
		if (mod(id, 4.0) < 0.5) { vec2 q = abs(vec2(x - 2.5, up - UV2.x * 0.80)); float plate = (1.0 - smoothstep(0.050, 0.050 + px, q.x)) * (1.0 - smoothstep(0.040, 0.040 + px, q.y)) * face; c = mix(c, vec3(0.80, 0.42, 0.05), plate); r = mix(r, 0.25, plate); }
		// the foot: damp, dirty, with sand and old leaves in the corner
		float grit = smoothstep(0.045 + 0.05 * broad.r, 0.0, up) * step(-0.02, up) * face; c *= 1.0 - (0.42 * exp(-max(up, 0.0) * 7.0) + 0.10) * (0.55 + 0.7 * broad.r) * (1.0 - 0.4 * fresh); c = mix(c, mix(vec3(0.25, 0.21, 0.15), vec3(0.11, 0.075, 0.04), smoothstep(0.45, 0.65, drawn.b)), 0.8 * grit);
		open = 1.0 - 0.45 * exp(-max(up, 0.0) * 9.0) * face; r = mix(r, 0.6, 0.5 * rub);
	} else {
		float foot = max(w.y - base, 0.0) * step(0.001, abs(base)); c *= 1.0 - 0.30 * exp(-foot * 1.6) * step(0.001, abs(base)) * (0.5 + 0.7 * broad.r) * face;
	}
#else
	if (road > 0.5) { float jx = min(x, 5.0 - x); c *= 1.0 - 0.7 * (1.0 - smoothstep(0.012, 0.012 + px, jx)) * clamp(0.024 / px, 0.0, 1.0); c *= 1.0 - (0.30 * exp(-max(up, 0.0) * 6.0) + 0.14 * smoothstep(0.55, 0.2, up)) * face; }
#endif
	NORMAL = lean(normalize(NORMAL), VERTEX, p, slope);
#endif
	AO = open; AO_LIGHT_AFFECT = 0.28; ALBEDO = c * mix(1.0, 0.62, p992_wetness); ROUGHNESS = mix(r, 0.38, p992_wetness * 0.7);
}
#include bounce
