shader_type spatial;
render_mode diffuse_burley;
// One shader for all street furniture. COLOR = sRGB colour, alpha = class/255 (parts.CLS). UV metres (sign: atlas). UV2 = (height, blade index + 1 or 0)
// INSTANCE_CUSTOM: r = signal state (0 red, 0.25 amber, 0.5 green, 0.75 dark), g = seed, b = street names / 255: crossing street + 512 * own street, 511 = no plate (worldgen/wg_names.py; 0 = as modelled), a = wear 0..1
#include "surface.gdshaderinc"
uniform sampler2D signs_tex : source_color, filter_linear_mipmap_anisotropic;
uniform vec4 blades[16];
uniform sampler2D names_tex : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;    // the real street names of the place, 8 in a row: distance to the edge of the letters
uniform float name_rows = 0.0;                       // 0: no such picture, the invented names of signs_tex stay
// Number of the name on this plate. Posts at a stop sign carry two streets: the upper pair of plates (modelled as 3, 6, 7) is the own one.
int street_name(float code, float plate) { int n = int(code * 255. + .5), own = n / 512, k = int(plate + .5) - 1; return own > 0 && (k == 3 || k == 6 || k == 7) ? own : n - own * 512; }
uniform float night : hint_range(0, 1) = 0.0;
uniform vec3 lamp_color : source_color = vec3(1.0, 0.86, 0.68);
uniform float nits = 1.0;                            // 1 with physical light units (the app); about 0.0004 in a scene without them
uniform float lamp_nits = 30000.0; uniform float signal_nits = 14000.0; uniform float screen_nits = 300.0;
// Walk signal symbols, p -1..1, y up: distance to a raised hand and to a walking man.
float cap(vec2 p, vec2 a, vec2 b, float r) { vec2 q = p - a, d = b - a; return length(q - d * clamp(dot(q, d) / dot(d, d), 0., 1.)) - r; }
float hand(vec2 p) { float d = cap(p, vec2(0., -.55), vec2(0., -.25), .30); for (int i = 0; i < 4; i++) { float x = -.27 + .18 * float(i); d = min(d, cap(p, vec2(x, -.15), vec2(x * 1.15, i == 0 ? .42 : i == 3 ? .50 : .68), .078)); } return min(d, cap(p, vec2(.24, -.45), vec2(.52, .05), .085)); }
float man(vec2 p) { float d = length(p - vec2(.06, .72)) - .14; d = min(d, cap(p, vec2(.04, .40), vec2(0., -.05), .13)); d = min(min(d, cap(p, vec2(.0, -.1), vec2(.24, -.45), .08)), cap(p, vec2(.24, -.45), vec2(.26, -.85), .07)); d = min(min(d, cap(p, vec2(-.02, -.1), vec2(-.20, -.50), .08)), cap(p, vec2(-.20, -.50), vec2(-.42, -.82), .07)); d = min(min(d, cap(p, vec2(.08, .42), vec2(.36, .12), .06)), cap(p, vec2(.0, .42), vec2(-.32, .10), .06)); return d; }
varying vec3 lp; varying vec3 ln; varying vec3 wpos; varying flat vec4 cu;
void vertex() { if (name_rows > 0. && UV2.y > .5 && street_name(INSTANCE_CUSTOM.b, UV2.y) == 511) VERTEX = vec3(0.); lp = VERTEX; ln = NORMAL; cu = INSTANCE_CUSTOM; wpos = WORLD_POS; }
void fragment() {
	vec2 uv_x = dFdx(UV), uv_y = dFdy(UV);       // out here, not in a branch: Metal
	float nt = max(night, p992_night); int k = int(COLOR.a * 255. + .5); vec3 c = pow(COLOR.rgb, vec3(2.2)); float wr = cu.a, up = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz).y; vec2 q = vec2(lp.x + lp.z, lp.y) + cu.g * 37.;
	// each noise only for the classes that use it
	float n2 = vnoise(q * 19.); float n1 = 0.; if (k != 6) n1 = vnoise(q * 3.); float n3 = 0.; if (k == 0) n3 = vnoise(q * 90.); float streak = 0.; if (k == 1 || k == 3 || k == 7 || k == 10) streak = vnoise(vec2((lp.x - lp.z) * 26. + cu.g * 9., lp.y * 1.1)); float m = 0., r = .55, s = .5; vec3 em = vec3(0.);
	if (k == 0) { r = .38 + .22 * n1 + .1 * wr; float ch = smoothstep(1.02 - .32 * wr, 1.06 - .32 * wr, .5 * n2 + .3 * n3 + .25 * n1); c = mix(c * (.88 + .2 * n1), mix(vec3(.16, .07, .035), vec3(.10, .10, .11), step(.5, n1)), ch); r = mix(r, .85, ch); }
	else if (k == 1) { m = .55; r = .46 + .2 * n2; c *= .80 + .12 * n2 + .12 * streak; c = mix(c, vec3(.17, .09, .05), smoothstep(.80 - .1 * wr, .98, streak * .75 + n2 * .3) * .45 * wr); }
	else if (k == 2) { r = .42 + .25 * n1; c *= .86 + .2 * n1; }
	else if (k == 3) { r = .88; float g = vnoise(q * 160.); c *= .80 + .22 * n1 + .14 * g; c *= 1. - .16 * smoothstep(.55, .9, streak) * (1. - up); s = .4; }
	else if (k == 4) { r = .78; float g = vnoise(vec2(UV.y * 90., UV.x * 3.) + cu.g * 11.); float g2 = vnoise(vec2(UV.x * 90., UV.y * 2.)); c *= .68 + .5 * mix(g, g2, .5); c = mix(c, vec3(dot(c, vec3(.4))) * 1.25, .35 * wr); }
	else if (k == 5) { r = .08; c *= .5; s = .6; }
	else if (k == 7 && UV2.y > .5 && name_rows > 0. && cu.b > 0.) { int b = street_name(cu.b, UV2.y) - 1; vec2 cells = vec2(8., name_rows); float d = textureGrad(names_tex, (vec2(float(b % 8), float(b / 8)) + UV) / cells, uv_x / cells, uv_y / cells).r, w = max(.055 * max(length(uv_x * vec2(256., 64.)), length(uv_y * vec2(256., 64.))), .015); vec2 e = min(UV, 1. - UV) * vec2(4., 1.);      // green sheet, white letters and a white line round it, as on a mast in Miami
		float ink = max(smoothstep(.5 - w, .5 + w, d), smoothstep(.02, .03, min(e.x, e.y)) * smoothstep(.06, .05, min(e.x, e.y))); c = mix(vec3(.002, .144, .065), vec3(.84, .84, .79), ink); r = .42; c *= .88 + .1 * n1; c *= 1. - .22 * wr * smoothstep(.5, .85, streak); c = mix(c, vec3(dot(c, vec3(.33))) + .04, .16 * wr); }
	else if (k == 7) { vec2 u = UV; if (UV2.y > .5) { int b = int(cu.b * 255. + .5); b = b > 0 ? (b - 1) % 16 : int(UV2.y + .5) - 1; u = blades[b].xy + UV * blades[b].zw; } c = texture(signs_tex, u).rgb; r = .42; c *= .88 + .1 * n1; c *= 1. - .22 * wr * smoothstep(.5, .85, streak); c = mix(c, vec3(dot(c, vec3(.33))) + .04, .16 * wr); }
	else if (k == 8) { m = .15; r = .52 + .2 * n2; c *= .8 + .4 * n1; c = mix(c, vec3(.13, .06, .03), smoothstep(.72, .95, n2 * .6 + n1 * .45) * wr); }
	else if (k == 9) { r = .85; c *= .8 + .5 * n1; }
	else if (k == 10) { m = .75; r = .36 + .16 * n2; c *= .85 + .15 * streak; }
	else if (k == 11) { r = .97; c *= .5 + n2; }
	else if (k == 6) { int id = int(COLOR.r * 255. + .5); float cell = length(fract(UV * 9.) - .5), st = cu.r; r = .30; s = .3; vec3 on = vec3(0.); vec2 d = UV - .5;
		if (id < 3) { vec3 L = id == 0 ? vec3(1., .03, .01) : id == 1 ? vec3(1., .33, .0) : vec3(.0, .85, .30); bool lit = abs(st - float(id) * .25) < .1; float led = mix(.75, 1.25, smoothstep(.45, .2, cell)); c = L * .045 + .012; on = L * (lit ? signal_nits * mix(1., .04, nt) * led * (1. - .5 * smoothstep(.40, .5, length(d))) : 0.); }
		else if (id == 3 || id == 4) { bool walk = st > .4 && st < .6; vec2 p = (UV - .5) / vec2(.09, .08) * vec2(1.125, 1.); float m = walk ? man(p) : hand(p); c = mix(vec3(.018), vec3(.05), smoothstep(.03, -.03, min(man(p), hand(p)))); on = (walk ? vec3(.85, .93, 1.) : vec3(1., .22, .01)) * signal_nits * .35 * mix(1., .04, nt) * smoothstep(.03, -.03, m) * mix(1., 1.35 * smoothstep(.52, .30, length(fract(UV * 150.) - .5)), smoothstep(.006, .002, fwidth(UV.x))); }
		else if (id == 5) { c = vec3(.62, .62, .58) * .6; on = lamp_color * lamp_nits * nt; } else { c = vec3(.03, .05, .045); on = vec3(.45, 1., .77) * screen_nits * (1. - .6 * nt); }
		em = on; }
	float h = UV2.x;
	if (k == 0 || k == 1 || k == 7 || k == 8 || k == 10) { // rust: some posts hardly any, some eaten at the foot, with runs below clamps and bolts; worked out from the noise above, no texture read
		float ill = smoothstep(.38, .85, wr * .75 + .45 * fract(cu.g * 7.31)), eat = k == 7 ? 0. : smoothstep(.0, .22, ill * (.42 + .55 * n1) - h) * smoothstep(.25, .6, n2 + .45 * ill), run = smoothstep(.70, .93, streak + .12 * n3) * ill * (k == 7 ? .55 : .7 * smoothstep(2.6, .2, h)), ru = max(eat * .9, run);
		c = mix(c, mix(vec3(.21, .085, .03), vec3(.075, .036, .022), n3), ru); r = mix(r, .92, ru); m *= 1. - ru; c = mix(c, vec3(.60, .59, .56), .22 * ill * (1. - ru) * smoothstep(.55, .85, n2) * smoothstep(1.4, .1, h) * float(k != 7)); }   // and dried salt spray
	// settled dirt: foot of everything, rain streaks, dust on top
	if (k != 6) { float foot = smoothstep(.55, .0, h + .25 * n1 + .22 * fract(cu.g * 3.7)) * (.25 + .60 * wr); c = mix(c, c * .45 + vec3(.05, .042, .033) * .45, foot); r = mix(r, .9, foot); m *= 1. - foot; float dust = smoothstep(.7, .95, up) * (.18 + .3 * wr); c = mix(c, vec3(.27, .25, .215), dust); r = mix(r, .9, dust); }
	float wet = WET * (k == 6 ? 0. : 1.); r = mix(r, r * .45, wet); c *= 1. - .25 * wet; float sn = smoothstep(.45, .8, up + .2 * n2) * smoothstep(.1, .6, SNOW); c = mix(c, vec3(.82, .85, .9), sn); r = mix(r, .85, sn); m *= 1. - sn;
	em *= nits;
	ALBEDO = c; ROUGHNESS = clamp(r, .05, 1.); METALLIC = m; SPECULAR = s; EMISSION = em * (1. - sn * .3); AO = 1. - .45 * smoothstep(.12, .0, h) * (k == 6 ? 0. : 1.); AO_LIGHT_AFFECT = .5;
}
