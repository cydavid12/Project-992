shader_type spatial;
// Sprites of light that always face the camera and never get smaller than about a pixel (they dim instead).
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform sampler2D dot;
varying vec3 c;
void vertex() {
	vec4 o = VIEW_MATRIX * MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0); float s = length(MODEL_MATRIX[0].xyz); float least = -o.z * 2.4 / (VIEWPORT_SIZE.x * PROJECTION_MATRIX[0][0]); float k = max(s, least);
	c = COLOR.rgb * (s * s) / (k * k); POSITION = PROJECTION_MATRIX * (o + vec4(VERTEX.xy * k, 0.0, 0.0));
}
void fragment() { ALBEDO = c; ALPHA = texture(dot, UV).a; }
