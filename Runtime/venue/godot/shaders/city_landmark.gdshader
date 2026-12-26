shader_type spatial;
render_mode cull_back, diffuse_burley;
// Hand-made landmarks of a real city (Runtime/venue/miami). No texture: everything is worked out from metres. One surface, one draw call per building.
// UV metres along the wall (to the right seen from outside) and height; UV2 kind (solid.py KIND) and its number; CUSTOM0 root of the colour, roughness;
// COLOR: height above the ledge with the flood lamps / 64 m, their strength, tint (0 warm white), metal.
global uniform float p992_night;
global uniform float p992_wetness;
global uniform float p992_time;
global uniform float p992_lit_home;
global uniform float p992_lit_office;
global uniform float p992_lit_shop;
instance uniform float house = 1.0;
varying flat vec4 own; varying flat vec2 kd; varying vec3 wn;
#include "res://light/windows.gdshaderinc"
float h1(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float no(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), f.x), f.y); }
// Share of a line of width w (in cells) at the edges of cell f that this pixel covers; a: cells per pixel. Far away it becomes the line's average, so nothing shimmers.
float line(float f, float w, float a) { float d = min(f, 1.0 - f) * 2.0; float s = 1.0 - smoothstep(w - a, w + a, d); return mix(s, w, smoothstep(0.35, 1.0, a)); }
// Relief from a height in metres that the shader has worked out: needs no tangents.
vec3 unit(vec3 v, vec3 other) { float l = dot(v, v); return l > 1e-12 ? v * inversesqrt(l) : other; }
vec3 relief(vec3 n, vec3 p, float h) { vec3 a = dFdx(p), b = dFdy(p); vec3 r = cross(b, n), s = cross(n, a); float d = dot(a, r); vec3 g = (dFdx(h) * r + dFdy(h) * s) * sign(d); return unit(abs(d) * n - g, n); }
void vertex() { own = CUSTOM0; kd = UV2; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
void fragment() {
	int k = int(kd.x + 0.5); float num = kd.y; vec3 c = own.rgb * own.rgb; float ro = own.a, metal = COLOR.a, spec = 0.5, rise = 0.0, deep = 1.0; vec3 glow = vec3(0.0);
	vec2 q = UV; vec2 fw = max(fwidth(q), vec2(1e-5)); float px = max(fw.x, fw.y); float near = 1.0 - smoothstep(0.012, 0.05, px), mid = 1.0 - smoothstep(0.15, 0.6, px); float night = smoothstep(0.05, 0.6, p992_night);
	float hub = 0.0;
	bool wall = abs(wn.y) < 0.6; float above = COLOR.r * 64.0;
	float big = no(q * vec2(0.31, 0.22) + house), fine = mid > 0.0 ? no(q * 1.7) : 0.5;
	if (k == 3) {
		int st = int(num + 0.5); vec2 cell = vec2(3.0, 3.2), pane = cell; bool grid = true; float y = q.y; float depth = 4.0, share = p992_lit_office, spandrel = 0.0, bar = 0.055; vec3 tint = vec3(1.0);
		if (st == 1) { y -= 12.4; cell = vec2(4.65, 3.5); pane = vec2(1.55, 3.5); depth = 7.0; share = p992_lit_home; spandrel = 0.10; }
		else if (st == 4) { cell = vec2(7.0, 6.4); pane = vec2(1.6, 3.2); depth = 9.0; share = 0.92; }
		else if (st == 5) { cell = vec2(5.6, 4.4); pane = vec2(1.4, 2.2); depth = 8.0; share = max(p992_lit_shop, 0.35); }
		else grid = false;
		vec2 p = vec2(q.x, y), id = floor(p / pane), f = grid ? fract(p / pane) : vec2(0.5); float frame = 0.0;
		if (grid) { vec2 a = fw / pane; frame = max(line(f.x, bar / pane.x, a.x), line(f.y, bar / pane.y, a.y)); }
		vec3 v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz), n = normalize(wn), t = unit(cross(vec3(0.0, 1.0, 0.0), n), vec3(1.0, 0.0, 0.0)); vec3 d = vec3(dot(v, t), v.y, max(-dot(v, n), 0.05)); float on = 0.0;
		float small = smoothstep(0.25, 0.9, max(fw.x / cell.x, fw.y / cell.y));
		vec3 room = p992_room(p, d, vec3(cell, depth), house * 17.0 + float(st), share, night, on);
		room = mix(room, vec3(1.0, 0.72, 0.45) * 22.0 * share * night, small);                      // rooms smaller than a pixel: their average
		if (st == 4) room = mix(room, vec3(1.0, 0.70, 0.42) * (34.0 + 26.0 * no(vec2(q.x * 0.3, q.y * 0.25))) * night, 0.75);       // one tall hall behind the glass, not rooms
		// by day: dark, with pale blinds in some rooms and the ceiling's edge just visible
		vec2 rc = floor(p / cell); float r1 = h1(rc + house * 3.1), r2 = h1(rc * 1.7 + 5.3), drop = st == 4 ? 0.0 : step(0.52, r1) * r2; float blind = smoothstep(-0.02, 0.02, fract(p.y / cell.y) - (1.0 - drop)) * step(0.01, drop) * (1.0 - small) + small * 0.24;
		vec3 g = mix(c, vec3(0.20, 0.195, 0.18) * mix(0.7, 1.1, r2), blind * 0.55 * (1.0 - night)); g = mix(g, vec3(0.055, 0.075, 0.08), spandrel > 0.0 ? line(f.y, spandrel, fw.y / pane.y) * 0.8 : 0.0);
		c = mix(g, vec3(0.16, 0.165, 0.17), frame); ro = mix(own.a + 0.02 * r2, 0.4, frame); glow = room * 0.30 * (1.0 - frame); spec = mix(1.0, 0.5, frame);
		if (grid && mid > 0.0) {                                                            // no two panes hang quite straight: the mirrored sky breaks at every joint
			vec2 e = (vec2(h1(id), h1(id + 7.7)) - 0.5) * 0.010 + (f - 0.5) * 0.006; vec3 vt = unit((VIEW_MATRIX * vec4(t, 0.0)).xyz, NORMAL), vu = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz); NORMAL = normalize(NORMAL + (vt * e.x + vu * e.y) * mid);
		}
	} else if (k == 6) {                                                                             // mesh of lamp rows: grey by day, slow sheets of colour at night
		float rows = line(fract(q.y / 0.32), 0.45, fw.y / 0.32); c = mix(vec3(0.02, 0.026, 0.03), c, rows); float w1 = no(vec2(q.x * 0.045 + p992_time * 0.05, q.y * 0.10 - p992_time * 0.03)), w2 = no(vec2(q.x * 0.09 - p992_time * 0.04, q.y * 0.07 + 9.0));
		glow = mix(vec3(0.02, 0.16, 0.75), mix(vec3(0.75, 0.05, 0.42), vec3(1.0, 0.42, 0.10), w2), smoothstep(0.3, 0.7, w1)) * rows * night * 170.0;
	} else if (k == 7) { glow = c * num * night; }
	else if (k == 4) { ; }
	else {
		vec3 tone = vec3(1.0); float grain = near > 0.0 ? no(q * 23.0) : 0.5;
		if (k == 1) {                                                                                // stone plates, joints 6 mm; the number is the plate's height
			vec2 s = vec2(num * 1.9, num), b = q / s; b.x += 0.5 * mod(floor(b.y), 2.0); vec2 f = fract(b), a = fw / s; float j = max(line(f.x, 0.012 / s.x, a.x), line(f.y, 0.012 / s.y, a.y)); vec2 id = floor(b);
			float speck = near > 0.0 ? no(q * 61.0) * 0.6 + grain * 0.4 : 0.5; tone *= mix(1.0, mix(0.90, 1.07, h1(id)), mid) * mix(1.0, mix(0.84, 1.14, speck), near); tone *= 1.0 - 0.45 * j; rise = -0.006 * j; ro += (h1(id + 3.0) - 0.5) * 0.10 * mid;
		} else if (k == 2) { tone *= mix(0.93, 1.05, fine); rise = (grain * 0.0016 + (near > 0.0 ? no(q * 71.0) : 0.5) * 0.0008) * near + fine * 0.004 * mid; }
		else if (k == 0) { if (num > 0.5) { vec2 s = vec2(400.0, 3.5); float j = line(fract((q.y - 12.4) / s.y), 0.018 / s.y, fw.y / s.y); tone *= 1.0 - 0.35 * j; rise = -0.004 * j; } rise += grain * 0.0004 * near; }
		else if (k == 5) { vec2 f = fract(q / vec2(0.26, 0.30)), a = fw / vec2(0.26, 0.30); tone *= mix(1.0, mix(0.78, 1.16, h1(floor(q / vec2(0.26, 0.30)))), mid) * (1.0 - 0.4 * line(f.y, 0.10, a.y)); rise = 0.03 * sin(f.x * PI) * mid; }
		else if (k == 8) { float a = fw.y / num; float s = line(fract((num > 0.5 ? q.y : q.x) / num), 0.42, num > 0.5 ? a : fw.x / num); c = mix(c, c * 0.10, s); }
		else if (k == 9) { tone *= mix(0.8, 1.12, fine) * mix(1.0, mix(0.7, 1.25, grain), near); }
		if (wall && k != 8) {                                                                        // rain runs down from every ledge; dust gathers just above the next one
			float run = no(vec2(q.x * 1.3 + house, q.y * 0.07)) * 0.6 + no(vec2(q.x * 4.1, q.y * 0.16)) * 0.4; float stain = smoothstep(0.55, 0.95, run) * 0.16 + exp(-above * 1.4) * 0.16; tone *= mix(vec3(1.0), vec3(0.72, 0.68, 0.62), stain * mix(0.6, 1.4, big)); ro += stain * 0.2;
		} else if (wn.y > 0.6) tone *= mix(0.72, 0.98, big);
		c *= tone * mix(0.95, 1.04, big); deep = wall ? 1.0 - 0.28 * exp(-above * 2.6) : 1.0;
		hub = rise * mid;
		float wet = p992_wetness * (wall ? 0.45 : 1.0) * mix(0.6, 1.0, big); c *= mix(1.0, 0.66, wet * step(0.25, own.a)); ro = mix(ro, wall ? 0.38 : 0.12, wet * 0.75);
	}
	NORMAL = relief(NORMAL, VERTEX, hub);      // here and not in a branch: its slopes compare neighbouring pixels
	// flood lamps on the ledges: a bright foot, scallops where the beams start, a long fall upwards
	if (COLOR.g > 0.0 && night > 0.0 && k != 7 && k != 6) {
		float lamps = 0.72 + 0.28 * cos(q.x * TAU / 3.4), foot = mix(1.0, lamps, exp(-above * 0.22)); float up = wall ? 1.0 : wn.y < 0.0 ? 1.0 : 0.12; vec3 lc = mix(vec3(1.0, 0.72, 0.42), vec3(0.62, 0.74, 1.0), COLOR.b);
		glow += c * lc * COLOR.g * foot * up * (30.0 * exp(-above / 7.0) + 9.0 * exp(-above / 34.0)) * smoothstep(-0.05, 0.5, above) * night * (k == 3 ? 0.25 : 1.0);
	}
	ALBEDO = max(c, vec3(0.0)); ROUGHNESS = clamp(ro, 0.04, 1.0); METALLIC = metal; SPECULAR = spec; AO = deep; AO_LIGHT_AFFECT = 0.35; EMISSION = clamp(glow, vec3(0.0), vec3(3000.0));
}
// The same light as the ordinary walls (Runtime/worldgen/godot/shaders/bounce.inc): the sunlit street throws a part of the sun back up.
void light() {
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz; float nl = max(dot(NORMAL, LIGHT), 0.0); vec3 lc = LIGHT_COLOR;
	vec3 body = nl * ATTENUATION * lc / PI; if (LIGHT_IS_DIRECTIONAL) body += lc / PI * vec3(1.0, 0.93, 0.82) * max(dot(LIGHT, up), 0.0) * 0.14 * (0.5 - 0.5 * dot(NORMAL, up));
	vec3 h = unit(VIEW + LIGHT, NORMAL); float a = max(ROUGHNESS * ROUGHNESS, 0.002), nh = max(dot(NORMAL, h), 0.0), nv = max(dot(NORMAL, VIEW), 0.001), vh = max(dot(VIEW, h), 0.0), a2 = a * a, q = nh * nh * (a2 - 1.0) + 1.0;
	float vis = 0.5 / max(mix(2.0 * nl * nv, nl + nv, a), 0.0001); DIFFUSE_LIGHT += body; SPECULAR_LIGHT += min(a2 / (PI * q * q), 400.0) * vis * (0.04 + 0.96 * pow(clamp(1.0 - vh, 0.0, 1.0), 5.0)) * nl * ATTENUATION * lc;
}
