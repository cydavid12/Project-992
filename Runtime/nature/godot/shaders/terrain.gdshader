shader_type spatial;
render_mode diffuse_burley;
#include "nature.gdshaderinc"
#include "ground.gdshaderinc"
// One quadtree node. Aerial colour gives hue and pattern at every distance; the scans add relief whose size grows with distance (two octaves mixed), so there is no soft or clay-like middle distance.
uniform sampler2D h_t : filter_nearest, repeat_disable; uniform sampler2D n_t : filter_linear, repeat_disable; uniform sampler2D c_t : source_color, filter_linear, repeat_disable; uniform vec2 corner; uniform float size = 128.; uniform float morph_end = 400.; uniform bool leaf = false;
uniform int l_rock; uniform int l_rock2; uniform int l_low; uniform int l_high; uniform int l_scree; uniform int l_snow = 18; uniform float snow_line = 9000.; uniform vec2 snow_wind = vec2(.8, .3); uniform float photo_gain = .8; uniform float strata = .35; uniform vec3 rock_tint : source_color = vec3(.5);
varying vec3 v_w; varying vec2 v_uv;
float hf(ivec2 i) { return texelFetch(h_t, clamp(i, ivec2(0), ivec2(64)), 0).r; }
void vertex() {
	vec2 g = VERTEX.xz; ivec2 i = ivec2(round(g * 64.)); float h = hf(i); vec3 cam = MAIN_CAM_INV_VIEW_MATRIX[3].xyz; vec3 w = MODEL_MATRIX[3].xyz + vec3(g.x * size, h, g.y * size); float d = distance(w, cam); float m = smoothstep(.72, .97, d / morph_end);     // odd vertices slide onto the coarser grid before the level changes
	ivec2 o = ivec2(i.x % 2, i.y % 2); float c = (o.x + o.y == 0) ? h : o.x == 1 && o.y == 0 ? .5 * (hf(i - ivec2(1, 0)) + hf(i + ivec2(1, 0))) : o.x == 0 ? .5 * (hf(i - ivec2(0, 1)) + hf(i + ivec2(0, 1))) : .5 * (hf(i - ivec2(1, 1)) + hf(i + ivec2(1, 1)));
	h = mix(h, c, m); v_w = vec3(g.x * size, h, g.y * size) + vec3(corner.x, 0., corner.y); VERTEX = vec3(g.x * size, h + VERTEX.y * size * .03, g.y * size); v_uv = (g * 128. + 1.) / 130.; NORMAL = vec3(0., 1., 0.);
}
Lay scaled(int l, vec2 uv, float s, float f, float seed) { Lay a = g_layer(l, uv / s, seed); if (f > .02) { Lay b = g_layer(l, uv / (s * 2.), seed + 1.); a = Lay(mix(a.c, b.c, f), mix(a.h, b.h, f), mix(a.n, b.n, f), mix(a.r, b.r, f), mix(a.ao, b.ao, f)); } return a; }
vec3 mean_of(int l) { return textureLod(ground_a, vec3(.5, .5, float(l)), 10.).rgb; }
void fragment() {
	vec4 N = texture(n_t, v_uv), P = texture(c_t, v_uv); vec3 n; n.xz = N.rg * 2. - 1.; n.y = sqrt(max(.02, 1. - dot(n.xz, n.xz))); vec2 w = v_w.xz; float d = length(VERTEX); float ld = max(0., log2(d / 38.)), oct = exp2(floor(ld)), f = smoothstep(.0, 1., fract(ld));
	float jit = n_noise(w / 23.) * .5 + n_noise(w / 6.1 + 7.) * .3 + n_noise(w / 1.4) * .2; float rock = smoothstep(.30, .62, P.a + (jit - .5) * .5); vec3 an = abs(n); float dt = n_dither(FRAGCOORD.xy + 5.588238 * float(int(TIME * 60.) % 64));
	vec2 side = an.x * (.8 + .4 * dt) > an.z ? vec2(w.y, -v_w.y) : vec2(w.x, -v_w.y); side.y += dot(w, vec2(.21, .13)) * strata; float flat_ = smoothstep(.70, .86, n.y + (dt - .5) * .12); vec2 ruv = flat_ > .5 ? w : side;            // beds dip a little instead of lying level
	float fine = n_noise(w / .55) * .5 + n_noise(w / .19 + 3.) * .5; float gr = smoothstep(.0, .075, P.g - max(P.r * 1.02, P.b) + (jit - .5) * .05 + (fine - .5) * .03);                    // the photograph says where plants grow
	bool up_ = v_w.y > snow_line * .72; int lg = up_ ? l_high : l_low; Lay R = scaled(jit > .5 ? l_rock : l_rock2, ruv / 8., oct, f, 0.); Lay S; vec3 mean;
	if (gr > .5 + (dt - .5) * .5) { S = scaled(lg, w / 2.6, oct, f, 3.); mean = mean_of(lg); } else { S = scaled(l_scree, w / 2.6, oct, f, 3.); mean = mean_of(l_scree); }
	float rk = smoothstep(.28, .60, P.a + (jit - .5) * .5 + (fine - .5) * .35 + (R.h - S.h) * .22); Lay L = Lay(mix(S.c, R.c, rk), mix(S.h, R.h, rk), mix(S.n, R.n, rk), mix(S.r, R.r, rk), mix(S.ao, R.ao, rk)); rock = rk; mean = mix(mean, mean_of(l_rock), rk);
	vec3 det = clamp(L.c / max(mean, vec3(.01)), .22, 3.4); vec3 ph = P.rgb * photo_gain; float phl = dot(ph, vec3(.33)); vec3 near_c = L.c * mix(1., clamp(phl / max(dot(mean, vec3(.33)), .02), .5, 1.35), .5) * mix(vec3(1.), ph / max(phl, .02), .35);
	vec3 c = mix(near_c, ph * pow(det, vec3(mix(1., .75, smoothstep(300., 4000., d)))), smoothstep(8., 90., d) * .8); c = mix(c, rock_tint * dot(c, vec3(.33)) / dot(rock_tint, vec3(.33)), .5 * rock); c *= mix(.78, 1.2, n_noise(w / 11. + 50.) * .6 + n_noise(w / 2.9 + 11.) * .4);
	vec3 t = vec3(L.n.x, 0., -L.n.y) * mix(1., .75, smoothstep(200., 3000., d)); vec3 rn = flat_ > .5 ? t : (an.x > an.z ? vec3(0., -t.z, t.x) : vec3(t.x, -t.z, 0.)); vec3 wn = normalize(n + rn * mix(.55, 1.05, rock));
	float sn = clamp((v_w.y - snow_line + (jit - .5) * 260.) / 420., 0., 1.); sn = max(sn, p992_snow); float hold = N.b * 1.15 + dot(normalize(vec3(snow_wind.x, .0, snow_wind.y)), wn) * .30 + (wn.y - .72) * 1.1 - L.h * .22 + (jit - .5) * .5; float s = smoothstep(.98 - sn * 1.25, 1.14 - sn * 1.25, hold) * step(.01, sn);     // lies in hollows and on the lee side, leaves ribs bare
	if (s > .01) { Lay W = scaled(l_snow, w / 3.5, oct, f, 9.); c = mix(c, vec3(.80, .84, .90) * mix(1., W.c.g / .8, .35), s); wn = normalize(mix(wn, normalize(n + vec3(W.n.x, 0., -W.n.y) * .35), s)); }
	ALBEDO = c * mix(1., .66, p992_wetness * (1. - s)); NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.)).xyz); ROUGHNESS = mix(mix(L.r, .75, s), .4, p992_wetness * .6); SPECULAR = .28; AO = N.a * mix(L.ao, 1., .35 + .4 * s); AO_LIGHT_AFFECT = .35;
}
