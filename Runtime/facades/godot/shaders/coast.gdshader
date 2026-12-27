// Painted render of Collins Avenue, Indian Creek Drive and 41st Street (fx/coast.py). Same attributes as stucco.gdshader: COLOR = paint with the baked shade of slabs above
// (alpha < 0.9: rust in the streaks), UV = metres along and up the wall, UV2.x = metres below the nearest ledge, UV2.y = metres above the wall's foot.
// Texture reads: 3 far, 4 within about 30 m.
shader_type spatial;
global uniform float p992_night; global uniform float p992_wetness;
uniform sampler2DArray p_t : filter_linear_mipmap_anisotropic, repeat_enable;      // the scans of the ordinary houses (worldgen, shared/walls_p.res): rg slope, b brightness, a roughness in one reading. 0 fine stucco, 1 rough stucco, 2 trowelled, 3 scratched, 6 cast concrete
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);                      // colour of the light washing the front at night, alpha = strength
instance uniform vec4 flood_geo : instance_index(1) = vec4(3.6, 3.2, 5.0, 0.0);   // height of the first floor, spacing of the lamps, reach, seed of the house
#include "sign_light.gdshaderinc"
varying vec3 lp; varying vec3 ln;
void vertex() { lp = VERTEX; ln = NORMAL; }
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
void fragment() {
	vec2 m = UV; float drip = UV2.x, foot = UV2.y, up = ln.y, seed = flood_geo.w, vert = 1.0 - abs(up);
	vec2 o = vec2(seed * 7.31, seed * 3.17); float age = 0.25 + 0.75 * fract(seed * 13.7);      // some houses were painted last year, some twenty years ago
	vec2 gx = dFdx(m), gy = dFdy(m); float px = max(length(gx), length(gy)); float near = 1.0 - smoothstep(0.012, 0.03, px);
	vec4 nz = texture(noise_t, m * vec2(0.043, 0.031) + lp.zx * 0.011 + o);
	vec4 sn = texture(noise_t, vec2(m.x * 0.83, m.y * 0.03) + o);                       // stretched downwards: rain
	vec3 c = COLOR.rgb; float lum = dot(c, vec3(0.3, 0.6, 0.1));
	c = mix(c, mix(vec3(lum), c, 0.72) * 1.03 + 0.01, smoothstep(0.42, 0.8, nz.r) * age * 0.5);       // chalked by the sun in wide soft fields
	c *= 0.96 + 0.08 * nz.g;
	// patch of newer paint, rare and straight-edged
	vec2 pg = m / vec2(3.7, 2.3) + o, pi = floor(pg), pf = fract(pg); float ph = h21(pi); float ew = max(px / 2.3, 0.004);
	float rect = step(0.965, ph) * smoothstep(0.0, ew, min(min(pf.x - 0.15, 0.85 - pf.x), min(pf.y - 0.2, 0.8 - pf.y))) * vert * age;
	c *= 1.0 + rect * (h21(pi + 2.0) - 0.45) * 0.16;
	// streaks under everything that sheds water, longest where the noise is densest; rust under metal
	float rust = step(COLOR.a, 0.9);
	float reach = exp(-drip / (0.18 + 1.5 * sn.b * sn.b)); float st = smoothstep(0.5, 0.78, sn.g) * reach + smoothstep(0.62, 0.8, sn.r) * reach * 0.6 + 0.3 * exp(-drip / 0.06);
	c = mix(c, c * mix(vec3(0.47, 0.44, 0.38), vec3(0.62, 0.34, 0.16), rust), clamp(st * (0.35 + 0.6 * age + 0.4 * rust) * (0.12 + 1.15 * smoothstep(0.40, 0.62, nz.g)), 0.0, 0.8) * vert);      // in places, not a comb under every edge
	// foot: splashed dirt and a thin green damp line, uneven
	float ft = exp(-max(foot, 0.0) * (3.6 - 2.2 * nz.b)) * vert; c = mix(c, c * vec3(0.52, 0.51, 0.43), ft * (0.35 + 0.5 * age));
	float topd = smoothstep(0.5, 0.9, up); c = mix(c, c * vec3(0.50, 0.49, 0.45) * (0.8 + 0.5 * nz.b), topd * 0.75);
	float rough = 0.80 + 0.12 * nz.b - rect * 0.12; vec4 pm = texture(p_t, vec3(m * 0.55 + o, floor(fract(seed * 5.3) * 3.99))); vec3 nm = vec3(pm.xy, 1.0); float dep = 0.7;
	c *= pm.b * pm.b * 2.5; rough += pm.a - 0.82;      // the mipmaps let the grain go, not a distance: it was gone 25 m off
	if (near > 0.0) {      // grain, trowel waves, knocked edges: only where a pixel can show them
		vec4 f = textureGrad(noise_t, m * 0.61 + o, gx * 0.61, gy * 0.61);
		float edge = max(exp(-drip / 0.05), smoothstep(0.35, 0.0, foot) * 0.8); float chip = smoothstep(0.66, 0.70, f.r * 0.7 + f.a * 0.3 + edge * 0.10 - 0.05) * clamp(edge * 1.3, 0.0, 1.0) * age * near;
		c = mix(c, vec3(0.40, 0.375, 0.33) * (0.8 + 0.4 * f.g), chip); rough = mix(rough, 0.96, chip); dep = 0.7 + 0.5 * near * chip; rough += (f.b - 0.5) * 0.12 * near;
	}
	float ao = (1.0 - 0.42 * exp(-max(drip, 0.0) * 5.0) - 0.12 * exp(-max(drip, 0.0) * 0.9)) * (1.0 - vert * (0.36 * exp(-max(foot, 0.0) * 3.2) + 0.12 * exp(-max(foot, 0.0) * 0.55)));
	float wet = p992_wetness * (0.35 + 0.65 * max(topd, exp(-max(foot, 0.0) * 1.5))); c *= mix(1.0, 0.62, wet); rough = mix(rough, 0.42, wet * 0.8);
	ALBEDO = c * mix(1.0, ao, 0.5); AO = ao; AO_LIGHT_AFFECT = 0.25; ROUGHNESS = clamp(rough, 0.3, 1.0); SPECULAR = 0.35;
	NORMAL_MAP = nm; NORMAL_MAP_DEPTH = dep;
	// night: soft light from the lit ground floor, and for hotels a wash from lamps standing at the first floor
	float dh = lp.y - flood_geo.x, face = smoothstep(0.1, 0.7, ln.z) + smoothstep(-0.3, -0.8, up) * 0.7; vec3 e = vec3(0.0);
	float dx = (fract(m.x / flood_geo.y) - 0.5) * flood_geo.y; float pool = exp(-dx * dx / pow(0.4 + 0.32 * max(dh, 0.0), 2.0)) / (1.0 + pow(max(dh, 0.0) / flood_geo.z, 2.0)) * smoothstep(-0.2, 0.3, dh);
	e += mix(flood.rgb, vec3(dot(flood.rgb, vec3(0.33)) + 0.2), 0.3) * flood.a * pool * clamp(face, 0.0, 1.0);
	e += vec3(1.0, 0.76, 0.5) * 0.10 * smoothstep(0.2, -1.2, dh) * clamp(face, 0.0, 1.0);
	EMISSION = c * e * p992_night * 10.0;
	if (p992_night > 0.15) EMISSION += c * sign_light(lp, normalize(ln)) * smoothstep(0.15, 0.65, p992_night);
}
