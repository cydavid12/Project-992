// Evergreen of the season (core/holiday.gd): swags along porch and balcony edges with a bow at each end, wreaths, small decorated trees. Needles, ribbon and glass balls are worked out here, no texture.
// UV2.x: 0 swag, 1 bow, 2 branches of a tree, 3 pot, 4 star, 5 wreath, 6 bow of the wreath. INSTANCE_CUSTOM: x sag of a swag, or 0 tree / 1 wreath; y seed.
shader_type spatial;
render_mode cull_disabled, shadows_disabled, vertex_lighting;
#include "res://nature/shaders/nature.gdshaderinc"
uniform float on = 0.0; uniform vec3 warm = vec3(1.0, .50, .165); uniform vec3 bow : source_color = vec3(.55, .02, .025);
varying flat float kind; varying flat float seed; varying vec2 at; varying flat float px1;
void vertex() {
	kind = UV2.x; seed = INSTANCE_CUSTOM.y; at = UV; px1 = 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	if (kind < 1.5) {
		float len = length(MODEL_MATRIX[0].xyz), t = VERTEX.x, y = kind < .5 ? VERTEX.y : 0.0; vec3 out3 = MODEL_MATRIX[2].xyz;
		vec3 w = MODEL_MATRIX[3].xyz + MODEL_MATRIX[0].xyz * t; w.y -= INSTANCE_CUSTOM.x * 4.0 * t * (1.0 - t); w += MODEL_MATRIX[1].xyz * (kind < .5 ? VERTEX.y * .125 : VERTEX.y * .20 - .04) + out3 * (kind < .5 ? VERTEX.z * .09 : .11);
		if (kind > .5) w += normalize(MODEL_MATRIX[0].xyz) * VERTEX.z * .17;
		at.x = kind < .5 ? t * len : UV.x; VERTEX = (inverse(MODEL_MATRIX) * vec4(w, 1.0)).xyz; NORMAL = normalize(inverse(mat3(MODEL_MATRIX)) * (kind < .5 ? out3 * VERTEX.z + vec3(0.0, NORMAL.y, 0.0) + out3 * .3 : out3));
	} else if ((INSTANCE_CUSTOM.x < .5) != (kind < 4.5)) VERTEX = vec3(0.0);
}
void fragment() {
	float pm = -VERTEX.z * px1; vec3 c = vec3(.013, .029, .013); float a = 1.0, rough = .75, glow = .0; vec3 self = vec3(0.0); float fine = 1.0 - smoothstep(.006, .03, pm);
	if (kind < .5 || kind > 4.5 && kind < 5.5) {
		float s = at.x * (kind < .5 ? 1.0 : 1.55), y = abs(at.y); float bush = n_noise(vec2(s * 9.0 + seed * 40.0, at.y * 1.3 + 7.0)), needle = mix(.5, n_noise(vec2(s * 85.0 + at.y * 22.0, at.y * 5.0 + seed)), fine);
		a = step(y, .62 + .22 * bush + .34 * (needle - .5)); c *= .55 + 1.1 * needle * (1.15 - .6 * y) + .5 * bush; glow = 1.0;
		if (kind > 4.5) { vec2 q = vec2((fract(at.x * 16.0) - .5) * .126, (at.y + .35 * sin(floor(at.x * 16.0) * 2.4)) * .115); float re = max(.009, .8 * pm); self = warm * 420.0 * on * exp(-dot(q, q) / (re * re)) * (.000081 / (re * re)); }      // sixteen lamps in the wreath
	} else if (kind < 1.5 || kind > 5.5) {      // two loops, a knot, two tails
		vec2 q = vec2(abs(at.x), at.y); float loop = length((q - vec2(.52, .30 + .12 * q.x)) / vec2(.46, .34)); float tail = max(abs(q.x - .22 - .30 * (-q.y)) - .13, max(q.y - .1, -q.y - .95 + .3 * abs(q.x - .5)));
		a = min(loop < 1.0 || tail < 0.0 || length(q - vec2(0.0, .22)) < .17 ? 1.0 : 0.0, 1.0); c = bow * (.55 + .65 * smoothstep(.2, 1.0, loop) + .15 * sin(q.x * 22.0)); rough = .42; glow = .35;
	} else if (kind < 2.5) {      // at: round the tier, down the tier
		float u = at.x * 26.0 + seed * 9.0; float branch = abs(fract(u) - .5) * 2.0; float needle = mix(.5, n_noise(vec2(at.x * 210.0, at.y * 16.0 + seed)), fine);
		a = step(at.y, .97 - .20 * branch * branch - .16 * (needle - .5)); c *= .35 + .75 * at.y + .9 * (needle - .3) * at.y; glow = 1.2 * at.y;
		vec2 g = vec2(at.x * 13.0 + floor(seed * 7.0) * .5, at.y); float id = floor(g.x), pick = fract(sin(id * 41.3 + seed * 91.0 + floor(UV2.y * 7.0 + .5) * 17.0) * 4375.5); vec2 b = vec2(fract(g.x) - .5, (g.y - .72) * 2.3);
		if (pick > .45 && length(b) < .20) { c = pick > .75 ? vec3(.50, .30, .055) : vec3(.42, .015, .02); rough = .12; a = 1.0; glow = .6; }
	} else if (kind < 3.5) { c = vec3(.10, .055, .03) * (.7 + .5 * step(.5, fract(at.x * 16.0))); }
	else { vec2 q = at; float r = length(q), k = abs(fract(atan(q.y, q.x) / 6.2832 * 5.0 + .25) - .5) * 2.0; a = step(r, mix(.95, .40, k)); c = vec3(.60, .40, .10); self = vec3(1.0, .72, .36) * 60.0 * on; }
	ALBEDO = c; ROUGHNESS = rough; SPECULAR = .35; METALLIC = 0.0; EMISSION = self + warm * c * glow * 16.0 * on;      // the light of its own lamps
	ALPHA = a; ALPHA_SCISSOR_THRESHOLD = .5;
}
