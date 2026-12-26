shader_type spatial;
global uniform float p992_wetness;
global uniform float p992_night;
global uniform float p992_lit_home;
global uniform float p992_lit_office;
global uniform float p992_lit_shop;
global uniform float p992_time;
global uniform float p992_once;      // 1: nothing is worked out whose share is exactly 0 (same picture); 0: always, to measure the difference (core/speed_plan.gd)
global uniform vec2 p992_wind;
global uniform vec3 p992_origin;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
// Tangent frame from the change of position and texture coordinate across the picture: no stored tangents needed. e: how far the surface leans along u and v.
vec3 lean(vec3 n, vec3 p, vec2 uv, vec2 e) {
	vec3 a = dFdx(p), b = dFdy(p);
	vec2 c = dFdx(uv), d = dFdy(uv);
	vec3 r = cross(b, n), s = cross(n, a);
	vec3 T = r * c.x + s * d.x, B = r * c.y + s * d.y;
	float m = max(dot(T, T), dot(B, B));
	return m < 1e-14 ? n : normalize(n + (T * e.x + B * e.y) * inversesqrt(m));
}
vec3 bump(vec3 n, vec3 p, vec2 uv, vec3 t, float k) { return lean(n, p, uv, (t.xy * 2.0 - 1.0) * k); }
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
