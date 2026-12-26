shader_type spatial;
// Trails of high aircraft, 10 km up and 20 to 90 km away, so farther than the camera sees: put on a shell at 11.4 km in their true direction. VERTEX: 0 head .. 1 end, side, which.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
#include "res://cast/shaders/behind.gdshaderinc"
uniform vec3 head[3]; uniform vec3 tail[3];   // from the eye, metres
uniform vec3 light[3];                        // picture value of the thickest place
varying vec3 c; varying vec3 dir; varying float side; varying float along;
vec3 shell(vec3 p) { return normalize(p) * 11400.0; }
void vertex() {
	int i = int(VERTEX.z + 0.5); side = VERTEX.y; along = clamp(VERTEX.x, 0.0, 1.0); float len = distance(head[i], tail[i]);
	vec3 p = mix(head[i], tail[i], along), n = p + (tail[i] - head[i]) / max(len, 1.0) * 400.0; mat3 v = mat3(VIEW_MATRIX);
	vec4 a = PROJECTION_MATRIX * vec4(v * shell(p), 1.0), b = PROJECTION_MATRIX * vec4(v * shell(n), 1.0);
	vec2 px = VIEWPORT_SIZE * 0.5, d = (b.xy / b.w - a.xy / a.w) * px; d = length(d) > 1e-4 ? normalize(d) : vec2(1.0, 0.0);
	float real = (28.0 + 170.0 * pow(along, 0.7)) / length(p) * PROJECTION_MATRIX[0][0] * px.x, w = max(real, 1.0);
	a.xy += vec2(-d.y, d.x) * side * w / px * a.w; POSITION = a;
	float air = exp(-0.13 / max(normalize(p).y, 0.03));      // the long way through the lower air
	c = light[i] * air * (real / w) * smoothstep(0.0, 0.015, along) * pow(1.0 - along, 0.8) * mix(1.0, 0.6, along);
	dir = normalize(p);
	if (len < 1.0 || a.w < 0.0) POSITION = vec4(2.0, 2.0, 2.0, 1.0);
}
void fragment() { float e = 1.0 - side * side, lump = 0.86 + 0.14 * sin(along * 97.0 + 3.0 * sin(along * 41.0)); ALBEDO = c * e * lump * through(normalize(dir)) * 16.0; ALPHA = 1.0 / 16.0; }
