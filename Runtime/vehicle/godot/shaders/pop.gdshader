shader_type spatial;
// One pop at an exhaust pipe: a small blue-white core in an orange breath of flame, turned to the camera, for a tenth of a second.
render_mode blend_add, depth_draw_never, shadows_disabled, cull_disabled, specular_disabled, ambient_light_disabled;
instance uniform float level = 0.0;    // cd/m2 at the core
void vertex() { float s = length(MODEL_MATRIX[0].xyz); MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0] * s, INV_VIEW_MATRIX[1] * s, INV_VIEW_MATRIX[2] * s, MODEL_MATRIX[3]); }
void fragment() {
	vec2 q = UV * 2.0 - 1.0; float d = length(q); float rag = sin(atan(q.y, q.x) * 5.0 + TIME * 90.0) * 0.12 + 1.0;
	ALBEDO = vec3(0.0); EMISSION = (vec3(0.55, 0.65, 1.0) * exp(-d * d * 28.0) + vec3(1.0, 0.36, 0.07) * 0.5 * exp(-d * d * 7.0 * rag)) * smoothstep(1.0, 0.7, d) * level;
}
