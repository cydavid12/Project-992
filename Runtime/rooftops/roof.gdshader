// Everything on the roofs, cranes and cradles: one material, 0 texture reads, opaque. UV: metres on each face, V up from the foot of the part.
// CUSTOM0.xyz: from the part's foot (thin parts: from its axis) to the vertex; |w|: metres at which it has shrunk into the roof, negative = thin. CUSTOM1: paint (sRGB), material.
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
global uniform float p992_night;
global uniform float p992_time;
global uniform float p992_wetness;
global uniform vec2 p992_wind;
uniform float pixel = 0.0006;            // radians of one drawn pixel, set by rooftops.gd
uniform float reach_scale = 1.0;
varying flat vec4 paint;                  // linear colour, material
varying flat float dim;                   // thin parts under one pixel: how much of the pixel they really cover
varying float dist;
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
void vertex() {
	int m = int(CUSTOM1.a * 255. + .5);
	paint = vec4(pow(CUSTOM1.rgb, vec3(2.2)), float(m));
	vec3 off = CUSTOM0.xyz, foot = VERTEX - off;
	dist = distance((MODEL_MATRIX * vec4(foot, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
	float k = 1. - smoothstep(.8, 1., dist / (abs(CUSTOM0.w) * reach_scale));
	dim = 1.;
	if (CUSTOM0.w < 0. && k > 0.) {
		float r = max(length(off), 1e-4), least = pixel * dist * (m == 9 ? 1.6 : .5);
		if (r < least) { dim = r / least; k *= least / r; }
	}
	if (m == 14) {                           // flag: off = (along, up, 0) from the top of the pole
		float w = length(p992_wind), t = p992_time * (1.6 + w * .5) + foot.x, a = off.x, blow = clamp(w / 6., .12, 1.);
		vec2 dir = w > .2 ? p992_wind / w : vec2(1, 0);
		float s = sin(a * 3.1 - t * 3.) * .16 * min(a, 1.) * blow + sin(a * 1.3 - t * 1.7 + off.y) * .2 * min(a, 1.) * blow;
		vec2 hor = dir * a * mix(.3, .97, blow) + vec2(-dir.y, dir.x) * (s + (1. - blow) * .16 * sin(a * 9.));
		off = vec3(hor.x, off.y - a * mix(.75, .1, blow), hor.y);
		NORMAL = normalize(vec3(-dir.y, .15, dir.x) + vec3(dir.x, 0, dir.y) * s * 2.);
	}
	VERTEX = foot + off * k;
}
void fragment() {
	int m = int(paint.a + .5);
	vec3 c = paint.rgb, up = (vec4(0., 1., 0., 0.) * INV_VIEW_MATRIX).xyz;   // world up in view space: transpose of the rotation
	float top = dot(NORMAL, up), px = max(fwidth(UV.x), fwidth(UV.y)), side = 1. - smoothstep(.3, .7, abs(top));
	float n1 = vn(UV * vec2(3.1, .7) + paint.rg * 91.), n2 = vn(UV * .9 + paint.gb * 57.);
	float fine = clamp(1. - px * 9., 0., 1.), mid = clamp(1. - px * 2.2, 0., 1.);
	float rough = .6, metal = 0., ao = 1.;
	vec3 glow = vec3(0.);
	float foot_dirt = side * exp(-max(UV.y, 0.) * 3.5);                                     // splash and shade where a thing meets the roof
	if (m == 0) {                                                                           // sheet metal: folded seams, dull weathered zinc, rust from the joints
		rough = .46 + .2 * n2; metal = .35;
		vec2 s = abs(fract(UV / vec2(1.22, 1.6)) - .5) * vec2(1.22, 1.6);
		float seam = smoothstep(.022 + px, .008, .61 - s.x) * mid;
		c *= .86 + .2 * n2; c *= 1. - .35 * seam;
		float run = smoothstep(.62, .85, n1) * smoothstep(0., .7, n2) * side;
		c = mix(c, vec3(.19, .085, .035), run * .42);
	} else if (m == 1) {                                                                    // louvres: blades catch the sky on top and are dark between
		float v = fract(UV.y / .16), l = smoothstep(0., .5, v) * smoothstep(1., .86, v), f = clamp(1.4 - px * 14., 0., 1.);
		c *= mix(.52, .2 + .85 * l, f * side + (1. - side)); rough = .55; metal = .25;
		c *= 1. - .4 * mid * smoothstep(.05 + px, .02, abs(fract(UV.x / 1.6) - .5) * 1.6);
		c *= .85 + .25 * n2;
	} else if (m == 2 || m == 16) {                                                         // plaster and raw concrete: grey-black algae from the top, grain, board joints
		float grain = vn(UV * 23.);
		rough = .88; c *= .84 + .2 * n2 + .08 * (grain - .5) * fine;
		float run = side * smoothstep(.5, .9, n1) * (.35 + .65 * vn(vec2(UV.x * 1.3, 3.)));
		c = mix(c, c * vec3(.38, .37, .34), run * .55);
		if (m == 16) c *= 1. - .22 * mid * side * smoothstep(.03 + px, .01, abs(fract(UV.y / 1.2) - .5) * 1.2);
	} else if (m == 3) { rough = .85; c *= .7 + .5 * n2; }
	else if (m == 4) {                                                                      // paint on steel: chalky, chipped to primer
		rough = .5 + .2 * n2; c *= .88 + .18 * n2;
		c = mix(c, vec3(.16, .07, .035), smoothstep(.78, .9, vn(UV * 9.)) * .5 * fine);
	} else if (m == 5) { rough = .08; c *= .32; }                                           // rail glass, seen as what it mirrors: a real blend would cost a second pass
	else if (m == 6) {                                                                      // canvas: light comes through
		rough = .95; c *= .9 + .12 * n2; BACKLIGHT = c * .35;
		c *= 1. - .16 * mid * smoothstep(.03, .0, abs(fract(UV.x) - .5) - .47);
	} else if (m == 7) {                                                                    // palm blade: split into leaflets
		float l = fract(UV.x * 9.); if (l > mix(1.1, .72, clamp(1. - px * 6., 0., 1.)) && UV.y < .95 && UV.y > .3) discard;
		c *= .7 + .5 * vn(vec2(UV.x * 9., 0.)); rough = .5; BACKLIGHT = c * .8;
	} else if (m == 8) {                                                                    // coil fins behind a wire guard
		vec2 g = abs(fract(UV * vec2(28., 5.)) - .5); c *= mix(.72, .45 + .8 * smoothstep(.12, .4, g.x), fine) * (1. - .3 * fine * smoothstep(.44, .5, g.y)); rough = .5; metal = .4; c *= .8 + .3 * n2;
	} else if (m == 9) {                                                                    // obstruction light: steady, breathing once in two seconds at the highest points
		float b = .35 + .65 * smoothstep(-.2, .5, sin(p992_time * 3.1416 + paint.b * 40.));
		glow = vec3(1., .055, .02) * p992_night * 420. * b * max(dim * dim, .05); c = vec3(.25, .02, .015); rough = .2;
	} else if (m == 10) { glow = vec3(1., .62, .3) * p992_night * 60. * max(dim, .12); rough = .3; }
	else if (m == 11) { glow = vec3(.9, .95, 1.) * p992_night * 60.; rough = .3; }
	else if (m == 12) {                                                                     // debris net: weave, folds, posts
		float f = clamp(1. - px * 5., 0., 1.);
		c *= .7 + .45 * vn(vec2(UV.x * 1.1, UV.y * .35)); c *= 1. - .3 * f * step(.5, fract(UV.x * 10.)) * step(.5, fract(UV.y * 10.));
		c *= 1. - .45 * mid * smoothstep(.06, .03, abs(fract(UV.x / 2.4) - .5) * 2.4); rough = .9; BACKLIGHT = c * .4;
	} else if (m == 13) {                                                                   // solar cells
		vec2 g = abs(fract(UV * 6.) - .5); c = mix(c, vec3(.2), smoothstep(.46 - px * 6., .5, max(g.x, g.y)) * mid * .5); rough = .12;
	} else if (m == 14) {
		if (c.r > .8 && c.g > .8) {                                                         // the national flag: thirteen stripes, blue field with a hint of its stars
			float st = mod(floor(UV.y * 13.), 2.); c = mix(vec3(.55, .02, .035), vec3(.8), st);
			if (UV.x < .4 && UV.y > .46) { c = vec3(.018, .03, .14); vec2 q = fract(vec2(UV.x / .4 * 6., (UV.y - .46) / .54 * 5.)) - .5; c = mix(c, vec3(.75), smoothstep(.3, .15, length(q)) * clamp(1. - px * 60., 0., 1.)); }
		}
		rough = .9; BACKLIGHT = c * .5; if (!FRONT_FACING) NORMAL = -NORMAL;
	} else { rough = .8; c *= .75 + .4 * vn(UV * vec2(1., 14.)); }
	c *= 1. - .3 * smoothstep(.55, .95, top) * (.5 + .5 * n2);                              // years of dust and gull on what lies flat
	ao -= .45 * foot_dirt + .35 * smoothstep(.4, .9, -top);
	float wet = p992_wetness * smoothstep(-.2, .6, top + side * .5);
	c *= 1. - .35 * wet; rough = mix(rough, .18, wet * (m == 6 || m == 7 || m == 12 ? .2 : .75));
	ALBEDO = c * mix(1., ao, .5); AO = ao; AO_LIGHT_AFFECT = .25; ROUGHNESS = rough; METALLIC = metal; EMISSION = glow;
}
