#include common
render_mode diffuse_burley;
uniform float room_nits = 36.0;   // lit homes and offices
uniform float shop_nits = 130.0;
varying flat vec4 cu;
varying vec3 w;
varying flat vec3 who;   // bay, floor, wall: the far level (facade.gdshader) counts the same, so a window keeps its light when the level changes
#include roomfn
void vertex() { cu = CUSTOM0; w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin;
	if (cu.w >= 1.0) { float i = cu.w - 1.0; who = vec3(mod(i, 128.0), mod(floor(i / 128.0), 64.0), floor(i / 8192.0)); }
	else {               // packs older than 25 December: worked out from where the pane is
		vec3 n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); float along = dot(w.xz, vec2(n.z, -n.x)) - UV.x;
		who = vec3(mod(floor(along / max(UV2.x - 1.3, 0.8)), 128.0), mod(floor((w.y - UV.y) / (UV2.y + 0.3)), 64.0), mod(floor(dot(w.xz, n.xz) * 0.2 + n.x * 7.0), 2000.0));
	}
}
void fragment() {
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, -dot(v, n));
	float seed = cu.x, kind = cu.y;
	float evening = smoothstep(0.05, 0.6, p992_night);
	float side = kind > 1.5 && kind < 3.5 ? 0.3 : 0.7;
	vec3 glow = vec3(0.0), c = vec3(0.0);
	if (kind > 1.5 && kind < 3.5) { vec3 q = shop_room(UV, d, UV2.x, int(seed + 0.5), length(fwidth(UV))); c = q * 0.36; glow = q * vec3(1.28, 0.69, 0.32) * shop_nits * mix(0.06, 1.0, step(hash(vec2(seed, floor(UV2.x * 10.0))), p992_lit_shop)); }
	else c = behind(UV, d, vec3(UV2, cu.z), side, UV2.x - side, who.xy, who.z, who.z * 13.0 + who.x * 3.0 + who.y * 57.0, kind, kind >= 4.0 ? p992_lit_office : p992_lit_home, length(fwidth(UV)) * 0.7, glow);
	bool tower = kind >= 4.0;
	vec2 wob = (vec2(texture(noise_t, UV / 2.7 + seed * 0.13).r, texture(noise_t, UV / 2.7 + seed * 0.29 + 0.5).r) - 0.5) * (tower ? 0.012 : 0.022);
	vec3 wn = normalize(n + T * wob.x + vec3(0.0, wob.y, 0.0));
	if (tower) { float g = floor(fract(kind) * 10.0 + 0.5); c *= g < 0.5 ? vec3(0.55, 0.78, 0.80) : g < 1.5 ? vec3(0.52, 0.68, 0.86) : vec3(0.62); }
	float sky = mirror(reflect(v, n), w);
	ALBEDO = c + opposite(reflect(v, wn), w, n, sky, d.z, length(fwidth(UV))) * (1.0 - evening);
	EMISSION = kind > 1.5 && kind < 3.5 ? glow : glow * room_nits * mix(0.05, 1.0, evening);
	EMISSION = any(isnan(EMISSION)) ? vec3(0.0) : clamp(EMISSION, vec3(0.0), vec3(1500.0));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ROUGHNESS = 0.03 + 0.05 * p992_wetness;
	SPECULAR = (tower ? 1.0 : 0.62) * sky;
	METALLIC = 0.0;   // coated glass: SPECULAR 1 is 16 percent straight on; as metal the dark room took that away
}
