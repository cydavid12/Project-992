// Strings of small lamps (core/holiday.gd): wound round trunks and trees, hung along edges, and the light they throw on the pavement. One material for all of them.
// UV2.x says what the corner belongs to: 0 sleeve round a trunk (UV2.y = ring), 1 pool on the ground, 2 string between two points.
// The lamps are worked out in the shader, not built: a point is never drawn smaller than .8 pixel, it gets dimmer instead, and where the points run together their mean takes over. So nothing crawls
// or sparkles under the upscaler. Light in candela and nits like the rest of the city; `level` turns nits into picture values (unshaded: the engine does not expose it, and no lamp is computed here).
shader_type spatial;
render_mode unshaded, blend_premul_alpha, depth_draw_never, cull_back, shadows_disabled, fog_disabled;
#include "res://nature/shaders/nature.gdshaderinc"
uniform vec4 trunk[204];              // 12 rings (x, y, z, radius) for each kind of palm; the last kind is the Christmas tree
uniform vec3 pal[4];                  // colours of the day's set
uniform int order = 0;                // 0 lamps of all colours mixed, 1 in bands up the trunk
uniform float level = 1.0; uniform float on = 0.0; uniform float day = 1.0;      // day: light on the unlit wire, 0..1
uniform float haze = 0.0002;          // 1/m
uniform float cd = 0.16;              // candela of one lamp
uniform vec2 reach = vec2(330.0, 430.0);
varying vec2 at; varying flat vec4 who; varying float turn; varying flat vec3 give;      // at: metres; who: seed, kind, lamps in a turn, wound up to; give: light, wire, foreshortening of a string
varying vec3 n;
const float PITCH = 0.14;
float h1(float x) { return fract(sin(x * 12.9898) * 43758.5453); }
void vertex() {
	vec4 c = INSTANCE_CUSTOM; float kind = UV2.x; vec3 root = MODEL_MATRIX[3].xyz; float d = distance(root, CAMERA_POSITION_WORLD); float sc = length(MODEL_MATRIX[1].xyz);
	float seed = fract(c.y * 7.31 + .13); float lit = clamp((on * 1.25 - seed * .25) * 12.0, 0.0, 1.0);      // they do not all come on in the same second
	give = vec3(lit * exp(-haze * d) * (1.0 - smoothstep(reach.x, reach.y, d)), day * (1.0 - smoothstep(22.0, 40.0, d)), 1.0); vec4 v; n = vec3(0.0, 0.0, 1.0); turn = UV.x;
	float px = 2.0 / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);      // metres of a pixel, 1 m away
	if (kind < 1.5) {
		int k = int(c.x) * 12; vec4 r = trunk[k + int(UV2.y)];
		if (kind < .5) {
			float wide = length(MODEL_MATRIX[0].xyz); float rad = r.w + .018 / wide; vec3 p = r.xyz + vec3(VERTEX.x * rad, 0.0, VERTEX.z * rad); at = vec2(6.2832 * rad * wide, r.y * sc);
			vec3 w = (MODEL_MATRIX * vec4(p, 1.0)).xyz; w += c.x < 15.5 ? n_wind(c.y, w, p.y * sc, 0.0, 0.0, 0.0) : vec3(0.0);
			vec3 axis = (MODEL_MATRIX * vec4(r.xyz, 1.0)).xyz; axis += w - (MODEL_MATRIX * vec4(p, 1.0)).xyz; float slim = rad * wide / max(1.1 * px * d, .001);
			if (slim < 1.0) { w = axis + (w - axis) / slim; give.x *= slim; }      // a far trunk stays two pixels wide and dims
			v = VIEW_MATRIX * vec4(w, 1.0); v.xyz *= 1.0 - (.02 + d * .0015) / max(length(v.xyz), .2); n = (VIEW_MATRIX * vec4(normalize(mat3(MODEL_MATRIX) * vec3(VERTEX.x, 0.0, VERTEX.z)), 0.0)).xyz;
			who = vec4(floor(c.y * 97.0), 0.0, c.x < 15.5 ? 8.37 : 9.37 + 6.0 * sc, c.w);
		} else {      // 3 m round the foot
			vec3 w = (MODEL_MATRIX * vec4(r.xyz, 1.0)).xyz; w.y = root.y; w += vec3(VERTEX.x, 0.035, VERTEX.z) * 3.0; at = VERTEX.xz * 3.0; if (give.x <= .004 || d > 160.0) w = root;
			v = VIEW_MATRIX * vec4(w, 1.0); v.xyz *= 1.0 - .06 / max(length(v.xyz), .2); who = vec4(0.0, 1.0, 0.0, 1.0 - smoothstep(110.0, 160.0, d));
		}
	} else {      // from the origin of the row to the end of its x axis, sagging c.x metres
		vec3 run = MODEL_MATRIX[0].xyz; float len = length(run); float t = UV.x; vec3 w = root + run * t; w.y -= c.x * 4.0 * t * (1.0 - t); vec3 dir = run; dir.y -= c.x * 4.0 * (1.0 - 2.0 * t);
		vec3 a = (VIEW_MATRIX * vec4(w, 1.0)).xyz; vec3 e = normalize((VIEW_MATRIX * vec4(dir, 0.0)).xyz); vec3 s = cross(e, normalize(a)); float f = max(length(s), .08); s /= f; float dist = length(a);
		float wide = max(.075, 3.0 * px * dist); v = vec4(a + s * UV.y * wide, 1.0); v.xyz *= 1.0 - (.03 + dist * .0008) / max(dist, .2); at = vec2(t * len, UV.y * wide); give.z = f; who = vec4(floor(c.y * 97.0), 2.0, max(c.z, .05), c.w); turn = 0.0;
	}
	if (give.x <= .004 && give.y <= .004) v = vec4(0.0, 0.0, -1e-3, 1.0);
	VERTEX = v.xyz; NORMAL = n;
}
const vec3 OLD[4] = { vec3(1.0, .05, .02), vec3(.05, .80, .10), vec3(1.0, .42, .06), vec3(.08, .22, 1.0) };      // the old coloured kind
vec3 hue(float id, float y) { return order == 1 ? pal[int(mod(floor(y / .56), 4.0))] : pal[int(h1(id * 1.7 + 3.1) * 3.999)]; }
void fragment() {
	float pm = -VERTEX.z * 2.0 / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y); vec3 light = vec3(0.0); float dark = 0.0;
	if (who.y > .5 && who.y < 1.5) {
		float r = max(length(at), .3); light = (pal[0] + pal[1] + pal[2] + pal[3]) * .25 * max(1.0 / r - 1.0 / 3.0, 0.0) * 6.0 * cd * give.x * who.w;      // a glowing column over a pavement of 30 % white
	} else {
		float du, dv, cu, cv, id, f, y = at.y;
		if (who.y < .5) {
			if (at.y > who.w) discard;
			f = max(dot(normalize(n), normalize(-VERTEX)), .3); float u = at.y / PITCH - turn, row = floor(u + .5); float s = (row + turn) * who.z; id = floor(s); cu = at.x / who.z * f; cv = PITCH;
			dv = (u - row) * PITCH; dark = 1.0 - smoothstep(.0015, .0015 + max(pm, .002), abs(dv)); dark *= .0035 / max(pm, .0035); du = (fract(s) - .5 + (h1(id + who.x) - .5) * .3) * cu; dv += (h1(id * 1.3 + who.x) - .5) * .035;
		} else {
			f = give.z; float s = at.x / who.z; id = floor(s); cu = who.z * f; cv = 0.0; dv = at.y; dark = 1.0 - smoothstep(.0015, .0015 + max(pm, .002), abs(dv)); dark *= .0035 / max(pm, .0035); du = (fract(s) - .5) * cu; dv += .02;
		}
		float re = max(.010, .8 * pm), d2 = du * du + dv * dv, one = cd * abs(who.w) * (.7 + .6 * h1(id + who.x * 3.0)); if (who.y < .5) one = cd * (.7 + .6 * h1(id + who.x * 3.0));
		float point = exp(-d2 / (re * re)) / (3.1416 * re * re) + .22 * exp(-sqrt(d2) / .022) / (6.2832 * .022 * .022);      // the lamp, and its halo in lens and air
		float q; float mean;
		if (who.y < .5) { q = .025; point += .06 * q / pow(q * q + d2, 1.5); mean = 1.6 / (cu * cv); }      // light on the bark
		else mean = 1.2 / cu * exp(-dv * dv / (re * re)) / (1.7725 * re);
		float apart = smoothstep(1.6, 3.2, (cv > 0.0 ? min(cu, cv) : cu) / re); bool old = who.y > 1.5 && who.w < 0.0; vec3 many = old ? vec3(.55, .37, .29) : (pal[0] + pal[1] + pal[2] + pal[3]) * .25; vec3 mine = old ? OLD[int(mod(id, 4.0))] : hue(id, y);
		light = mix(many * mean * (who.y < .5 ? cd : cd * abs(who.w)), mine * one * point, apart) * give.x; if (order == 1) light = mix(hue(id, y) * mean * cd, hue(id, y) * one * point, apart) * give.x;
		dark = dark * .55 * give.y;
	}
	// The colour is already what is added (premultiplied); ALPHA is only the wire in front of the bark, and stays small: it also tells the upscaler to forget the past.
	ALBEDO = min(light * level, vec3(24.0)); ALPHA = clamp(dark, 0.0, .55); PREMUL_ALPHA_FACTOR = 1.0;
}
