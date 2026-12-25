// Palm trunks wrapped in small lamps on the days of core/calendar.gd. Nothing is added to the scene: no lamp, no mesh, no texture, no pass.
global uniform vec4 p992_festive;        // first colour, share of palms that are wrapped (0: no such day)
global uniform vec4 p992_festive_b;      // second colour
global uniform float p992_night;
const float WRAP_TOP = 4.6;              // metres of trunk within reach of a ladder
vec3 festive_tone(float chance) {        // one tree, one colour
	float k = fract(chance * 57.31 + .17); if (k > p992_festive.a) return vec3(0.);
	k /= p992_festive.a; return k < .45 ? p992_festive.rgb : k < .85 ? p992_festive_b.rgb : vec3(1., .86, .66);
}
// around, up: metres on the bark. Returns lamp light; beyond the distance where single lamps are smaller than a pixel it is their average.
vec3 festive_lamps(vec3 tone, float around, float up, float px) {
	vec2 g = vec2(around / .11, (up + around * .16) / .19); g.x += .5 * mod(floor(g.y), 2.); vec2 q = (fract(g) - .5) * vec2(.11, .19);
	float d = length(q), r = max(.007, px * .55), dot_ = smoothstep(r, r * .35, d) * .007 * .007 / (r * r), halo = .05 * exp(-d * d / .0011), near = 1. - smoothstep(.02, .06, px);
	float edge = smoothstep(.12, .2, up) * (1. - step(WRAP_TOP, up));
	return tone * edge * mix(.55, dot_ * 60. + halo * 6. + .12, near);
}
