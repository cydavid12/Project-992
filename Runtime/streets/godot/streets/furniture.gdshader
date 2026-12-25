shader_type spatial;
render_mode diffuse_burley;
// One shader for all street furniture. COLOR = sRGB colour, alpha = class/255 (parts.CLS). UV metres (sign: atlas). UV2 = (height, blade index + 1 or 0)
// INSTANCE_CUSTOM: r = signal state (0 red, 0.25 amber, 0.5 green, 0.75 dark), g = seed, b = street name index / 255 (0 = as modelled), a = wear 0..1
#include "surface.gdshaderinc"
uniform sampler2D signs_tex : source_color, filter_linear_mipmap_anisotropic;
uniform vec4 blades[16];
uniform float night : hint_range(0, 1) = 0.0;
uniform vec3 lamp_color : source_color = vec3(1.0, 0.86, 0.68);
uniform float nits = 1.0;                            // 1 with physical light units (the app); about 0.0004 in a scene without them
uniform float lamp_nits = 30000.0; uniform float signal_nits = 14000.0; uniform float screen_nits = 300.0;
varying vec3 lp; varying vec3 ln; varying vec3 wpos; varying flat vec4 cu;
void vertex() { lp = VERTEX; ln = NORMAL; cu = INSTANCE_CUSTOM; wpos = WORLD_POS; }
void fragment() {
	float nt = max(night, p992_night); int k = int(COLOR.a * 255. + .5); vec3 c = pow(COLOR.rgb, vec3(2.2)); float wr = cu.a, up = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz).y; vec2 q = vec2(lp.x + lp.z, lp.y) + cu.g * 37.;
	float n1 = vnoise(q * 3.), n2 = vnoise(q * 19.), n3 = vnoise(q * 90.), streak = vnoise(vec2((lp.x - lp.z) * 26. + cu.g * 9., lp.y * 1.1)); float m = 0., r = .55, s = .5; vec3 em = vec3(0.);
	if (k == 0) { r = .38 + .22 * n1 + .1 * wr; float ch = smoothstep(1.02 - .32 * wr, 1.06 - .32 * wr, .5 * n2 + .3 * n3 + .25 * n1); c = mix(c * (.88 + .2 * n1), mix(vec3(.16, .07, .035), vec3(.10, .10, .11), step(.5, n1)), ch); r = mix(r, .85, ch); }
	else if (k == 1) { m = .55; r = .46 + .2 * n2; c *= .80 + .12 * n2 + .12 * streak; c = mix(c, vec3(.17, .09, .05), smoothstep(.80 - .1 * wr, .98, streak * .75 + n2 * .3) * .45 * wr); }
	else if (k == 2) { r = .42 + .25 * n1; c *= .86 + .2 * n1; }
	else if (k == 3) { r = .88; float g = vnoise(q * 160.); c *= .80 + .22 * n1 + .14 * g; c *= 1. - .16 * smoothstep(.55, .9, streak) * (1. - up); s = .4; }
	else if (k == 4) { r = .78; float g = vnoise(vec2(UV.y * 90., UV.x * 3.) + cu.g * 11.); float g2 = vnoise(vec2(UV.x * 90., UV.y * 2.)); c *= .68 + .5 * mix(g, g2, .5); c = mix(c, vec3(dot(c, vec3(.4))) * 1.25, .35 * wr); }
	else if (k == 5) { r = .08; c *= .5; s = .6; }
	else if (k == 7) { vec2 u = UV; if (UV2.y > .5) { int b = int(cu.b * 255. + .5); b = b > 0 ? (b - 1) % 16 : int(UV2.y + .5) - 1; u = blades[b].xy + UV * blades[b].zw; } c = texture(signs_tex, u).rgb; r = .42; c *= .88 + .1 * n1; c *= 1. - .22 * wr * smoothstep(.5, .85, streak); c = mix(c, vec3(dot(c, vec3(.33))) + .04, .16 * wr); }
	else if (k == 8) { m = .15; r = .52 + .2 * n2; c *= .8 + .4 * n1; c = mix(c, vec3(.13, .06, .03), smoothstep(.72, .95, n2 * .6 + n1 * .45) * wr); }
	else if (k == 9) { r = .85; c *= .8 + .5 * n1; }
	else if (k == 10) { m = .75; r = .36 + .16 * n2; c *= .85 + .15 * streak; }
	else if (k == 11) { r = .97; c *= .5 + n2; }
	else if (k == 6) { int id = int(COLOR.r * 255. + .5); float cell = length(fract(UV * 9.) - .5), st = cu.r; r = .30; s = .3; vec3 on = vec3(0.); vec2 d = UV - .5;
		if (id < 3) { vec3 L = id == 0 ? vec3(1., .03, .01) : id == 1 ? vec3(1., .33, .0) : vec3(.0, .85, .30); bool lit = abs(st - float(id) * .25) < .1; float led = mix(.75, 1.25, smoothstep(.45, .2, cell)); c = L * .045 + .012; on = L * (lit ? signal_nits * mix(1., .04, nt) * led * (1. - .5 * smoothstep(.40, .5, length(d))) : 0.); }
		else if (id == 3 || id == 4) { c = vec3(.012); bool walk = st > .2 && st < .7; } else if (id == 5) { c = vec3(.62, .62, .58) * .6; on = lamp_color * lamp_nits * nt; } else { c = vec3(.03, .05, .045); on = vec3(.45, 1., .77) * screen_nits * (1. - .6 * nt); }
		if (id == 4) { vec2 p = (UV2.x > 0. ? lp.xy : lp.xy); on = vec3(1., .22, .01) * signal_nits * .35 * mix(1., .04, nt) * (st > .4 && st < .6 ? 0. : 1.) * step(length(vec2(fract((UV.x - .5) * 1.) - .5, 0.)), .28); }
		em = on; }
	// settled dirt: foot of everything, rain streaks, dust on top
	float h = UV2.x; if (k != 6) { float foot = smoothstep(.55, .0, h + .25 * n1) * (.35 + .45 * wr); c = mix(c, c * .45 + vec3(.05, .042, .033) * .45, foot); r = mix(r, .9, foot); m *= 1. - foot; float dust = smoothstep(.7, .95, up) * (.18 + .3 * wr); c = mix(c, vec3(.27, .25, .215), dust); r = mix(r, .9, dust); }
	float wet = WET * (k == 6 ? 0. : 1.); r = mix(r, r * .45, wet); c *= 1. - .25 * wet; float sn = smoothstep(.45, .8, up + .2 * n2) * smoothstep(.1, .6, SNOW); c = mix(c, vec3(.82, .85, .9), sn); r = mix(r, .85, sn); m *= 1. - sn;
	em *= nits;
	ALBEDO = c; ROUGHNESS = clamp(r, .05, 1.); METALLIC = m; SPECULAR = s; EMISSION = em * (1. - sn * .3); AO = 1. - .45 * smoothstep(.12, .0, h) * (k == 6 ? 0. : 1.); AO_LIGHT_AFFECT = .5;
}
