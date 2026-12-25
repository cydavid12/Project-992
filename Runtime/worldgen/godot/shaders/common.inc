shader_type spatial;
#include "res://shaders/wet.gdshaderinc"
global uniform float p992_wetness;
global uniform float p992_night;
global uniform float p992_lit_home;
global uniform float p992_lit_office;
global uniform float p992_lit_shop;
global uniform float p992_time;
global uniform float p992_once;      // 1: nothing is worked out whose share is exactly 0 (same picture); 0: always, to measure the difference
global uniform vec2 p992_wind;
global uniform vec3 p992_origin;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
// Tangent frame from the change of position and texture coordinate across the picture: no stored tangents needed.
vec3 bump(vec3 n, vec3 p, vec2 uv, vec3 t, float k) {
	vec3 a = dFdx(p), b = dFdy(p);
	vec2 c = dFdx(uv), d = dFdy(uv);
	vec3 r = cross(b, n), s = cross(n, a);
	vec3 T = r * c.x + s * d.x, B = r * c.y + s * d.y;
	float m = max(dot(T, T), dot(B, B));
	if (m < 1e-14) return n;
	float q = inversesqrt(m);
	vec2 e = (t.xy * 2.0 - 1.0) * k;
	return normalize(n + (T * e.x + B * e.y) * q);
}
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
