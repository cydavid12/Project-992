#include common
render_mode diffuse_burley;
// Advertising screens. UV 0..1 across the whole screen (v down), UV2 size in metres, CUSTOM0 (three picture numbers, phase, changes per minute, id)
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float day = 6500.0;    // nits of a white picture: these walls run near full power in daylight and are dimmed after dark
uniform float dark = 420.0;
varying flat vec4 cu;
void vertex() { cu = CUSTOM0; }
vec3 pic(float k, vec2 uv, float t, float id) {
	float z = 1.0 + 0.05 * sin(t * 0.35 + id); vec2 p = (uv - 0.5) / z / 1.06 + 0.5 + 0.012 * vec2(sin(t * 0.23 + id), cos(t * 0.19 + id * 2.0));
	p = clamp(p, vec2(0.004), vec2(0.996));
	return texture(a_t, (vec2(mod(k, 8.0), floor(k / 8.0)) + p) / vec2(8.0, 4.0)).rgb;
}
void fragment() {
	float n = floor(cu.x + 0.5); vec3 k = vec3(mod(n, 32.0), mod(floor(n / 32.0), 32.0), floor(n / 1024.0));
	float T = p992_time * cu.z / 60.0 + cu.y * 3.0, i = floor(T), f = fract(T);
	float a = mod(i, 3.0), b = mod(i + 1.0, 3.0);
	float ka = a < 0.5 ? k.x : a < 1.5 ? k.y : k.z, kb = b < 0.5 ? k.x : b < 1.5 ? k.y : k.z;
	float how = hash(vec2(i, cu.w)), s = smoothstep(0.93, 1.0, f);
	float edge = how < 0.35 ? UV.x : how < 0.6 ? 1.0 - UV.y : how < 0.8 ? hash(floor(UV * vec2(9.0, 7.0)) + cu.w) : 0.5;
	float m = how < 0.8 ? step(edge, s * 1.001) * step(0.0001, s) : s;
	vec3 c = mix(pic(ka, UV, p992_time, cu.w), pic(kb, UV, p992_time, cu.w), m);
	float gl = 0.5 + 0.5 * sin((UV.x * 2.0 + UV.y) * 5.0 - p992_time * 0.7 + cu.w); c *= 0.92 + 0.14 * gl;   // slow light band: nothing on a screen ever stands quite still
	vec2 px = UV * UV2 / 0.022, w = fwidth(px); float near = 1.0 - smoothstep(0.25, 0.7, max(w.x, w.y));     // diodes, only close by
	vec2 q = abs(fract(px) - 0.5); c *= mix(1.0, 1.75 * smoothstep(0.5, 0.28, max(q.x, q.y)), near);
	vec2 mod_g = abs(fract(UV * UV2 / vec2(0.96, 0.96)) - 0.5); vec2 mw = fwidth(UV * UV2 / 0.96);
	c *= 1.0 - 0.10 * (1.0 - smoothstep(0.0, 0.012 + max(mw.x, mw.y), 0.5 - max(mod_g.x, mod_g.y))) * (1.0 - smoothstep(0.1, 0.4, max(mw.x, mw.y)));   // cabinet joints
	ALBEDO = vec3(0.012); ROUGHNESS = 0.45; SPECULAR = 0.3;
	EMISSION = c * mix(day, dark, p992_night);
}
