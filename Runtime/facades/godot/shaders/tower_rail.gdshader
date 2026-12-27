// Balcony rail. Clear glass is not drawn as transparent (no sorting, no second layer to shade): the look goes on behind the pane, meets the balcony floor, the wall of
// the flat or the slab above, and that is what the pane shows, under its own reflection. UV = metres along and above the slab, UV2 = depth of the balcony, storey height.
// COLOR = tint of the glass, or paint; alpha 1 glass, 0.67 closed panel, 0.33 bars. No texture.
shader_type spatial;
global uniform float p992_night; global uniform float p992_lit_home;
varying vec3 vt;
void vertex() { vec3 n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); vec3 d = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - INV_VIEW_MATRIX[3].xyz; vt = vec3(dot(d, normalize(cross(vec3(0.0, 1.0, 0.0), n))), d.y, dot(d, n)); }
float cut(float x, float a, float b, float w) { return (clamp(x + w * 0.5, a, b) - clamp(x - w * 0.5, a, b)) / w; }
float lines(float x, float s, float h, float w) { x /= s; w /= s; h /= s; float t = fract(x + 0.5) - 0.5; return mix(cut(t, -h, h, w), min(2.0 * h, 1.0), smoothstep(0.25, 0.55, w)); }
float h1(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
void fragment() {
	vec3 d = normalize(vt); d.z = min(d.z, -0.06); float D = UV2.x, H = UV2.y; vec2 p = UV; vec2 w = fwidth(p) + 1e-4; vec2 s = d.xy / -d.z;
	vec2 b = p + s * D; float zf = s.y < -1e-3 ? p.y / -s.y : 1e3, zc = s.y > 1e-3 ? (H - 0.2 - p.y) / s.y : 1e3;      // metres behind the pane where floor and ceiling are met
	float fr = lines(b.x, 1.35, 0.035, w.x); vec3 wall = mix(vec3(0.045, 0.06, 0.065), vec3(0.42), fr); wall += vec3(0.10, 0.10, 0.09) * step(0.6, h1(floor(vec2(b.x / 1.35, 3.0)))) * (1.0 - smoothstep(0.3, 1.0, w.x));
	vec3 back = wall; back = mix(back, vec3(0.44, 0.42, 0.39) * mix(1.0, 0.55, clamp(zf / D, 0.0, 1.0)), smoothstep(0.03, -0.03, zf - D)); back = mix(back, vec3(0.26, 0.255, 0.25), smoothstep(0.03, -0.03, zc - D));
	// things people keep on a balcony: a dark shape here and there, half way back
	vec2 q = p + s * D * 0.55; float cell = floor(q.x / 1.7); float k = h1(vec2(cell, floor(H * 1000.0 + 0.5) * 0.007)); float wd = 0.18 + 0.4 * h1(vec2(cell, 4.0)); float thing = step(0.62, k) * cut(fract(q.x / 1.7) * 1.7, 0.5, 0.5 + wd, w.x) * cut(q.y, 0.0, 0.45 + 0.5 * h1(vec2(cell, 9.0)), w.y) * step(D * 0.55, min(zf, zc));
	back = mix(back, mix(vec3(0.05, 0.09, 0.035), vec3(0.16, 0.14, 0.12), step(0.8, k)), thing * 0.85);
	float top = cut(p.y, 1.02, 1.2, w.y), foot = cut(p.y, -1.0, 0.07, w.y), post = lines(p.x, 1.5, 0.012, w.x); float metal = clamp(top + foot + post, 0.0, 1.0); vec3 A; vec3 F = vec3(0.0); float r = 0.6;
	if (COLOR.a > 0.9) { F = vec3(0.075, 0.085, 0.085) * (1.0 - metal); A = mix(back * COLOR.rgb, vec3(0.5), metal); r = mix(0.05, 0.4, metal); }
	else if (COLOR.a > 0.5) { A = COLOR.rgb * mix(1.0, 0.7, lines(p.x, 1.5, 0.006, w.x)); r = 0.7; }
	else { float bars = max(lines(p.x, 0.11, 0.009, w.x), max(top, foot)); A = mix(back, COLOR.rgb, clamp(bars, 0.0, 1.0)); }
	vec3 S = A + F; ALBEDO = S; METALLIC = dot(F, vec3(0.33)) / max(dot(S, vec3(0.33)), 1e-3); ROUGHNESS = r; SPECULAR = 0.4; EMISSION = back * vec3(1.55, 0.70, 0.23) * p992_night * p992_lit_home * 1.5 * step(0.9, COLOR.a);
}
