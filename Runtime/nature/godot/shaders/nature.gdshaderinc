// Shared by every nature shader. Uses the app's globals (Runtime/app/API.md). nature_lod is created by Nature.globals().
global uniform vec2 p992_wind;        // m/s, the way the air moves
global uniform float p992_time;       // seconds
global uniform vec3 p992_origin;      // world position of the moving origin
global uniform float p992_snow;       // lying snow 0..1
global uniform float p992_wetness;    // 0..1
global uniform float nature_lod;      // distance factor: > 1 keeps detail farther out
const float N_GUST = .5;

float n_hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float n_noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(n_hash(i), n_hash(i + vec2(1, 0)), f.x), mix(n_hash(i + vec2(0, 1)), n_hash(i + vec2(1, 1)), f.x), f.y); }
float n_gust(vec2 xz) { vec2 q = mod(xz + p992_origin.xz, 4096.) - p992_wind * p992_time * .9; return .55 * n_noise(q / 23.) + .30 * n_noise(q / 8.3 + 17.) + .15 * n_noise(q / 3.1 + 5.); }

// World-space offset for a vertex. sway: metres at a 6 m/s wind, phase 0..1 per branch, flutter: metres at the leaf tip
vec3 n_wind(vec3 root, vec3 wpos, float height, float sway, float phase, float flutter) {
	float v = length(p992_wind), s = v / 6.; float g = mix(1. - N_GUST, 1. + N_GUST, n_gust(wpos.xz)); vec2 d = p992_wind / max(v, .01); float t = p992_time;
	float own = n_hash(root.xz); float f0 = 2.6 / sqrt(1. + .22 * height);                      // tall trees swing slowly
	float bend = height * height * .00055 * s * s * g * g * (1. + .45 * sin(t * f0 + own * 6.28)); 
	vec2 side = vec2(-d.y, d.x); vec2 o = d * (bend + sway * s * (g * .75 + .55 * sin(t * f0 * 1.9 + phase * 6.28))) + side * sway * s * .45 * sin(t * f0 * 1.45 + phase * 11.);
	float fl = flutter * min(s, 1.8) * g; vec3 w = vec3(sin(t * 7.3 + phase * 40. + wpos.x * 3.), cos(t * 9.1 + phase * 31. + wpos.y * 4.), sin(t * 8.2 + phase * 23. + wpos.z * 3.));
	return vec3(o.x, -length(o) * .18 - sway * s * .12 * sin(t * f0 * 1.9 + phase * 6.28), o.y) + w * fl;
}
// Cross-fade between levels of detail: x = near limit, y = far limit (metres, before nature_lod). Returns 0 hidden .. 1 solid; negative sign = fading out
float n_fade(vec3 root, vec3 cam, vec2 range) {
	float d = distance(root, cam) / nature_lod; float a = range.x <= 0. ? 1. : smoothstep(range.x * .92, range.x * 1.04, d), b = range.y <= 0. ? 1. : 1. - smoothstep(range.y * .92, range.y * 1.04, d);
	return b < 1. ? -b : a;
}
float n_dither(vec2 frag) { return fract(52.9829189 * fract(dot(floor(frag), vec2(.06711056, .00583715)))); }
bool n_hidden(float fade, vec2 frag) { float t = n_dither(frag); return fade < 0. ? t > -fade : t < 1. - fade; }     // complementary, so two levels never leave a hole
// Where a lawn is worn through (0 healthy .. 1 bare). Ground and blades call the same function, so no grass stands on bare soil. edge = metres to the nearest hard edge
float n_bare(vec2 w, float edge) { float a = n_noise(w / 5.3) * .55 + n_noise(w / 1.7 + 9.) * .30 + n_noise(w / .43 + 3.) * .15; return smoothstep(.60, .74, a + .22 * exp(-edge / .22) + .06 * exp(-edge / 1.2)); }
float n_dry(vec2 w) { return smoothstep(.35, .75, n_noise(w / 13. + 40.) * .55 + n_noise(w / 3.1 + 21.) * .3 + n_noise(w / .8) * .15); }

// ---- edges without steps
// Threshold noise that changes every frame: only for what a temporal filter (FSR 2, MetalFX, TAA) averages
float n_noise_t(vec2 frag, float time) { return n_dither(frag + 5.588238 * float(int(time * 60.) % 64)); }
// Cut-out alpha as cover of this pixel: the texture's edge (.5 at every mip level, textures.py keeps the covered share) becomes exactly one pixel wide
float n_cover(float a, float slope) { return clamp((a - .5) / max(slope, .004) + .5, 0., 1.); }
// Blades thinner than a pixel break into dots. When a blade's full width falls below a pixel it grows across the line of sight to n pixels, and the fragment keeps only the true share of them.
// Nearer blades stay as they are, also when seen edge-on: otherwise near crowns turn to grain. side: CUSTOM0, xyz = direction of growing UV.x (model), w = sqrt(half width / .25 m); u = UV.x.
// Returns the offset in world space, w = (true, drawn) half width in pixels
vec3 n_widen(vec4 side, float u, float n, vec3 wpos, vec3 nrm, mat4 model, vec3 eye, float px_per_m, out vec2 w) {
	float hw = side.w * side.w * .25 * length(model[1].xyz); w = vec2(1.); if (dot(side.xyz, side.xyz) < .1) return vec3(0.);
	if (hw <= 0.) { w = vec2(0.); return vec3(0.); }      // the tip
	vec3 v = eye - wpos; float d = max(length(v), .05), px = px_per_m / d, far = 1. - smoothstep(.25, .5, hw * px); if (far <= 0.) return vec3(0.);
	vec3 s = normalize(mat3(model) * side.xyz), across = cross(cross(s, normalize(nrm)), v / d); float l = length(across); if (l < .001) return vec3(0.); across *= sign(dot(across, s) + 1e-6) / l;
	float real = hw * abs(dot(s, across)) * px, want = mix(real, max(real, n * .5), far); w = vec2(real, want); return across * (want - real) / px * (u - .5) * 2.;
}
float n_share(vec2 w) { return w.y <= 0. ? 1. : clamp(w.x / w.y, .45, 1.); }
