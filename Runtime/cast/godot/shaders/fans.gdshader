shader_type spatial;
// Fans of light round a low sun, or round the point opposite it: air lit between the shades of far clouds. A flat card that faces the eye, its middle in that point.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform vec3 light = vec3(0.0);
uniform vec3 middle = vec3(0.0, 0.0, -1.0);
uniform float phase = 0.0;
varying vec3 d;
float line(float x) { float i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f); return mix(fract(sin(i * 127.1) * 43758.5453), fract(sin((i + 1.0) * 127.1) * 43758.5453), f); }
void vertex() { d = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD; }
void fragment() {
	vec3 e = normalize(d), r = normalize(cross(middle, vec3(0.0, 1.0, 0.0))), u = cross(r, middle); vec2 q = vec2(dot(e, r), dot(e, u)); float far = acos(clamp(dot(e, middle), -1.0, 1.0)), turn = atan(q.x, q.y);
	float s = line(turn * 4.2 + phase + 40.0) * 0.6 + line(turn * 11.0 - phase * 1.7 + 90.0) * 0.4; s = smoothstep(0.40, 0.78, s);
	ALBEDO = light * s * smoothstep(0.03, 0.20, far) * exp(-far * 2.6) * smoothstep(0.80, 0.55, far) * smoothstep(0.0, 0.05, e.y) * 64.0; ALPHA = 1.0 / 64.0;
}
