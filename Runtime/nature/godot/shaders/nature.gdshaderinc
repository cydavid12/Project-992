// Shared by every nature shader. Uses the app's globals (Runtime/app/API.md). nature_lod is created by Nature.globals().
global uniform vec2 p992_wind;        // m/s, the way the air moves
global uniform float p992_time;       // seconds
global uniform vec2 p992_drift;       // how far the gusts have blown, metres. Not wind * time: every small change of the wind was multiplied by hours, and the gusts raced over the crowns
global uniform vec3 p992_origin;      // world position of the moving origin
global uniform float p992_snow;       // lying snow 0..1
global uniform float p992_wetness;    // 0..1
global uniform float nature_lod;      // distance factor: > 1 keeps detail farther out
global uniform float nature_reach;    // the same for grass; NatureCover moves it slowly when the preset changes
global uniform float p992_plain;      // metres beyond which a leaf card does without its second texture
const float N_GUST = .5;

float n_hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float n_noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(n_hash(i), n_hash(i + vec2(1, 0)), f.x), mix(n_hash(i + vec2(0, 1)), n_hash(i + vec2(1, 1)), f.x), f.y); }
// Wind is worked out at every corner of every leaf in up to four passes a picture, so its noise has its own hash: one for all four corners of a square (after FAST_32 by Brian Sharpe), a third of the work.
float n_quick(vec2 p) { vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f); vec4 q = vec4(i, i + 1.); q = q - floor(q / 71.) * 71. + vec4(26., 161., 26., 161.); q *= q; vec4 h = fract(q.xzxz * q.yyww * (1. / 951.135664)); h.xy = mix(h.xz, h.yw, f.x); return mix(h.x, h.y, f.y); }
float n_gust(vec2 xz) { vec2 q = mod(xz + p992_origin.xz, 4096.) - p992_drift; return .055 + .53 * n_quick(q / 23.) + .36 * n_quick(q / 8.3 + 17.); }
// A step in the world as a step in the model. The columns of a model matrix stand at right angles (turned and scaled, never sheared), so three products do what inverse() did.
vec3 n_local(vec3 o, mat4 m) { return vec3(dot(m[0].xyz, o) / dot(m[0].xyz, m[0].xyz), dot(m[1].xyz, o) / dot(m[1].xyz, m[1].xyz), dot(m[2].xyz, o) / dot(m[2].xyz, m[2].xyz)); }

// World-space offset for a vertex. own: 0..1 per plant, the same for its whole life (a hash of the place would jump when the app's origin moves); sway: metres at a 6 m/s wind, phase 0..1 per branch, flutter: metres at the leaf tip
vec3 n_wind(float own, vec3 wpos, float height, float sway, float phase, float flutter) {
	float v = length(p992_wind), s = v / 6.; float g = mix(1. - N_GUST, 1. + N_GUST, n_gust(wpos.xz)); vec2 d = p992_wind / max(v, .01); float t = p992_time;
	float f0 = 2.6 / sqrt(1. + .22 * height);                      // tall trees swing slowly
	float bend = height * height * .00055 * s * s * g * g * (1. + .45 * sin(t * f0 + own * 6.28)); 
	vec2 side = vec2(-d.y, d.x); vec2 o = d * (bend + sway * s * (g * .75 + .55 * sin(t * f0 * 1.9 + phase * 6.28))) + side * sway * s * .45 * sin(t * f0 * 1.45 + phase * 11.);
	float fl = flutter * min(s, 1.8) * g; vec3 sway3 = vec3(o.x, -length(o) * .18 - sway * s * .12 * sin(t * f0 * 1.9 + phase * 6.28), o.y); if (fl <= 0.) return sway3; vec3 w = vec3(sin(t * 7.3 + phase * 40. + wpos.x * 3.), cos(t * 9.1 + phase * 31. + wpos.y * 4.), sin(t * 8.2 + phase * 23. + wpos.z * 3.));
	return sway3 + w * fl;
}
// Change of level: near a limit BOTH levels are drawn and one of them is always whole, so a plant is never see-through. Coming in: .90 to .95 of the limit; only then the other level goes out: .95 to 1 (IN_A, IN_B, OUT_B in nature_field.gd). At 30 m and 15 m/s that is three pictures each way; the old .025 was one, a pop.
// range: x = near limit, y = far limit (metres), q = the field's own distance factor (0: the global nature_lod), least = smallest limits in metres whatever q says. Returns 0 hidden .. 1 whole; negative sign = going out
// gone: hidden, and N_STEP metres away from being seen. Only then may the corners be drawn together in one point. The engine works vertex() out a second time with the last picture's camera, to know where everything came from:
// a plant whose last place was that one point seems to have shot out of its own foot. The motion blur smeared the crown over the street and the upscaler fetched its past from the pavement: one flash at every change of level.
const float N_STEP = 2.;
float n_fade(vec3 root, vec3 cam, vec2 range, float q, vec2 least, out bool gone) {
	float d = distance(root, cam); vec2 r = max(range * (q > 0. ? q : nature_lod), least); float a = range.x <= 0. ? 1. : smoothstep(r.x * .90, r.x * .95, d), b = range.y <= 0. ? 1. : 1. - smoothstep(r.y * .95, r.y, d);
	gone = range.x > 0. && d < r.x * .90 - N_STEP || range.y > 0. && d > r.y + N_STEP; return b < 1. ? -b : a;
}
// A plant without a next level sinks into the ground over the last fifth of its range instead of being thinned out
float n_sink(vec3 root, vec3 cam, float far, float q) { return 1. - smoothstep(.8, 1., distance(root, cam) / (far * (q > 0. ? q : nature_lod))); }
float n_dither(vec2 frag) { return fract(52.9829189 * fract(dot(floor(frag), vec2(.06711056, .00583715)))); }
bool n_hidden(float fade, vec2 frag) { float t = n_dither(frag); return fade < 0. ? t > -fade : t < 1. - fade; }
// Lawns in a hot, salty town are olive and dull, not green paint. Ground and blades take the same step, everything that is not green stays as it is
vec3 n_turf(vec3 c) { float l = dot(c, vec3(.30, .59, .11)); return mix(c, mix(vec3(l), c, .82) * vec3(.97, .80, .60), clamp((c.g - c.r) / max(c.g, .001) * 4., 0., 1.)); }
// Where a lawn is worn through (0 healthy .. 1 bare). Ground and blades call the same function, so no grass stands on bare soil. edge = metres to the nearest hard edge
float n_bare(vec2 w, float edge) { float a = n_noise(w / 5.3) * .55 + n_noise(w / 1.7 + 9.) * .30 + n_noise(w / .43 + 3.) * .15; return smoothstep(.60, .74, a + .22 * exp(-edge / .22) + .06 * exp(-edge / 1.2)); }
float n_dry(vec2 w) { return smoothstep(.35, .75, n_noise(w / 13. + 40.) * .55 + n_noise(w / 3.1 + 21.) * .3 + n_noise(w / .8) * .15); }

// ---- edges without steps. No noise per pixel: FSR 2 turns it into a fixed screen-door pattern. The camera's jitter smooths a hard edge, and geometry that is wide enough stays whole.
// Blades narrower than BLADE_PX (full width) break into dots, so far blades grow along the line of sight's cross direction, at most to 1.8 x their own full width. Nearer blades stay as they are, also edge-on.
// side: CUSTOM0, xyz = direction of growing UV.x (model), w = sqrt(half width / .25 m); u = UV.x. Returns the offset in world space.
const float BLADE_PX = .75;
vec3 n_widen(vec4 side, float u, vec3 wpos, vec3 nrm, mat4 model, vec3 eye, float px_per_m) {
	float hw = side.w * side.w * .25 * length(model[1].xyz); if (hw <= 0. || dot(side.xyz, side.xyz) < .1) return vec3(0.);
	vec3 v = eye - wpos; float d = max(length(v), .05), px = px_per_m / d, far = 1. - smoothstep(.25, .5, hw * px); if (far <= 0.) return vec3(0.);
	vec3 s = normalize(mat3(model) * side.xyz), across = cross(cross(s, normalize(nrm)), v / d); float l = length(across); if (l < .001) return vec3(0.); across *= sign(dot(across, s) + 1e-6) / l;
	float real = hw * abs(dot(s, across)) * px, drawn = mix(real, max(real, min(BLADE_PX * .5, hw * px * 1.8)), far); return across * (drawn - real) / px * (u - .5) * 2.;
}
