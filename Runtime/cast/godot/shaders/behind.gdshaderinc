// What stands behind the clouds of the sky (light/sky.gdshader, cloud_at): how much of it comes through. Its maps are handed over by heavens.gd, behind().
uniform sampler2D map_a : filter_linear, repeat_disable, hint_default_transparent; uniform sampler2D map_b : filter_linear, repeat_disable, hint_default_transparent;
uniform float map_mix = 0.0; uniform vec4 shift_a; uniform vec4 shift_b; uniform float has_clouds = 0.0;
vec4 cloud_at(sampler2D m, vec4 sh, vec3 d) {
	vec3 q = normalize(d * (sh.w / max(d.y, 0.015)) + vec3(sh.x, 0.0, sh.y));
	float el = asin(clamp(q.y, 0.0, 1.0)), a = atan(q.x, -q.z) - sh.z;
	a = a - TAU * floor(a / TAU + 0.5);
	float t = a * 4.0 / PI;           // solve x + 3x^3 = t (one real root)
	float k = sqrt(t * t * 0.25 / 9.0 + 1.0 / 729.0), u = t / 6.0;
	float x = pow(k + abs(u), 1.0 / 3.0) - pow(max(k - abs(u), 0.0), 1.0 / 3.0);
	x *= sign(t);
	vec2 s = vec2(textureSize(m, 0)), uv = vec2(x * 0.5 + 0.5, sqrt(el / (PI * 0.5)));
	return textureLod(m, clamp(uv, 0.5 / s, 1.0 - 0.5 / s), 0.0);
}
float through(vec3 d) { return has_clouds < 0.5 ? 1.0 : mix(cloud_at(map_a, shift_a, d).a, cloud_at(map_b, shift_b, d).a, map_mix); }
