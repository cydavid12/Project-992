#include common
#ifndef P992_LOD
#define P992_LOD 0
#endif
render_mode diffuse_burley;
uniform float room_nits = 16.0;   // lit homes and offices
uniform float shop_nits = 48.0;
uniform sampler2D wave_t : filter_linear_mipmap, repeat_enable;
varying flat vec4 cu;
varying vec3 w;
varying flat vec3 mid;   // middle of the window on the wall, y = floor of the room: the far wall (facade.gdshader) finds the same point, so a window keeps its light when the level changes
#include roomfn
void vertex() { cu = CUSTOM0; w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin;
	vec3 n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); mid = w - normalize(cross(vec3(0.0, 1.0, 0.0), n)) * (UV.x - UV2.x * 0.5) + n * (cu.y >= 4.0 ? 0.03 : 0.14); mid.y = w.y - UV.y;
}
void fragment() {
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, -dot(v, n));
	float seed = cu.x, kind = cu.y;
	float evening = smoothstep(0.05, 0.6, p992_night);
	float side = kind > 1.5 && kind < 3.5 ? 0.3 : 0.7;
	vec3 glow = vec3(0.0), c = vec3(0.0);
	if (kind > 1.5 && kind < 3.5) { vec3 q = shop_room(UV, d, UV2.x, int(seed + 0.5), length(fwidth(UV))); c = q * 0.36; glow = q * shop_lamp(seed) * shop_nits * mix(0.06, 1.0, step(hash(vec2(seed, floor(UV2.x * 10.0 + 0.05))), p992_lit_shop)); }
	else c = behind(UV, d, vec3(UV2, cu.z), side, UV2.x - side, mid, T, seed + floor(COLOR.a * 61.0 + 0.002) * 997.0, kind, kind >= 4.0 ? p992_lit_office : p992_lit_home, length(fwidth(UV)) * 0.7, 0.0, glow);
	bool tower = kind >= 4.0;
	if (tower) { float g = floor(fract(kind) * 10.0 + 0.5); vec3 coat = g < 0.5 ? vec3(0.55, 0.78, 0.80) : g < 1.5 ? vec3(0.52, 0.68, 0.86) : vec3(0.62); c *= coat; glow *= mix(coat, vec3(0.9), 0.6); }
	ALBEDO = c * 0.88;
	EMISSION = kind > 1.5 && kind < 3.5 ? glow : glow * room_nits * mix(0.05, 1.0, evening);
	EMISSION = broken(EMISSION) ? vec3(0.0) : clamp(EMISSION, vec3(0.0), vec3(1500.0));
#if P992_LOD < 2
	vec2 wob = (texture(wave_t, UV / 6.3 + seed * 0.13).rg - 0.5) * (tower ? 0.0107 : 0.0196);   // glass is never flat; a 2 cm warp is gone by 620 m
#else
	vec2 wob = vec2(0.0);
#endif
	wob += (vec2(hash(vec2(seed, 4.4)), hash(vec2(seed, 6.6))) - 0.5) * 0.016;      // no two panes of a front hang exactly alike
	vec3 wn = normalize(n + T * wob.x + vec3(0.0, wob.y, 0.0));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ROUGHNESS = 0.03 + 0.05 * p992_wetness;
	SPECULAR = (tower ? 1.0 : 0.62) * mirror(reflect(v, n), w);
	METALLIC = tower ? 0.25 : 0.0;
}
