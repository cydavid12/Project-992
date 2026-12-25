// Shared surface functions. Every scan is stored with mean linear albedo 0.18, so albedo targets are set per region.
uniform sampler2DArray road_ah : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray road_nra : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray macro_ah : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D wear_tex : hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable;

global uniform vec3 p992_origin; global uniform float p992_wetness; global uniform float p992_rain; global uniform float p992_snow; global uniform float p992_night; global uniform float p992_time;
global uniform float p992_once;       // 1: textures whose share is exactly 0 are not read (same picture); 0: always read, to measure the difference
// The app's globals and the material's own values are both honoured: the larger one counts.
#define WORLD_POS ((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz + p992_origin)
#define WET max(wetness, p992_wetness)
#define PUD max(puddles, smoothstep(.45, 1., p992_wetness))
#define SNOW max(snow, p992_snow)
group_uniforms weather;
uniform float wetness : hint_range(0, 1) = 0.0;      // 0 dry, 0.4 damp and dark, 1 wet film
uniform float puddles : hint_range(0, 1) = 0.0;      // water standing in the low spots; lower it slowly to dry the road
uniform float rain : hint_range(0, 1) = 0.0;         // ripples
uniform float snow : hint_range(0, 1) = 0.0;
uniform float sand : hint_range(0, 1) = 0.0;
uniform vec3 sand_color : source_color = vec3(0.76, 0.66, 0.50);
uniform sampler2D puddle_sim : hint_default_black, filter_linear, repeat_disable; // shared 256 wave field; black until ripple.gd binds it
uniform vec4 puddle_win = vec4(0.0, 0.0, 24.0, 0.0);                              // world x, z, metres across, 1 while the field is live
group_uniforms;

float h11(float p) { p = fract(p * .1031); p *= p + 33.33; p *= p + p; return fract(p); }
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 h22(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
	return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }

struct Scan { vec3 c; float h; vec2 n; float r; float ao; };
// Two offset copies picked by slow noise: no visible tiling, two taps per map. One slot holds the even bands, the other the odd ones, so a slot only moves
// where it carries no weight. That allows plain texture(): with textureGrad the software renderer drops the anisotropic filter and washes the stones out.
Scan scan(sampler2DArray ah, sampler2DArray nra, float layer, vec2 uv, float pick) {
	float k = pick * 8., i = floor(k), f = fract(k), e = 2. * floor((i + 1.) * .5), o = 2. * floor(i * .5) + 1.; if (o < i + .5 && e > i) f = 1. - f;
	vec3 ua = vec3(uv + h22(vec2(e, 7.)), layer), ub = vec3(uv + h22(vec2(o, 7.)), layer);
	float sure = (f - .5) * 3.4 + .5;      // the heights below move this by .35 at most, so beyond -.25 and 1.25 one copy alone is seen: two reads instead of four
	if (p992_once > .5 && (sure <= -.25 || sure >= 1.25)) { vec3 u1 = sure < .5 ? ua : ub; vec4 a1 = texture(ah, u1), n1 = texture(nra, u1); return Scan(a1.rgb / .18, a1.a, n1.rg * 2. - 1., n1.b, n1.a); }
	vec4 a = texture(ah, ua), b = texture(ah, ub);
	f = smoothstep(.1, .9, (f - .5) * 3.4 + .5 + .35 * (b.a - a.a));
	vec4 c = mix(a, b, f), n = mix(texture(nra, ua), texture(nra, ub), f);
	return Scan(c.rgb / .18, c.a, n.rg * 2. - 1., n.b, n.a);
}
Scan blend(Scan a, Scan b, float t) {   // the higher grain shows through first
	t = clamp((t - .5) * 2.2 + .5 + (b.h - a.h) * .8 * (1. - abs(2. * t - 1.)), 0., 1.);
	return Scan(mix(a.c, b.c, t), mix(a.h, b.h, t), mix(a.n, b.n, t), mix(a.r, b.r, t), mix(a.ao, b.ao, t));
}
vec2 ripple(vec2 p, float t) {
	vec2 s = vec2(0.);
	for (int k = 0; k < 2; k++) { vec2 q = p * 5. + float(k) * 17.3, i = floor(q), o = h22(i + float(k) * 3.); vec2 d = fract(q) - .25 - .5 * o;
		float a = fract(t * 1.3 + h21(i)), l = length(d), w = sin((l - a * .5) * 60.) * smoothstep(.12, 0., abs(l - a * .5)) * (1. - a); s += d / max(l, .01) * w; }
	return s;
}
// low: 0 high spot .. 1 lowest point. porous: 1 asphalt, 0 paint or metal.
void weather(inout vec3 alb, inout float rough, inout float spec, inout vec2 n, inout float ao, float h, float low, float porous, vec2 p, float t, float cleared) {
	float film = clamp(WET * 1.25 - .25 * h, 0., 1.);
	alb *= mix(1., mix(.82, .48, porous), film); rough = mix(rough, mix(.34, .42, porous), film);
	float pud = smoothstep(0., .22, PUD * 1.25 - (1. - low) - h * .16) * step(.001, PUD);
	vec2 rip = ripple(p, t) * max(rain, p992_rain) * .22; float brk = 0.;
	// Live field where the window covers this point: three taps, so a drop or a tyre bends the reflection instead of a painted ring.
	if (pud > .001 && puddle_win.w > .5) { vec2 uv = (p - puddle_win.xy) / max(puddle_win.z, 1.); if (uv.x > 0. && uv.y > 0. && uv.x < 1. && uv.y < 1.) {
		vec2 e = vec2(2. / 256., 0.); float h0 = texture(puddle_sim, uv).r, hx = texture(puddle_sim, uv + e).r, hz = texture(puddle_sim, uv + e.yx).r;
		vec2 sn = clamp(vec2(h0 - hx, h0 - hz) * (128. / puddle_win.z), vec2(-.28), vec2(.28)); if (length(sn) > .004) { rip = sn; brk = smoothstep(.03, .22, length(sn)); } } } // two texels, no extra gain: one cell of a 24 m map must not become a mirror facet
	alb *= mix(1., .82, pud); rough = mix(rough, mix(.04, .15, brk), pud); n = mix(n, rip, pud); ao = mix(ao, 1., pud); spec = mix(spec, .3, pud);
	float dn = vnoise(p * .35) * .6 + vnoise(p * 1.7) * .3 + vnoise(p * 9.) * .1;
	float sd = smoothstep(.0, .35, sand * 1.35 - dn - h * .2 - cleared * .45) * step(.001, sand);
	alb = mix(alb, sand_color * (.85 + .3 * vnoise(p * 60.)), sd * .92); rough = mix(rough, .95, sd); n *= 1. - .7 * sd;
	float sw = smoothstep(0., .3, SNOW * 1.6 - dn * .5 - h * .25 - cleared * .95) * step(.001, SNOW);
	vec3 white = mix(vec3(.80, .83, .87), vec3(.42, .41, .39), cleared * .7);
	alb = mix(alb, white * (.93 + .1 * vnoise(p * 23.)), sw); rough = mix(rough, .82, sw); n = mix(n, vec2(vnoise(p * 6.) - .5, vnoise(p * 6. + 9.) - .5) * .35, sw); spec = mix(spec, .35, sw);
}
