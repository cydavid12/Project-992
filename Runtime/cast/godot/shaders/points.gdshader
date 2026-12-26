shader_type spatial;
// Sprites of light that always face the camera and never get smaller than about a pixel (they dim instead).
// ALPHA stays an eighth of the shape: alpha piles up in the picture and tells the temporal filter to forget the past (Runtime/light/API.md); the light itself is the same.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform sampler2D dot;
varying vec3 c;
void vertex() {
	vec4 o = VIEW_MATRIX * MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0); float s = length(MODEL_MATRIX[0].xyz); float least = -o.z * 2.4 / (VIEWPORT_SIZE.x * PROJECTION_MATRIX[0][0]); float k = max(s, least);
	c = COLOR.rgb * (s * s) / (k * k); POSITION = PROJECTION_MATRIX * (o + vec4(VERTEX.xy * k, 0.0, 0.0));
}
void fragment() { ALBEDO = c * 8.0; ALPHA = texture(dot, UV).a * 0.125; }
