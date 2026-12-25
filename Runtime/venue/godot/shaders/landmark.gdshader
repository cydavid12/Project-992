shader_type spatial;
render_mode cull_back;
#include "res://shaders/wet.gdshaderinc"
// Landmarks and civic buildings (Runtime/venue/landmarks.py). Kinds as in its table K.
global uniform float p992_night;
global uniform float p992_wetness;
global uniform float p992_time;
instance uniform float house = 1.0;
varying vec4 own; varying flat int kind; varying vec3 wn;
#include "res://light/windows.gdshaderinc"
#include "film.gdshaderinc"
float h1(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float no(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), f.x), f.y); }
void vertex() { own = CUSTOM0; kind = int(UV2.x + 0.5); wn = NORMAL; }
void fragment() {
	vec3 c = own.rgb * own.rgb; float ro = own.a; vec2 q = UV; float w = fwidth(q.x) + fwidth(q.y); float sharp = 1.0 - smoothstep(0.02, 0.10, w); float n = no(q * 0.7) * 0.6 + no(q * 3.1) * 0.4; vec3 glow = c * UV2.y;
	float sp = 0.5, streak = no(vec2(q.x * 1.9, q.y * 0.12));
	if (kind == 1) { vec2 b = q / vec2(1.1, 0.46); b.x += 0.5 * mod(floor(b.y), 2.0); vec2 f = fract(b); float j = (step(f.x, 0.012) + step(f.y, 0.026)) * sharp; c *= mix(0.86, 1.12, h1(floor(b))) * mix(0.8, 1.1, n); c = mix(c, c * 0.45, min(j, 1.0)); }
	else if (kind == 2) { vec2 b = q / vec2(0.225, 0.075); b.x += 0.5 * mod(floor(b.y), 2.0); vec2 f = fract(b); float j = min(step(f.x, 0.05) + step(f.y, 0.14), 1.0) * sharp; c *= mix(0.75, 1.2, mix(0.5, h1(floor(b)), sharp)); c = mix(c, vec3(0.27, 0.25, 0.22), j); }
	else if (kind == 3) c *= mix(0.82, 1.08, n);
	else if (kind == 4) { float k = floor(q.x / 0.15); c *= mix(0.7, 1.15, h1(vec2(k, 2.0))) * mix(1.0, 0.4, step(0.94, fract(q.x / 0.15)) * sharp); }
	else if (kind == 10) { vec2 f = fract(q / vec2(0.24, 0.33)); c *= mix(0.7, 1.2, h1(floor(q / vec2(0.24, 0.33)))) * mix(1.0, 0.5, step(f.y, 0.12) * sharp); }
	else if (kind == 8) {                                    // glazed scales in diamond bands
		float row = floor(q.y); float u = q.x + 0.5 * mod(row, 2.0); float k = floor(u); float d = abs(mod(k - 0.5 * mod(row, 2.0), 12.0) - 6.0) + abs(mod(row, 12.0) - 6.0);
		c = d < 1.3 ? vec3(0.62, 0.38, 0.045) : d < 3.4 ? vec3(0.03, 0.10, 0.30) : d < 6.2 ? vec3(0.62, 0.38, 0.045) : vec3(0.045, 0.17, 0.07); c *= mix(0.6, 1.3, h1(vec2(k, row))); vec2 f = vec2(fract(u) - 0.5, fract(q.y)); c = mix(c, vec3(0.05), smoothstep(0.86, 1.0, f.y + f.x * f.x * 1.6) * 0.7 * (1.0 - smoothstep(0.2, 0.7, w)));
	} else if (kind == 5 || kind == 6) {
		vec2 cell = kind == 6 ? vec2(1.6, 3.735) : vec2(3.6, 3.4); vec2 f = fract(q / cell); float glass = 1.0;
		if (kind == 6) { float a = w * 0.5; glass = smoothstep(0.16 - a, 0.18 + a, f.x) * smoothstep(0.84 + a, 0.82 - a, f.x) * smoothstep(0.22 - a, 0.24 + a, f.y) * smoothstep(0.86 + a, 0.84 - a, f.y); glass = mix(glass, 0.42, smoothstep(0.5, 1.6, w)); }
		vec3 wv = (INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz; vec3 nn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz); vec3 t = normalize(cross(vec3(0.0, 1.0, 0.0), nn)); vec3 v = vec3(dot(wv, t), wv.y, max(-dot(wv, nn), 0.03)); float on;
		vec3 room = p992_room(q, v, vec3(cell, 4.5), house * 17.0, kind == 6 ? 0.34 : UV2.y > 0.5 ? 1.0 : 0.45, smoothstep(0.05, 0.6, p992_night), on);
		c = mix(c * mix(0.85, 1.08, n), vec3(0.018, 0.022, 0.026), glass); ro = mix(ro, 0.07, glass); glow = room * 0.35 * glass;
	} else if (kind == 9) { vec2 px = q * vec2(240.0, 160.0); float led = mix(1.0, 0.55 + 0.9 * (1.0 - smoothstep(0.2, 0.5, length(fract(px) - 0.5))), 1.0 - smoothstep(0.3, 0.9, fwidth(px.x))); c = film(fract(q), p992_time, house + floor(q.x) + own.r) * led; glow = c * mix(2200.0, 34.0, p992_night); ro = 0.25; }
	if (kind <= 4 || kind == 10) { float soot = smoothstep(0.45, 0.85, streak) * 0.28 * step(abs(wn.y), 0.6); c *= 1.0 - soot; wet_wall(c, ro, sp, (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz, q.x, 3.0, 9.0, 2.0, 1.0); }
	if (UV2.y > 1.0 && kind == 0) glow *= mix(0.12, 0.25, smoothstep(0.05, 0.5, p992_night));
	ALBEDO = c; ROUGHNESS = clamp(ro, 0.05, 1.0); METALLIC = COLOR.a; SPECULAR = sp; EMISSION = glow;
}
