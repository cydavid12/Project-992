#include common
#ifndef P992_CHEAP
#define P992_CHEAP 1
#endif
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley;
// Painted plaster or concrete. COLOR.rgb wall colour, COLOR.a age 0..1, UV metres along and up.
// UV2.x: wall top above the pavement. UV2.y: wall length, so the corner is min(UV.x, length-UV.x). 0 means this mesh has no corner (barriers, sills, roofs, old packs).
// CUSTOM0: (seed*97, world base, sill height in metres or 0, unused). A sill of 0 is not a ledge.
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform float size = 2.4;
uniform float bumpiness = 0.7;
uniform float gloss = 0.0;
varying vec3 w;
#include wallfn
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; CUSTOM0_v = CUSTOM0; wall_span = UV2.y; }
void fragment() {
#if P992_LOD >= 3
	// Past 1.5 km a plaster map is under a pixel. One broad noise keeps the wall from reading as flat clay.
	float n = texture(noise_t, UV * 0.07).r;
	float foot = smoothstep(1.6, 0.0, UV.y);
	vec3 c = COLOR.rgb * mix(0.88, 1.06, n);
	c = mix(c, c * vec3(0.55, 0.51, 0.44), foot * 0.45);
	ALBEDO = c;
	ROUGHNESS = mix(0.78, 0.45, p992_wetness * 0.6) - gloss;
	SPECULAR = 0.5;
#else
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec2 p = UV;
	float px = max(length(fwidth(p)), 1e-4);
	vec3 edge = vec3(1e4);
	if (UV2.y > 0.04) {                              // length lives here; a facade's UV2.y is a window share and must not take this path
		float L = UV2.y;
		edge.x = min(p.x, max(L - p.x, 0.0));
		float hs = wall_house(), h1 = hash(vec2(hs, 6.1)), inset = 0.18 + 0.22 * hash(vec2(hs, 6.4));
		edge.z = abs(p.x - (h1 > 0.5 ? inset : L - inset));
		if (L > 14.0) edge.z = min(edge.z, abs(p.x - L * (0.3 + 0.4 * hash(vec2(hs, 7.2)))));   // a second downpipe on a long front
	}
	if (CUSTOM0_v.z > 0.05) { float u = CUSTOM0_v.z - p.y; if (u >= 0.0) edge.y = u; }
	vec3 c = vec3(0.0); float r = 1.0;
	wall_colour(p, wn, w, UV2.x, CUSTOM0_v.y, COLOR, edge, c, r);
#if P992_LOD < 2
	// Waves, chips and marks have already faded out by the time this lod is on screen (px > 0.16). Compiling them out keeps that fade, and drops the taps.
	float dmg = 1e3;
	if (UV2.x > 0.01 && UV2.x > p.y) dmg = UV2.x - p.y;
	if (edge.x < 20.0) dmg = min(dmg, edge.x);
	if (edge.y < 20.0) dmg = min(dmg, edge.y);
	if (UV2.x > 0.01) wall_wear(dmg, p, mix(COLOR.a, COLOR.a * 0.18, wall_fresh() * wall_vary()), px, c, r);
	wall_marks(p, COLOR.a, px, c);
#endif
	ALBEDO = c;
	ROUGHNESS = mix(r, 0.35, p992_wetness * 0.6) - gloss;
	SPECULAR = mix(0.5, mix(0.22, 0.62, wall_sheen()), wall_vary());   // 0.5 keeps barriers and sills on the old dielectric
	vec2 guv = p / (size * wall_grain());
#if P992_LOD >= 2
	NORMAL = bump(normalize(NORMAL), VERTEX, guv, texture(n_t, guv).xyz, bumpiness);
#else
	NORMAL = bump(wall_waves(normalize(NORMAL), VERTEX, p, px, COLOR.a), VERTEX, guv, texture(n_t, guv).xyz, bumpiness);
#endif
#endif
}
#if P992_CHEAP == 0
#include bounce
#else
#include cheap
void light() {
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	vec3 d; vec3 s;
	cheap_terms(1.0, LIGHT, NORMAL, VIEW, LIGHT_COLOR, ATTENUATION, LIGHT_IS_DIRECTIONAL ? 1.0 : 0.0, up, ROUGHNESS, 0.5, 0.0, vec3(0.04), 0.0, d, s);
	DIFFUSE_LIGHT += d; SPECULAR_LIGHT += s;
}
#endif
