#include common
render_mode diffuse_burley;
uniform float room_nits = 36.0;   // lit homes and offices
uniform float shop_nits = 130.0;
varying flat vec4 cu;
varying vec3 w;
#include roomfn
void vertex() { cu = CUSTOM0; w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; }
void fragment() {
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, -dot(v, n));
	float seed = cu.x, kind = cu.y;
	float evening = smoothstep(0.05, 0.6, p992_night);
	float lit = step(COLOR.a, kind > 1.5 && kind < 3.5 ? p992_lit_shop : kind >= 4.0 ? p992_lit_office : p992_lit_home);
	float side = kind > 1.5 && kind < 3.5 ? 0.3 : 0.7;
	vec3 glow = vec3(0.0), c = vec3(0.0);
	if (kind > 1.5 && kind < 3.5) { vec3 q = shop_room(UV, d, UV2.x, int(seed + 0.5), length(fwidth(UV))); c = q * 0.15; glow = q * vec3(1.0, 0.76, 0.50) * shop_nits * mix(0.06, 1.0, step(hash(vec2(seed, floor(UV2.x * 10.0))), p992_lit_shop)); }
	else c = behind(UV, d, vec3(UV2, cu.z), side, UV2.x - side, seed, kind, COLOR.rgb, lit, glow);
	// 0.15: by day a shop lies far darker behind its pane than the street; at 0.36 a sunny pane read as a brown painted board (Mac picture r2_km18_20)
	bool tower = kind >= 4.0;
	if (tower) { float g = floor(fract(kind) * 10.0 + 0.5); c *= g < 0.5 ? vec3(0.45, 0.62, 0.66) : g < 1.5 ? vec3(0.42, 0.55, 0.70) : vec3(0.5); }
	ALBEDO = c * 0.88;
	EMISSION = kind > 1.5 && kind < 3.5 ? glow : glow * room_nits;
	EMISSION = any(isnan(EMISSION)) ? vec3(0.0) : clamp(EMISSION, vec3(0.0), vec3(1500.0));
	vec2 wob = (vec2(texture(noise_t, UV / 2.7 + seed * 0.13).r, texture(noise_t, UV / 2.7 + seed * 0.29 + 0.5).r) - 0.5) * (tower ? 0.012 : 0.022);
	vec3 wn = normalize(n + T * wob.x + vec3(0.0, wob.y, 0.0));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ROUGHNESS = 0.03 + 0.05 * p992_wetness;
	SPECULAR = (tower ? 1.0 : 0.62) * mirror(reflect(v, n), w);
	METALLIC = tower ? 0.25 : 0.0;
}
