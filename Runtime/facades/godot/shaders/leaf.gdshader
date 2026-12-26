// Clipped hedges and pot plants as a few nested shells of small leaves. COLOR.a = shell (1 outermost).
shader_type spatial;
render_mode cull_disabled;
global uniform float p992_night; global uniform float p992_time; global uniform vec2 p992_wind;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);
instance uniform vec4 flood_geo : instance_index(1) = vec4(3.6, 3.2, 5.0, 0.0);
instance uniform vec4 cover : instance_index(2) = vec4(0.0);          // porch roof height, porch depth, its two ends along the front: what lies under it gets less sky
float cover_ao(vec3 p, vec4 cv) {
	if (cv.x <= 0.0) return 1.0;
	float inx = smoothstep(cv.z - 0.3, cv.z + 0.3, p.x) * smoothstep(cv.w + 0.3, cv.w - 0.3, p.x);
	float porch = smoothstep(cv.x + 0.05, cv.x - 0.25, p.y) * smoothstep(cv.y + 0.6, cv.y - 2.0, p.z) * step(-0.3, p.z) * inx;
	float awn = smoothstep(cv.x - 0.7, cv.x - 1.1, p.y) * smoothstep(cv.y + 3.0, cv.y + 1.5, p.z) * step(cv.y, p.z) * inx * 0.35;
	return 1.0 - 0.8 * porch - awn;
}
#include "neon_light.gdshaderinc"
global uniform vec3 p992_origin;
varying vec3 lp; varying vec3 neon;
float h31(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
void vertex() { vec3 nc = vec3(0.0), nd = vec3(0.0); p992_neon_near((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin, nc, nd); neon = p992_neon_matt(nc, nd, normalize(mat3(MODEL_MATRIX) * NORMAL)); lp = VERTEX; VERTEX += NORMAL * sin(p992_time * 1.9 + VERTEX.x * 2.0 + VERTEX.y * 3.0) * 0.006 * (1.0 + length(p992_wind) * 0.3) * COLOR.a; }
void fragment() {
	vec3 g = lp * 42.0; vec3 id = floor(g); float h = h31(id); vec3 f = fract(g) - 0.5;
	float big = texture(noise_t, lp.xy * 0.6 + lp.zz * 0.5).r;
	if (h < COLOR.a * 0.72 - 0.12 + (0.5 - big) * 0.25 || length(f.xy + f.z * 0.3) > 0.62) discard;
	vec3 c = COLOR.rgb * (0.55 + 0.9 * h31(id + 3.0)) * mix(0.45, 1.0, COLOR.a) * (0.75 + 0.5 * big);
	c = mix(c, vec3(0.32, 0.27, 0.1), step(0.94, h31(id + 7.0)));
	ALBEDO = c; AO = cover_ao(lp, cover); AO_LIGHT_AFFECT = 0.3; ROUGHNESS = 0.55; SPECULAR = 0.35; BACKLIGHT = c * 0.6; NORMAL = normalize(NORMAL + (vec3(h31(id + 1.0), h31(id + 2.0), 0.5) - 0.5) * 0.9);
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);      // above the porch: the flood colour; below: warm cafe light
	EMISSION = c * mix(vec3(1.0, 0.74, 0.46) * 0.55 * step(0.01, flood.a), flood.rgb * flood.a, low) * p992_night * 2.5 + c * neon;
}
