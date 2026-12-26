// Shared surface functions. Every scan is stored with mean linear albedo 0.18, so albedo targets are set per region.
uniform sampler2DArray road_ah : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray road_nra : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray macro_ah : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D wear_tex : hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable;

global uniform vec3 p992_origin; global uniform float p992_wetness; global uniform float p992_rain; global uniform float p992_snow; global uniform float p992_night; global uniform float p992_time;
global uniform float p992_once;       // 1: textures whose share is exactly 0 are not read (same picture); 0: always read, to measure the difference
global uniform sampler2D p992_puddle; global uniform vec4 p992_puddle_win;       // waves behind tyres (ripple.gd): height; world x, z of the corner, metres across, 1 while it runs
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
group_uniforms;

float h11(float p) { p = fract(p * .1031); p *= p + 33.33; p *= p + p; return fract(p); }
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 h22(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
	return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }

struct Scan { vec3 c; float h; vec2 n; float r; float ao; };
// Two offset copies picked by slow noise: no visible tiling, two taps per map. One slot holds the even bands, the other the odd ones, so a slot only moves
// where it carries no weight. That allows plain texture(): with textureGrad the software renderer drops the anisotropic filter and washes the stones out.
// True when all four pixels of the quad agree: a texture() in a branch that cuts through a quad takes its mip level from pixels that never ran it.
bool quad_all(bool b) { float v = b ? 1. : 0.; v = step(.5, v - fwidthFine(v)); return v - fwidthFine(v) > .5; }
Scan scan(sampler2DArray ah, sampler2DArray nra, float layer, vec2 uv, float pick) {
	float k = pick * 8., i = floor(k), f = fract(k), e = 2. * floor((i + 1.) * .5), o = 2. * floor(i * .5) + 1.; if (o < i + .5 && e > i) f = 1. - f;
	vec3 ua = vec3(uv + h22(vec2(e, 7.)), layer), ub = vec3(uv + h22(vec2(o, 7.)), layer);
	float sure = (f - .5) * 3.4 + .5;      // the heights below move this by .35 at most, so beyond -.25 and 1.25 one copy alone is seen: two reads instead of four
	if (quad_all(p992_once > .5 && (sure <= -.25 || sure >= 1.25))) { vec3 u1 = sure < .5 ? ua : ub; vec4 a1 = texture(ah, u1), n1 = texture(nra, u1); return Scan(a1.rgb / .18, a1.a, n1.rg * 2. - 1., n1.b, n1.a); }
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
// low: 0 high spot .. 1 lowest point. porous: 1 asphalt, 0 paint or metal. wet, pud: water film and standing water here. What the weather does not ask for is not computed.
void weather_at(inout vec3 alb, inout float rough, inout float spec, inout vec2 n, inout float ao, float h, float low, float porous, vec2 p, float t, float cleared, float wet, float pd) {
	float px = max(length(dFdx(p)), length(dFdy(p)));      // out here: inside a branch a derivative may come from a pixel that never ran it
	if (wet > 0.) { float film = clamp(wet * 1.25 - .25 * h, 0., 1.), damp = clamp(wet * 2.4 - .30 * h, 0., 1.); alb *= mix(1., mix(.82, .46, porous), damp);      // first the pores fill and it darkens, then a film closes over the stones and shines
		// The film fills the pits between the stones: what mirrors is water, nearly level, and only the tops of the stones still stir it (some 3 degrees). That small stir is what draws a lamp out into a long
		// upright streak; the full relief of the dry stones (11 degrees at night) threw the light of lamps, tail lamps and neon anywhere, and the street looked dry however wet it was.
		rough = mix(rough, mix(.14, .27, h), film); n *= 1. - .72 * film; }
	if (pd > 0.) { float pud = smoothstep(0., .22, pd * 1.25 - (1. - low) - h * .16);
		float fall_ = max(rain, p992_rain), near = smoothstep(.035, .008, px);      // a ring is 2 cm from crest to crest: finer than the picture it glittered as white dots, so far off it is only a rougher mirror
		vec2 rip = vec2(0.); if (pud > .001) { if (fall_ * near > 0.) rip = ripple(p, t) * fall_ * .22 * near;      // no standing water: no rings, no read
			if (p992_puddle_win.w > .5) { vec2 uv = (p - p992_puddle_win.xy) / p992_puddle_win.z; if (all(greaterThan(uv, vec2(.01))) && all(lessThan(uv, vec2(.99)))) {
				const vec2 e = vec2(1. / 256., 0.); float h0 = textureLod(p992_puddle, uv, 0.).r, hx = textureLod(p992_puddle, uv + e, 0.).r, hz = textureLod(p992_puddle, uv + e.yx, 0.).r;
				rip += clamp(vec2(h0 - hx, h0 - hz) * (256. / p992_puddle_win.z), vec2(-.3), vec2(.3)); pud *= smoothstep(-.013, -.004, h0); } } }      // three reads; under the tread the road is bare for a moment
		alb *= mix(1., .82, pud); rough = mix(rough, .045 + .085 * fall_ * (1. - near), pud); n = mix(n, rip, pud); ao = mix(ao, 1., pud); spec = mix(spec, .3, pud); }
	if (sand <= 0. && SNOW <= 0.) return;
	float dn = vnoise(p * .35) * .6 + vnoise(p * 1.7) * .3 + vnoise(p * 9.) * .1;
	if (sand > 0.) { float sd = smoothstep(.0, .35, sand * 1.35 - dn - h * .2 - cleared * .45); alb = mix(alb, sand_color * (.85 + .3 * vnoise(p * 60.)), sd * .92); rough = mix(rough, .95, sd); n *= 1. - .7 * sd; }
	if (SNOW > 0.) { float sw = smoothstep(0., .3, SNOW * 1.6 - dn * .5 - h * .25 - cleared * .95); vec3 white = mix(vec3(.80, .83, .87), vec3(.42, .41, .39), cleared * .7);
		alb = mix(alb, white * (.93 + .1 * vnoise(p * 23.)), sw); rough = mix(rough, .82, sw); n = mix(n, vec2(vnoise(p * 6.) - .5, vnoise(p * 6. + 9.) - .5) * .35, sw); spec = mix(spec, .35, sw); }
}
void weather(inout vec3 alb, inout float rough, inout float spec, inout vec2 n, inout float ao, float h, float low, float porous, vec2 p, float t, float cleared) { weather_at(alb, rough, spec, n, ao, h, low, porous, p, t, cleared, WET, PUD); }
