// Awning and umbrella canvas, seen from both sides, light shining through. UV2.x = stripes per UV unit (0 none), UV2.y = how light the second stripe is.
shader_type spatial;
render_mode cull_disabled;
global uniform float p992_night; global uniform float p992_time; global uniform vec2 p992_wind; global uniform float p992_flap; global uniform float p992_wetness;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);
instance uniform vec4 flood_geo : instance_index(1) = vec4(3.6, 3.2, 5.0, 0.0);
#include "neon_light.gdshaderinc"
global uniform vec3 p992_origin;
varying vec3 lp; varying vec3 neon;      // colour of the signs on this cloth, from both sides
void vertex() {
	vec3 nc = vec3(0.0), nd = vec3(0.0); p992_neon_near((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin, nc, nd); vec3 gn = normalize(mat3(MODEL_MATRIX) * NORMAL); neon = p992_neon_matt(nc, nd, gn) + 0.5 * p992_neon_matt(nc, nd, -gn);
	lp = VERTEX; float free = COLOR.a < 0.99 ? 1.0 - COLOR.a : 0.0;      // loose edges (valances) move in the wind
	float w = min(length(p992_wind), 14.0) * 0.012 + 0.006, x = VERTEX.x * 3.1 + VERTEX.z * 2.0, gust = 0.6 + 0.4 * sin(p992_time * 0.6 + x * 0.05);      // p992_flap grows with the wind (main.gd), so a storm beats faster, not only farther
	VERTEX += NORMAL * (0.7 * sin(p992_flap * 2.0 + x) + 0.4 * sin(p992_flap * 5.0 + x * 2.1)) * w * gust * free * 4.0;
}
void fragment() {
	vec3 c = COLOR.rgb; float st = UV2.x > 0.01 && UV2.x < 8.5 ? step(0.5, fract(UV.x * UV2.x)) : 0.0; c = mix(c, mix(c, vec3(0.9, 0.88, 0.82), UV2.y), st);
	float n = texture(noise_t, lp.xz * 0.35 + lp.yy * 0.3).r, n2 = texture(noise_t, lp.xz * 1.7).g;
	c *= 0.9 + 0.16 * n; c = mix(c, c * vec3(0.6, 0.61, 0.55), smoothstep(0.6, 0.85, n2) * 0.28);       // sun fade and mildew
	float weave = 0.94 + 0.06 * sin(lp.x * 900.0) * sin((lp.z + lp.y) * 900.0);
	if (!FRONT_FACING) { NORMAL = -NORMAL; c *= 0.8; }
	c *= 1.0 - 0.25 * p992_wetness; ALBEDO = c * weave; ROUGHNESS = mix(0.85, 0.5, p992_wetness); SPECULAR = 0.2; BACKLIGHT = c * 0.55;
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);      // above the porch: the flood colour; below: warm cafe light
	EMISSION = c * mix(vec3(1.0, 0.74, 0.46) * 0.55 * step(0.01, flood.a), flood.rgb * flood.a, low) * p992_night * 4.0 + c * neon;
}
