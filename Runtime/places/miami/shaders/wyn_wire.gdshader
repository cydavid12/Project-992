#include common
render_mode cull_disabled, blend_mix, depth_draw_never;
// Overhead cables: a strip turned to the camera, never thinner than one and a quarter pixels; what it is too wide it is too faint. NORMAL is the direction of the cable, UV side and radius.
varying float thin;
varying float side;
void vertex() {
	vec3 p = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz, d = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 s = cross(d, normalize(p)); s /= max(length(s), 1e-3);
	float px = -p.z * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y), r = max(UV.y, 0.625 * px);      // metres one pixel covers here
	thin = clamp(UV.y / max(r, 1e-5), 0.0, 1.0); side = UV.x;
	r += px * 0.5;                                                 // half a pixel for the soft edge
	VERTEX = (inverse(MODELVIEW_MATRIX) * vec4(p + s * UV.x * r, 1.0)).xyz;
	NORMAL = normalize((inverse(MODELVIEW_MATRIX) * vec4(cross(s, d), 0.0)).xyz);
}
void fragment() {
	float e = 1.0 - abs(side), f = fwidth(side);
	ALBEDO = COLOR.rgb; ROUGHNESS = 0.7; SPECULAR = 0.3;
	ALPHA = clamp(e / max(f, 1e-4), 0.0, 1.0) * thin;
}
