shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, blend_mix;
// Rain or snow without particles: every instance finds its own place in a box round the camera from its number and the time.
uniform float snow = 0.0;
uniform vec3 eye;              // camera in world space, wrapped by the script
uniform vec3 drift;            // metres fallen and blown so far, wrapped to the box
uniform vec3 speed;            // apparent velocity in m/s for the streak direction
uniform vec3 light = vec3(0.1);
const vec3 BOX = vec3(24.0, 12.0, 24.0);
varying float fade;
vec3 h3(float n) { return fract(sin(vec3(n, n + 31.7, n + 73.1)) * vec3(43758.5453, 22578.1459, 19642.3490)); }
void vertex() {
	vec3 p = mod(h3(float(INSTANCE_ID)) * BOX + drift - eye, BOX) - BOX * 0.5;
	vec3 at = CAMERA_POSITION_WORLD + p; vec3 to_eye = normalize(-p + 1e-5);
	vec3 along = normalize(speed - vec3(0.0, 1e-4, 0.0)) * mix(length(speed) / 60.0, 0.006, snow); vec3 side = normalize(cross(along, to_eye) + 1e-9) * mix(0.0011, 0.006, snow);
	VERTEX = at + along * UV.y + side * (UV.x - 0.5) * 2.0;
	fade = smoothstep(12.0, 7.0, length(p)) * smoothstep(0.6, 2.0, length(p)); NORMAL = to_eye;
	MODELVIEW_MATRIX = VIEW_MATRIX;
}
void fragment() {
	float d = mix(1.0 - abs(UV.x - 0.5) * 2.0, smoothstep(0.5, 0.2, length(UV - 0.5)), snow);
	ALBEDO = light; ALPHA = d * fade * mix(0.22, 0.85, snow);
}
