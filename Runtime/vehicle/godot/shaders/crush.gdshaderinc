// Damage of a traffic car and the sway of its body on its springs. Costs one comparison per point as long as nothing is set.
// Two dents at most: a point on the outline, the way the push went, how deep. Metal gives over a zone longer than the dent, so no surface passes another.
instance uniform vec4 crush_a = vec4(0.0);      // x, z on the outline (m), angle of the push = atan(dx, dz), depth (m)
instance uniform vec4 crush_b = vec4(0.0);
instance uniform vec4 sway = vec4(0.0);         // pitch, roll (rad), heave (m), livery: 1 police
varying float v_crush;                          // metres this point was pushed
varying float v_shock;                          // how hard the glass here was shaken
float ch13(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }
float cnoise(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(ch13(i), ch13(i + vec3(1, 0, 0)), f.x), mix(ch13(i + vec3(0, 1, 0)), ch13(i + vec3(1, 1, 0)), f.x), f.y), mix(mix(ch13(i + vec3(0, 0, 1)), ch13(i + vec3(1, 0, 1)), f.x), mix(ch13(i + vec3(0, 1, 1)), ch13(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
vec3 pushed(vec3 p, vec4 c, inout float much) {
	if (c.w < 0.004) return p;
	vec2 into = vec2(sin(c.z), cos(c.z)), r = p.xz - c.xy; float deep = max(dot(r, into), 0.0), aside = dot(r, vec2(into.y, -into.x)), zone = 0.5 + 1.9 * c.w;
	float k = 1.0 - clamp(deep / zone, 0.0, 1.0); float a = abs(aside) / (0.55 + 0.9 * c.w); float high = smoothstep(1.45, 0.85, p.y) * mix(0.7, 1.0, smoothstep(0.15, 0.42, p.y));
	float go = c.w * k * k * (3.0 - 2.0 * k) * exp(-a * a * a) * high, share = go / c.w; float n = cnoise(p * 4.7 + c.xyx * 3.1), m = cnoise(p * 13.0 + 7.0);
	p.xz += into * go * (0.86 + 0.28 * n) + vec2(into.y, -into.x) * go * 0.5 * (m - 0.5);
	float fold = smoothstep(0.02, 0.3, share) * (1.0 - smoothstep(0.75, 1.0, share));      // the lid buckles where it is neither whole nor flat
	p.y += c.w * (0.42 * fold * smoothstep(0.62, 0.85, p.y) * (0.45 + n) + 0.16 * (m - 0.5) * share); much = max(much, go); return p; }
vec3 bent(vec3 p, inout float much) { return pushed(pushed(p, crush_a, much), crush_b, much); }
vec3 leaning(vec3 p) { float s = sin(sway.x), k = cos(sway.x); p.y -= 0.35; p.yz = vec2(p.y * k - p.z * s, p.y * s + p.z * k); s = sin(sway.y); k = cos(sway.y); p.xy = vec2(p.x * k - p.y * s, p.x * s + p.y * k); p.y += 0.35 + sway.z; return p; }
void damage(inout vec3 p, inout vec3 n, float code, vec2 at) {
	v_crush = 0.0; v_shock = 0.0; int part = int(code * 255.0 + 0.5); bool wheel = part == 1 || part == 2;
	if (crush_a.w > 0.004) {
		float much = 0.0;
		if (wheel) { vec3 c = vec3(floor(at.x) * 0.01, 0.5, at.y); vec3 d = bent(c, much) - c; d.y = 0.0; p += d * 0.55; }
		else if (part == 0) {
			vec3 t = normalize(abs(n.y) < 0.9 ? cross(vec3(0.0, 1.0, 0.0), n) : cross(vec3(1.0, 0.0, 0.0), n)), b = cross(n, t); float x = 0.0; vec3 o = bent(p, much); vec3 f = cross(bent(p + t * 0.03, x) - o, bent(p + b * 0.03, x) - o);
			if (dot(f, f) > 1e-12) n = normalize(f);
			v_shock = max(smoothstep(1.9, 0.2, distance(p.xz, crush_a.xy)) * smoothstep(0.16, 0.42, crush_a.w), smoothstep(1.9, 0.2, distance(p.xz, crush_b.xy)) * smoothstep(0.16, 0.42, crush_b.w)); p = o; v_crush = much;
		}
	}
	if (!wheel && dot(sway, sway) > 1e-9) { p = leaning(p); vec3 z = leaning(vec3(0.0)); n = leaning(n) - z; }
}
