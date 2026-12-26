#include common
render_mode diffuse_burley, specular_occlusion_disabled;
// Window panes of Wynwood and Midtown. By day a room behind glass is far darker than the street: the pane shows sky and houses first, and the first metres of the room behind them.
// UV metres from the lower left inner corner, UV2 room size, COLOR.rgb curtain, COLOR.a share of the evening at which the light is on.
// CUSTOM0: x seed (or photographed shop), y kind (1 home, 2 shop, 4 office, 6 gallery), zw metres between the bars that are drawn (far levels), 0 = the bars are geometry.
uniform sampler2D mural_t : source_color, filter_linear_mipmap, repeat_disable;
uniform float room_nits = 16.0;
uniform float shop_nits = 56.0;
varying flat vec4 cu;
varying vec3 w;
varying flat vec3 mid;      // middle of the window, y = floor of the room: see lamps() in roomfn.inc
#include roomfn
void vertex() {
	cu = CUSTOM0; w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin;
	mid = w - normalize(cross(vec3(0.0, 1.0, 0.0), (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz)) * (UV.x - UV2.x * 0.5); mid.y = w.y - UV.y;
}
// White room, poured floor, three pictures with a lamp each. Pictures come from the mural sheet.
vec3 gallery(vec2 p, vec3 d, vec2 R, float seed, float px, out vec3 glow) {
	const float D = 6.5;
	vec3 o = vec3(p, 0.0), q = vec3(d.x, d.y, max(d.z, 0.03));
	vec3 far = vec3(d.x > 0.0 ? R.x : 0.0, d.y > 0.0 ? R.y : 0.0, D);
	vec3 k = (far - o) / (abs(q) + 1e-4) * (step(vec3(0.0), q) * 2.0 - 1.0);
	k = max(k, vec3(0.0));
	float t = min(k.x, min(k.y, k.z));
	vec3 h = o + q * t, c = vec3(0.74, 0.73, 0.70);
	float lamp = 1.0;
	if (t == k.y) { c = q.y < 0.0 ? vec3(0.30, 0.29, 0.28) : vec3(0.10); lamp = q.y < 0.0 ? 0.7 : 0.4; }
	else {
		vec2 a = t == k.z ? h.xy : h.zy;
		float cell = 2.7, i = floor(a.x / cell), s = hash(vec2(i + seed, t == k.z ? 3.0 : 7.0));
		vec2 e = vec2((fract(a.x / cell) - 0.5) * cell, a.y - 1.62), b = vec2(0.55 + 0.45 * s, 0.50 + 0.28 * hash(vec2(s, seed)));
		lamp = 0.45 + 0.8 * exp(-dot(e, e) * 0.55);
		if (abs(e.x) < b.x && abs(e.y) < b.y) {
			vec2 f = e / b * vec2(0.5, -0.5) + 0.5, at = vec2(step(0.5, s) * 0.5 + 0.10 + 0.05 * s, 0.05 + 0.78 * fract(s * 7.31));
			c = textureLod(mural_t, at + f * vec2(0.24, 0.05), clamp(log2(max(px * 420.0, 1.0)), 0.0, 6.0)).rgb;
		} else c *= 1.0 - 0.25 * smoothstep(0.08, 0.0, max(abs(e.x) - b.x, abs(e.y) - b.y)) * step(e.y, 0.0);
	}
	glow = c * lamp * vec3(1.0, 0.86, 0.68);
	return c * (0.05 + 0.30 / (1.0 + h.z * h.z * 0.30));
}
void fragment() {
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, -dot(v, n));
	float seed = cu.x, kind = cu.y, evening = smoothstep(0.05, 0.6, p992_night);
	bool shop = kind > 1.5 && kind < 2.5, art = kind > 5.5;
	float lit = step(COLOR.a, shop || art ? max(p992_lit_shop, 0.0) : kind > 3.5 ? p992_lit_office : p992_lit_home);
	vec3 glow = vec3(0.0), c = vec3(0.0);
	float px = length(fwidth(UV)), nits = room_nits;
	if (shop) { vec3 q = shop_room(UV, d, UV2.x, int(seed + 0.5), px); c = q * 0.20; glow = q * shop_lamp(seed) * mix(0.05, 1.0, lit); nits = shop_nits; }
	else if (art) { c = gallery(UV, d, UV2, seed, px, glow) * 0.75; glow *= mix(0.05, 1.0, lit) * vec3(0.40, 0.25, 0.14); nits = shop_nits; }      // white walls: at the light of a shop they burned out to blank panes
	else c = behind(UV, d, vec3(UV2, kind > 3.5 ? 7.0 : 4.2), 0.4, UV2.x - 0.4, mid, T, seed + floor(COLOR.a * 61.0 + 0.002) * 997.0, kind, kind > 3.5 ? p992_lit_office : p992_lit_home, px * 0.7, 0.0, glow);
	c *= vec3(0.78, 0.86, 0.84);                                      // two panes of slightly green glass
	float bar = 0.0;
	if (cu.z > 0.01) {
		vec2 g = vec2(UV.x - 0.4, UV.y) / vec2(cu.z, max(cu.w, 0.01)), e = abs(fract(g + 0.5) - 0.5) * vec2(cu.z, max(cu.w, 0.01));
		if (cu.w < 0.01) e.y = 9.0;
		float m = min(e.x, e.y), fw = max(length(fwidth(UV)) * 0.7, 1e-4);
		bar = 1.0 - smoothstep(0.027 - fw, 0.027 + fw, m);
	}
	float film = texture(noise_t, UV / 1.9 + seed * 0.07).a;                // dust and wiped streaks, seen against the dark
	ALBEDO = mix(c * 0.88 + vec3(0.010, 0.010, 0.009) * film, vec3(0.03), bar);
	EMISSION = clamp(glow * nits * (0.04 + 0.96 * evening) * (1.0 - bar), vec3(0.0), vec3(1500.0));
	if (broken(EMISSION)) EMISSION = vec3(0.0);
	float tilt = hash(vec2(floor(w.x * 0.7 + w.z * 0.7), seed)) - 0.5;
	vec2 wob = (vec2(texture(noise_t, UV / 2.7 + seed * 0.13).r, film) - 0.5) * vec2(0.014, 0.008) + vec2(tilt * 0.010, 0.0);
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(n + T * wob.x + vec3(0.0, wob.y, 0.0)), 0.0)).xyz);
	ROUGHNESS = mix(0.008 + 0.05 * film + 0.05 * p992_wetness, 0.5, bar);
	SPECULAR = mix(GLASS * mirror_at(reflect(v, n), w, length(VERTEX)), 0.4, bar);              // both faces of the glass: 8 per cent head on
	METALLIC = 0.0;
}
// Sunlight that passes the pane falls on the floor, not on the back wall: a sunny pane must not light up like a painted board.
void light() {
	float nl = max(dot(NORMAL, LIGHT), 0.0);
	DIFFUSE_LIGHT += nl * ATTENUATION * LIGHT_COLOR / PI * (LIGHT_IS_DIRECTIONAL ? 0.16 : 0.4);
	vec3 h = normalize(VIEW + LIGHT);
	float a = max(ROUGHNESS * ROUGHNESS, 0.002), nh = max(dot(NORMAL, h), 0.0), a2 = a * a, q = nh * nh * (a2 - 1.0) + 1.0;
	SPECULAR_LIGHT += min(a2 / (PI * q * q), 400.0) * 0.25 * (0.06 + 0.94 * pow(1.0 - clamp(dot(VIEW, h), 0.0, 1.0), 5.0)) * nl * ATTENUATION * LIGHT_COLOR;
}
