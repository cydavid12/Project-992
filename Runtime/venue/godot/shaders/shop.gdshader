shader_type spatial;
render_mode cull_back;
// Shop rooms, fittings and goods of World/stores*.py. See Runtime/venue/stores.py for what each vertex value means.
uniform sampler2D sheet_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform int mode = 0;               // 0 painted surfaces and goods, 1 packs and magazines, 2 signs and menus, 4 screens
instance uniform float lit = 1.0;   // 1 open, about 0.06 after hours
instance uniform float lux = 450.0;
global uniform float p992_time;
global uniform float p992_wetness;
global uniform float p992_night;
varying vec3 at; varying vec3 up;
varying vec4 own; varying flat int kind;
float h(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
void vertex() { at = VERTEX; up = NORMAL; own = CUSTOM0; kind = int(UV2.x + 0.5); }
void fragment() {
	vec3 c = own.rgb * own.rgb; float ro = own.a; float me = COLOR.a; float glow = UV2.y; float d = -VERTEX.z; float close = 1.0 - smoothstep(6.0, 22.0, d);
	vec2 q = UV; float n = noise(q * 2.3 + at.xz);
	if (mode == 0) {
		if (kind == 1 || kind == 2) {            // boards 14 cm wide, grain along them
			vec2 b = kind == 1 ? q.yx : q; float k = floor(b.x / 0.14); float g = noise(vec2(b.x * 26.0, b.y * 1.7 + k * 7.3)); float gap = smoothstep(0.485, 0.497, abs(fract(b.x / 0.14) - 0.5)) * close;
			c *= mix(vec3(0.62, 0.56, 0.50), vec3(1.18, 1.12, 1.05), smoothstep(0.2, 0.8, g)) * mix(0.82, 1.14, h(vec2(k, 3.0))) * (1.0 - 0.75 * gap); ro += (g - 0.5) * 0.2;
		} else if (kind >= 3 && kind <= 5) {     // tiles
			float s = kind == 3 ? 0.45 : kind == 4 ? 0.10 : 0.30; vec2 f = fract(q / s); vec2 i = floor(q / s); float e = min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y));
			float w = fwidth(q.x / s) + fwidth(q.y / s); float j = kind == 4 ? 0.025 : 0.004 / s; float gr = (1.0 - smoothstep(j * 0.6, j * 1.4 + w, e)) * clamp(j * 3.0 / max(w, 1e-4), 0.0, 1.0);
			c *= mix(0.93, 1.05, h(i)); if (kind == 5 && mod(i.x + i.y, 2.0) > 0.5) c = vec3(0.028, 0.027, 0.026); c = mix(c, c * 0.43, gr); ro = mix(ro + n * 0.12, 0.85, gr);
		} else if (kind == 6) { float t = h(floor(q * 90.0)); c = mix(c, mix(vec3(0.10, 0.09, 0.08), vec3(0.75, 0.66, 0.52), h(floor(q * 90.0) + 7.0)), step(0.62, t) * 0.5 * close); ro += n * 0.12; }
		else if (kind == 7) c *= mix(0.85, 1.1, noise(q * 9.0));
		else if (kind == 8) { vec2 b = q / vec2(0.22, 0.075); b.x += 0.5 * mod(floor(b.y), 2.0); vec2 f = fract(b); float m = max(step(f.x, 0.03), step(f.y, 0.09)) * close; c = mix(c * mix(0.7, 1.15, h(floor(b))), vec3(0.30, 0.28, 0.25), m); }
		else if (kind == 11) c = mix(c * vec3(0.42, 0.30, 0.22), c * vec3(1.25, 1.2, 1.1), smoothstep(0.25, 0.75, noise(q * 38.0)));
		else if (kind == 12) c *= mix(0.55, 1.35, noise(q * 22.0));
		else c *= mix(0.90, 1.08, n);
		if (kind == 9) { c *= mix(1.0, 0.6, p992_wetness); ro = mix(ro, 0.3, p992_wetness * 0.7); }
		c = mix(c, vec3(0.06, 0.05, 0.04), smoothstep(0.55, 0.85, n) * 0.12 * (1.0 - me));
	} else if (mode == 1) { c = mix(texture(sheet_t, UV).rgb, vec3(0.30, 0.29, 0.27), 0.14); ro = 0.36; me = 0.0; }
	else if (mode == 2) { vec4 s = texture(sheet_t, UV); if (s.a < 0.5) discard; c = s.rgb; me = 0.0; }
	else if (mode == 4) { vec2 g = UV + vec2(sin(p992_time * 0.23 + UV2.x * 5.0), cos(p992_time * 0.17)) * 0.2; float t = floor(p992_time / 6.0) + UV2.x * 3.0; c = 0.5 + 0.5 * cos(vec3(0.0, 2.1, 4.2) + t * 1.7 + g.x * 3.0 + noise(g * 4.0) * 2.0); c *= smoothstep(0.75, 0.2, length(g - 0.5)) + 0.1; ro = 0.15; me = 0.0; }
	float depth = max(-at.z, 0.0); float out_ = at.z > 0.02 ? 1.0 : 0.0;
	vec3 e = COLOR.rgb * COLOR.rgb * 8.0 * lux * lit;
	ALBEDO = c * (mode == 2 && glow > 0.01 ? 0.5 : 1.0); ROUGHNESS = clamp(ro, 0.06, 1.0); METALLIC = me; SPECULAR = 0.5;
	EMISSION = c * e * (1.0 - 0.7 * me) / 3.14159 + (mode == 4 ? c * 160.0 : c * glow * (mode == 2 ? 95.0 : 160.0)) * mix(0.25, 1.0, lit);
	// Daylight reaches a room only through its front.
	AO = mix(0.5 * (1.0 - depth / sqrt(depth * depth + 5.0)), 1.0, out_); AO_LIGHT_AFFECT = 0.0;
}
