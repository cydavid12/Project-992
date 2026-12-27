#include common
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley;
// Painted plaster or concrete. COLOR.rgb wall colour, COLOR.a age 0..1, UV metres along and up.
// UV2.x: wall top above the pavement. UV2.y: wall length, so the corner is min(UV.x, length-UV.x). 0 means this mesh has no corner (barriers, sills, roofs, old packs).
// CUSTOM0: (seed*97, world base, sill height in metres or 0, unused). A sill of 0 is not a ledge.
// P992_LOD, set by pack.gd: 0 near; 1 from 170 m, where a pixel is over 10 cm and waves, chips and cracks have faded out; 2 from 620 m, without the plaster; 3 from 1500 m
uniform float bumpiness = 0.7;
uniform float gloss = 0.0;
varying vec3 w;
#include wallfn
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; CUSTOM0_v = CUSTOM0; wall_span = UV2.y; wall_look = wall_kind(floor(CUSTOM0.x + 1e-4), CUSTOM0.x, COLOR.a); }
void fragment() {
#if P992_LOD >= 3
	float n = texture(d_t, UV / 14.0).r;                        // one broad noise keeps the wall from reading as flat clay
	vec3 c = COLOR.rgb * mix(0.88, 1.06, n);
	ALBEDO = mix(c, c * vec3(0.55, 0.51, 0.44), smoothstep(1.6, 0.0, UV.y) * 0.45);
	ROUGHNESS = mix(0.78, 0.45, p992_wetness * 0.6) - gloss;
#else
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec2 p = UV;
	float px = max(length(fwidth(p)), 1e-4);
	vec3 edge = vec3(1e4);
	if (UV2.y > 0.04) {                              // length lives here; a facade's UV2.y is a window share and must not take this path
		float L = UV2.y;
		edge.x = min(p.x, max(L - p.x, 0.0));
#if P992_LOD == 0
		float hs = wall_house(), h1 = hash(vec2(hs, 6.1)), inset = 0.18 + 0.22 * hash(vec2(hs, 6.4));
		edge.z = abs(p.x - (h1 > 0.5 ? inset : L - inset));
		if (L > 14.0) edge.z = min(edge.z, abs(p.x - L * (0.3 + 0.4 * hash(vec2(hs, 7.2)))));   // a second downpipe on a long front
#endif
	}
	if (CUSTOM0_v.z > 0.05) { float u = CUSTOM0_v.z - p.y; if (u >= 0.0) edge.y = u; }
	vec3 c = vec3(0.0); float r = 1.0;
#if P992_LOD == 2
	vec4 m = p_mean;                                 // the map is one flat colour from here on
#else
	vec4 m = wall_read(p);
#endif
	wall_colour(p, px, m, wn, w, UV2.x, CUSTOM0_v.y, COLOR, edge, c, r);
#if P992_LOD == 0
	if (UV2.x > 0.01) wall_wear(min(UV2.x > p.y ? UV2.x - p.y : 1e3, min(edge.x, edge.y)), p, wall_look.z, px, c, r);
	wall_marks(p, COLOR.a, px, c);
	vec3 joint = wall_joint(p, px); c *= 1.0 - 0.45 * joint.x;
	NORMAL = lean(normalize(NORMAL), VERTEX, p, wall_slope(p, px, COLOR.a, m, bumpiness) + joint.yz);
#elif P992_LOD == 1
	NORMAL = lean(normalize(NORMAL), VERTEX, p, (m.xy * 2.0 - 1.0) * bumpiness);
#endif
	float open = wall_open(UV2.x > 0.01 ? max(UV2.x - p.y, 0.0) : 1e3, edge, max(w.y - CUSTOM0_v.y, 0.0), CUSTOM0_v.y != 0.0 && abs(wn.y) < 0.5 ? 1.0 : 0.0);
	AO = open; AO_LIGHT_AFFECT = 0.28;
	ALBEDO = c;
	ROUGHNESS = mix(r, 0.35, p992_wetness * 0.6) - gloss;
	SPECULAR = mix(0.5, mix(0.22, 0.62, wall_sheen()), wall_vary()) * smoothstep(0.0, 0.25, dot(NORMAL, VIEW));      // a normal bent away from the eye would mirror the whole sky   // 0.5 keeps barriers and sills on the old dielectric
#endif
}
#include bounce
