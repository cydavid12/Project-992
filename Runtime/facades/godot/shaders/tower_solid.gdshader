// Everything solid on a downtown tower: balcony slabs, piers, fins, stone bases, canopies, roofs and their machines. UV = metres on the face, UV2 = metres below the edge that
// sheds water (9 = none), metres above the ground. COLOR = colour, alpha = kind / 8: 0 paint, 1 precast concrete in panels, 2 polished stone, 3 painted metal, 4 roofing, 5 soffit, 6 bright metal, 7 louvres.
// Two reads of noise_t, one of the wall scans.
shader_type spatial;
global uniform float p992_night; global uniform float p992_wetness;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
uniform sampler2DArray p_t : filter_linear_mipmap_anisotropic, repeat_enable;      // the scans of the ordinary houses (worldgen, shared/walls_p.res): rg slope, b brightness, a roughness in one reading. 0 fine stucco, 1 rough stucco, 2 trowelled, 3 scratched, 6 cast concrete
varying vec3 ln; varying flat float kd;
void vertex() { ln = NORMAL; kd = floor(COLOR.a * 8.0 + 0.5); }
vec3 h3(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
float cut(float x, float a, float b, float w) { return (clamp(x + w * 0.5, a, b) - clamp(x - w * 0.5, a, b)) / w; }
float lines(float x, float s, float h, float w) { x /= s; w /= s; h /= s; float t = fract(x + 0.5) - 0.5; return mix(cut(t, -h, h, w), min(2.0 * h, 1.0), smoothstep(0.25, 0.55, w)); }
void fragment() {
	int k = int(kd); vec2 m = UV; vec2 w = fwidth(m) + 1e-4; float px = max(w.x, w.y); vec4 a = texture(noise_t, m * 0.061 + 0.17); vec4 b = texture(noise_t, vec2(m.x * 0.33, m.y * 0.09)); vec3 c = COLOR.rgb; float r = 0.82, metal = 0.0, spec = 0.4;
	vec2 g1 = dFdx(m), g2 = dFdy(m);
	if (k == 1 || k == 2) {      // panels: each a little different, thin joints
		vec2 s = k == 1 ? vec2(1.5, 1.2) : vec2(1.2, 0.75); vec2 e = m / s; e.x += k == 2 ? 0.5 * mod(floor(e.y), 2.0) : 0.0; float j = max(lines(e.x, 1.0, 0.005, w.x / s.x), lines(e.y, 1.0, 0.008, w.y / s.y)); vec3 h = h3(floor(e) + 3.0); float fade = 1.0 - smoothstep(0.3, 1.0, px / s.y);
		c *= 1.0 + (h.x - 0.5) * (k == 1 ? 0.10 : 0.20) * fade; if (k == 2) { float vein = texture(noise_t, m * vec2(0.5, 1.9) + h.yz * 7.0).b; float speck = textureGrad(noise_t, m * 5.3, g1 * 5.3, g2 * 5.3).b; c *= 0.78 + 0.26 * vein + 0.24 * (speck - 0.1) * (1.0 - smoothstep(0.004, 0.03, px)); r = 0.24 + 0.2 * b.r; spec = 0.5; }
		c *= 1.0 - 0.6 * j; r = mix(r, 0.9, j);
	} else if (k == 3) { r = 0.42 + 0.2 * a.g; c *= 0.94 + 0.1 * a.r; }
	else if (k == 4) { r = 0.95; c *= 0.62 + 0.7 * a.g * b.r + 0.25 * a.b; c = mix(c, c * 0.55, smoothstep(0.62, 0.8, a.r)); }      // ponds have dried here
	else if (k == 5) { r = 0.9; c *= 0.95 + 0.08 * a.r; }
	else if (k == 6) { r = 0.22 + 0.15 * a.g; metal = 0.9; }
	else if (k == 7) { float sl = lines(m.y, 0.17, 0.06, w.y); c = mix(vec3(0.02), c, sl); r = 0.5; }
	if (k <= 1) { c *= 0.95 + 0.10 * a.r; }
	if (k <= 1 || k == 5) { vec4 pm = textureGrad(p_t, vec3(m * (k == 1 ? 0.37 : 0.52), k == 1 ? 6.0 : 0.0), g1 * 0.45, g2 * 0.45); c *= pm.b * pm.b * 2.5; r += pm.a - 0.82; NORMAL_MAP = vec3(pm.xy, 1.0); NORMAL_MAP_DEPTH = 0.8; }
	// water leaves its marks below every edge, and dirt lies on what faces the sky
	float drip = UV2.x; if (k <= 1) { float st = exp(-drip / (0.10 + 0.9 * b.a * b.a)) * smoothstep(0.4, 0.85, b.a) * 0.55 + exp(-drip / 0.04) * 0.2; c = mix(c, c * vec3(0.42, 0.39, 0.34), clamp(st, 0.0, 0.8) * (1.0 - smoothstep(0.1, 0.6, px))); }
	if (k <= 2) c *= 1.0 - 0.26 * exp(-max(drip, 0.0) * 5.0) - 0.08 * exp(-max(drip, 0.0) * 0.9);      // sky lost under the edge above
	float up = smoothstep(0.5, 0.9, ln.y); c *= 1.0 - 0.34 * smoothstep(-0.4, -0.9, ln.y); if (k != 4) c = mix(c, c * vec3(0.62, 0.59, 0.52), up * (0.4 + 0.5 * a.g)); c = mix(c, c * vec3(0.5, 0.47, 0.41), smoothstep(0.5 + 1.1 * a.r, 0.0, UV2.y) * 0.75 * step(0.0, UV2.y) * (1.0 - up));
	c *= 1.0 - 0.35 * p992_wetness * (metal > 0.5 ? 0.0 : 1.0) * (0.4 + 0.6 * up); ALBEDO = c; ROUGHNESS = mix(r, r * 0.45, p992_wetness * (0.35 + 0.65 * up)); METALLIC = metal; SPECULAR = spec; if (k == 5) { AO = 0.72; AO_LIGHT_AFFECT = 0.2; }
}
