// Water on everything: res://shaders/wet.gdshaderinc. One call per material; core/wet.gd fills the numbers, Runtime/app/WET.md has the table of costs.
// Dry weather costs one comparison per call. No texture is read here except the shelter map in wet_open (one read, only while something is wet).
global uniform vec4 p992_wet;        // water held, 0..1: x walls, y pavements and bare ground, z roads, w standing in low spots
global uniform vec4 p992_wet_air;    // x, y: where the wind drives the rain (world x, z; length 0 calm .. 1 storm). z: water still running, 1 in rain and gone minutes later. w: leaves and cloth
global uniform sampler2D p992_dry_t : filter_linear, repeat_disable, hint_default_black;     // seen from above: r height of an awning, deck or crown / 32 m, g how much rain it stops
global uniform vec4 p992_dry_at;     // world x, z of the map's corner, 1 / size, 0 = no map

float wet_h1(float p) { p = fract(p * .1031); p *= p + 33.33; p *= p + p; return fract(p); }
float wet_n1(float x) { float i = floor(x), f = x - i; return mix(wet_h1(i), wet_h1(i + 1.), f * f * (3. - 2. * f)); }
// Water in the pores swallows light (Angstrom: light is thrown back into the surface at the water's skin): white hardly changes, middle tones most, and colours deepen by themselves.
// k 1.35 paint or metal, 1.8 painted plaster, 2.3 raw concrete and asphalt.
vec3 wet_dark(vec3 c, float k) { return c / (k - (k - 1.) * min(c, vec3(1.))); }

// 1 open sky .. 0 dry under an awning or a bridge; crowns let rain through once they are full. w: world position, lean: metres to look outward (a wall asks beside itself).
float wet_open(vec3 w, vec2 lean) {
	if (p992_dry_at.w < .5) return 1.;
	vec2 q = (w.xz + lean - p992_wet_air.xy * 1.1 - p992_dry_at.xy) * p992_dry_at.z, e = abs(q - .5);
	if (max(e.x, e.y) > .5) return 1.;
	vec2 m = textureLod(p992_dry_t, q, 0.).rg;
	float under = smoothstep(.25, .6, m.r * 32. - w.y) * m.g * smoothstep(.5, .46, max(e.x, e.y));
	return 1. - under * (m.g < .8 ? 1. - .55 * p992_wet.y : .97);
}

// Dark dots of the first drops, one to three centimetres; 1 = still dry here. Gone in the distance, where they are finer than a pixel.
float wet_dots(vec2 p, float have, float px) {
	float d = 1.;
	for (int k = 0; k < 2; k++) {
		vec2 q = p * (k == 0 ? 11. : 17.) + float(k) * 7.7, i = floor(q); vec3 h = fract(vec3(i.xyx) * vec3(.1031, .1030, .0973)); h += dot(h, h.yzx + 33.33); h = fract((h.xxy + h.yzz) * h.zyx);
		d = min(d, smoothstep(-.06, .06, length(q - i - .3 - .4 * h.xy) - (.10 + .22 * h.z)) + step(have * 3.2, h.z * .7 + h.x * .3)); }
	return mix(d, .5, smoothstep(.012, .04, px));
}

// Anything rain falls ON. have: p992_wet.y (pavement, soil, sand, steps) or .z (road). porous 1 asphalt .85 concrete .2 paint. low 0 high spot .. 1 lowest. h: grain height 0..1.
// Returns x: share of closed film (flatten the normal by it), y: share of standing water (replace the normal by it).
vec2 wet_ground(inout vec3 c, inout float r, inout float spec, float have, float stand, float porous, float low, float h, float open, vec2 p) {
	float px = max(length(dFdx(p)), length(dFdy(p)));
	have *= open; stand *= open;
	if (have + stand <= .0005) return vec2(0.);
	float running = p992_wet_air.z, sag = stand * 1.25 - (1. - low);
	float full = have * 2.1 - .3 * h, damp = full - .8 * (1. - low);                    // drying: high spots first, low ones and joints last
	if (running > .01 && have < .5) full -= .7 * wet_dots(p, have, px) * smoothstep(.5, .2, have);      // beginning: drop by drop, high and low alike
	damp = clamp(max(mix(damp, full, running), smoothstep(-.22, .05, sag) * step(.001, stand) * .9), 0., 1.);      // a dark rim outlives the puddle
	float film = smoothstep(.5, 1., damp) * smoothstep(.25, .8, have), pud = smoothstep(0., .22, sag - h * .16) * step(.001, stand);
	c = mix(c, wet_dark(c, mix(1.35, 2.3, porous)), damp);
	r = mix(mix(r, r * .82, damp), mix(.24, .33, porous), film); spec = mix(spec, .42, film);
	c *= 1. - .18 * pud; r = mix(r, .045, pud); spec = mix(spec, .36, pud);
	return vec2(film, pud);
}

// Upright surfaces. n: world normal. along: metres along the wall. below: metres under the nearest edge that sheds water (wall top, ledge, sill), 3 when unknown.
// foot: metres above the ground, 9 when unknown. k: see wet_dark. The dark front starts at the top, runs down in tongues, and draws back up to the edges when it dries.
void wet_wall(inout vec3 c, inout float r, inout float spec, vec3 n, float along, float below, float foot, float k, float open) {
	float px = fwidth(along);
	if (p992_wet.x + p992_wet.y <= .0005) return;
	float face = clamp(.72 - .8 * dot(n.xz, p992_wet_air.xy), .22, 1.25);                  // the weather side takes more, the lee side less
	float have = p992_wet.x * open * (n.y > 0. ? mix(face, 1.3, n.y) : face * max(1. + 1.4 * n.y, 0.));
	float s = along + below * .03, run = mix(wet_n1(s * 1.3) * .6 + wet_n1(s * 4.7 + 9.) * .4, .5, smoothstep(.08, .4, px));
	float w = have * 2.4 - min(below * .13, .85) * (1. - max(n.y, 0.)) - .75 * (1. - run) * smoothstep(0., .5, below);
	float splash = p992_wet.y * open * smoothstep(.20 + .3 * run, .02, foot);              // drops thrown back up by the pavement
	w = clamp(max(w, splash * 1.3), 0., 1.); w = w * w * (3. - 2. * w);
	c = mix(c, wet_dark(c, k), w);
	float film = w * max(p992_wet_air.z, .25) * smoothstep(.35, .9, have + splash);
	r = mix(r, .30 + .12 * run, film * .85); spec = mix(spec, .45, film);
}

// Leaves and blades: a thin skin of water over wax. Deeper green and bright sky and lamps on every tilted leaf; it drips off within minutes. up: world normal y, any: a number of the leaf 0..1
void wet_leaf(inout vec3 c, inout float r, inout float spec, float up, float any) {
	float w = clamp(p992_wet_air.w * (1.35 - .5 * any) * (.75 + .25 * up), 0., 1.);
	if (w <= .0005) return;
	c = mix(c, wet_dark(c, 1.45), w); r = mix(r, .16 + .16 * any, w); spec = mix(spec, .5, w);
}

// Awnings, umbrellas, flags: soaked in fields from the seams, darker and letting more light through. any: slow noise 0..1. Returns the factor for the light that shines through.
float wet_cloth(inout vec3 c, inout float r, float any) {
	float w = smoothstep(0., .5, p992_wet_air.w * 1.5 - any * .6);
	c = mix(c, wet_dark(c, 1.75), w); r = mix(r, .48, w * .8); return 1. + .25 * w;
}
